import os
import google.generativeai as genai
from classifier import CallClassifier
import argparse
from dotenv import load_dotenv
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type

# Carrega variáveis de ambiente (para a API KEY)
load_dotenv()

class SmartCallClassifier(CallClassifier):
    def __init__(self, api_key=None, model_size="small", device="cpu", compute_type="int8"):
        # Inicializa o classificador original (carrega Whisper, etc)
        super().__init__(model_size, device, compute_type)
        
        # Configura o Gemini
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            print("⚠️ AVISO: GEMINI_API_KEY não encontrada. A análise inteligente será pulada.")
            self.llm_enabled = False
        else:
            genai.configure(api_key=self.api_key)
            # Usando Gemini 2.5 Flash (Versão mais recente disponível na sua conta)
            self.llm_model = genai.GenerativeModel('gemini-2.5-flash')
            self.llm_enabled = True
            print("✅ Modo Inteligente (LLM) Ativado!")

    # Implementação de Backoff Exponencial para Rate Limit (Erro 429) e outros erros de rede
    @retry(
        retry=retry_if_exception_type(Exception), 
        wait=wait_exponential(multiplier=2, min=4, max=60),
        stop=stop_after_attempt(10),
        before_sleep=lambda retry_state: print(f"⚠️ Erro na API (Tentativa {retry_state.attempt_number}). Aguardando {retry_state.next_action.sleep}s...")
    )
    def analyze_with_llm(self, text, duration=0.0):
        if not self.llm_enabled:
            return None

        # 1. Busca Contexto no RAG (Few-Shot Learning)
        # Tenta achar exemplos históricos parecidos com o texto atual
        rag_context = ""
        try:
            # Baixa o threshold para trazer exemplos mesmo que vagos (ex: "...")
            match, score = self.rag.search(text, threshold=0.75)
            if match:
                rag_context = f"""
                EXEMPLO HISTÓRICO SIMILAR (Referência):
                - Texto: "{match['texto']}"
                - Classificação Típica: ATENDIMENTO DE PADRÃO CONHECIDO (Padrão: {match['padrao']})
                - Similaridade: {score:.2f}
                Use este exemplo como guia se o texto atual for muito parecido.
                """
            else:
                rag_context = "Sem exemplos históricos exatos. Use seu julgamento base."
        except:
            rag_context = "RAG indisponível."

        # 2. Monta o Prompt Enriquecido (Metadados + RAG)
        prompt = f"""
        Você é um auditor de qualidade de telefonia sênior.
        Analise a seguinte transcrição de uma chamada telefônica.
        
        DADOS TÉCNICOS:
        - Transcrição: "{text}"
        - Duração do Áudio: {duration:.1f} segundos
        {rag_context}
        
        REGRAS DE NEGÓCIO (Prioridade):
        1. Se o texto indica correio de voz/recado -> ATENDIMENTO_MAQUINA.
        2. Se o texto é mensagem de operadora ("não existe", "cost") -> ANUNCIO_OPERADORA.
        3. Se o texto é "..." ou vazio:
           - Duração < 3s -> FALHA_SINAL.
           - Duração 3s a 9s -> CLIENTE_MUDO.
           - Duração > 9s -> LINHA_PRESA.
           - Mas se houver indício de voz humana real -> HUMANO.
        
        Sua tarefa é classificar a chamada em uma das seguintes categorias exatas:
        1. ATENDIMENTO_MAQUINA
        2. ANUNCIO_OPERADORA
        3. HUMANO
        4. FALHA_SINAL (Queda imediata)
        5. CLIENTE_MUDO (Silêncio de espera)
        6. LINHA_PRESA (Silêncio longo técnico)
        7. OUTRO

        Responda APENAS no formato JSON:
        {{
            "categoria": "CATEGORIA_AQUI",
            "confianca": "ALTA/MEDIA/BAIXA",
            "razao": "Explique usando os dados técnicos e o exemplo histórico se houver"
        }}
        """
        
        try:
            response = self.llm_model.generate_content(prompt)
            # Limpeza básica para garantir que pegamos o JSON
            return response.text.replace('```json', '').replace('```', '').strip()
        except Exception as e:
            # Se for erro de quota (429), relança para o Tenacity tratar
            if "429" in str(e):
                raise e 
            print(f"Erro na API LLM (Não retriável): {e}")
            return None

    # Sobrescrevemos o método classify para injetar a inteligência no final
    def classify(self, file_path):
        # 1. Roda toda a lógica original (Silêncio, Beep, Transcrição Básica)
        result = super().classify(file_path)
        
        # Categorias que já consideramos finais e não precisam de LLM
        skip_categories = [
            "LIGAÇÃO MUDA", 
            "ATENDIMENTO DE MÁQUINA", 
            "ANÚNCIO DE OPERADORA", 
            "ATENDIMENTO DE PADRÃO CONHECIDO",
            "CLIENTE MUDO",
            "FALHA DE SINAL",   # Novo - Duração < 2s
            "LINHA PRESA",      # Novo - Duração > 10s
            "DELAY"             # Novo - Cliente Mudo / Delay
        ]
        
        if result["classificacao"] in skip_categories:
            return result

        # Se temos texto e o modo inteligente está ativo, refinamos a classificação
        if self.llm_enabled and result["transcricao"]:
            print(f"   🤖 Enviando para IA analisar contexto...")
                
            # Pega a duração dos detalhes (gambiarra técnica mas funciona pois está logada)
            duration_str = result.get("detalhes", "").split("Dur: ")[-1].replace("s", "")
            try:
                dur_val = float(duration_str)
            except:
                dur_val = 0.0

            llm_analysis = self.analyze_with_llm(result["transcricao"], duration=dur_val)
            if not llm_analysis:
                return result
            # Controle de Taxa para Free Tier (10-15 RPM = 1 req a cada 4s é seguro)
            # Adicionamos um sleep de segurança para evitar erros 429
            import time
            time.sleep(4) 
            
            if llm_analysis:
                # Aqui você poderia fazer um parse do JSON real, 
                # mas para simplificar vamos salvar a resposta crua no detalhe
                # ou tentar extrair a categoria se for simples.
                import json
                try:
                    data = json.loads(llm_analysis)
                    # Use 'data' as the initial 'final_result'
                    final_result = data.copy() 

                    # 4.3 Pós-processamento Inteligente (Resgate de Limbo)
                    cat_ia = final_result.get("categoria", "OUTRO")
                    
                    # Se a IA disse "OUTRO" (ou seja, não entendeu nada), tentamos salvar com regras de sinal
                    if cat_ia == "OUTRO":
                        duration = result.get("detalhes", "").split("Dur: ")[-1].replace("s", "")
                        try:
                            dur_val = float(duration)
                        except:
                            dur_val = 0

                        # Regra 1: Silêncio Longo (>15s) classificado como OUTRO -> LINHA PRESA
                        if dur_val > 15.0:
                            final_result["categoria"] = "LINHA PRESA / PROBLEMA TÉCNICO"
                            final_result["razao"] += " [Auto-Correction: Duração longa sem fala inteligível]"
                        
                        # Regra 2: Beep Fraco (se detectado no base, mas descartado antes) -> MÁQUINA
                        # Recupera se houve beep fraco nos detalhes originais
                        elif "Beep detectado" in result.get("detalhes", ""):
                            final_result["categoria"] = "ATENDIMENTO DE MÁQUINA"
                            final_result["razao"] += " [Auto-Correction: Beep detectado no sinal]"

                    # Atualiza o resultado final
                    result["classificacao"] = f"IA: {final_result.get('categoria', 'ERRO')}"
                    result["detalhes"] = final_result.get("razao", "Sem razão") + f" (Conf: {final_result.get('confianca', '?')})"
                    
                    # Normaliza para os 5 padrões canônicos
                    return self.normalize_result(result)
                except:
                    result["detalhes"] = f"IA Raw: {llm_analysis}"
                    return self.normalize_result(result)
        
        return self.normalize_result(result)

    def organize_files(self, results, base_output_dir):
        """
        Organiza os arquivos processados em pastas baseadas na sua classificação.
        """
        import shutil
        
        organized_count = 0
        print(f"\n📂 Organizando arquivos em: {base_output_dir}")
        
        for row in results:
            file_path = row.get("caminho_completo")
            classification = row.get("classificacao")
            
            # Limpa o nome da classificação para usar como nome de pasta (mantém legível)
            # Como já normalizamos antes, 'classification' já está bonito (ex: "cliente mudo")
            folder_name = classification.strip()
            
            # Sanitiza caracteres inválidos para sistema de arquivos, se houver
            folder_name = "".join([c for c in folder_name if c.isalpha() or c.isdigit() or c in " _-"]).strip()
            
            target_dir = os.path.join(base_output_dir, folder_name)
            
            if not os.path.exists(target_dir):
                os.makedirs(target_dir)
                
            if file_path and os.path.exists(file_path):
                file_name = os.path.basename(file_path)
                target_path = os.path.join(target_dir, file_name)
                
                # Copia o arquivo (não move, para segurança, a menos que queiramos mover)
                # O usuário pediu "a organização... pode ser usada como modelo", vou copiar para não destruir a fonte
                try:
                    shutil.copy2(file_path, target_path)
                    organized_count += 1
                except Exception as e:
                    print(f"Erro ao copiar {file_name}: {e}")
        
        print(f"✅ {organized_count} arquivos organizados com sucesso.")

    def process_batch(self, input_path, output_csv="relatorios/relatorio_inteligente.csv", organize=False):
        # 1. Roda o processamento original
        # Precisamos chamar o do pai, mas o do pai não retorna os results se chamarmos process_batch diretamente
        # Então vamos reimplementar levemente ou ajustar a classe pai.
        # Melhor abordagem: Ler o código da classe pai e ver que ela não retorna results.
        # Vamos ter que capturar os results aqui.
        
        results = []
        files = []
        
        if os.path.isdir(input_path):
            files = [os.path.join(input_path, f) for f in os.listdir(input_path) if f.lower().endswith(('.wav', '.mp3', '.ogg'))]
        else:
            files = [input_path]

        print(f"Iniciando processamento Inteligente de {len(files)} arquivos...")
        
        for f in files:
            res = self.classify(f)
            results.append(res)

        # Garante diretório de saída
        output_dir = os.path.dirname(output_csv)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)

        # Gerar CSV
        import csv
        with open(output_csv, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['arquivo', 'classificacao', 'detalhes', 'transcricao', 'caminho_completo']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            for data in results:
                writer.writerow(data)
        
        print(f"\nProcessamento concluído! Relatório salvo em: {output_csv}")
        
        # Resumo
        print("\n--- RESUMO ---")
        counts = {}
        for r in results:
            cat = r['classificacao']
            counts[cat] = counts.get(cat, 0) + 1
        for cat, count in counts.items():
            print(f"{cat}: {count}")

        # Organização dos Arquivos
        if organize:
            # Cria pasta de arquivos organizados no mesmo nível do relatorio
            base_organized_dir = os.path.join(output_dir, "arquivos_organizados")
            self.organize_files(results, base_organized_dir)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Classificador Inteligente com LLM")
    parser.add_argument("input_path", help="Arquivo ou Pasta")
    parser.add_argument("--output", default="relatorios/relatorio_inteligente.csv", help="Nome do arquivo CSV de saída")
    parser.add_argument("--api_key", help="Sua chave de API do Gemini (opcional se estiver no .env)", default=None)
    parser.add_argument("--organize", action="store_true", help="Organizar arquivos em pastas após classificação")
    args = parser.parse_args()

    # Instancia a versão Smart
    classifier = SmartCallClassifier(api_key=args.api_key)
    classifier.process_batch(args.input_path, args.output, organize=args.organize)
