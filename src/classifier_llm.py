import os
import google.generativeai as genai
import requests
import json
from classifier import CallClassifier
import argparse
from dotenv import load_dotenv
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type

# Carrega variáveis de ambiente (para a API KEY)
load_dotenv()

class SmartCallClassifier(CallClassifier):
    def __init__(self, api_key=None, model_size="large-v3-turbo", device="cpu", compute_type="int8"):
        # Inicializa o classificador original (carrega Whisper, etc)
        super().__init__(model_size, device, compute_type)
        
        # Configura o Gemini
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.groq_api_key = os.getenv("GROQ_API_KEY")

        if not self.api_key:
            print("⚠️ AVISO: GEMINI_API_KEY não encontrada. A análise inteligente será pulada.")
            self.llm_enabled = False
        else:
            genai.configure(api_key=self.api_key)
            # Usando Gemini 2.5 Flash (Versão mais recente disponível na sua conta)
            self.llm_model = genai.GenerativeModel('gemini-2.5-flash')
            self.llm_enabled = True
            print("✅ Modo Inteligente (LLM) Ativado!")
            if self.groq_api_key:
                print("✅ Fallback Ativado: Groq (Llama 3)")

    # Método interno com retry para o Gemini
    @retry(
        retry=retry_if_exception_type(Exception), 
        wait=wait_exponential(multiplier=2, min=4, max=60),
        stop=stop_after_attempt(5),
        before_sleep=lambda retry_state: print(f"⚠️ Erro no Gemini (Tentativa {retry_state.attempt_number})...")
    )
    def _call_gemini_with_retry(self, prompt):
        return self.llm_model.generate_content(prompt)

    def analyze_with_llm(self, text, duration=0.0, rms=0.0, is_beep=False):
        if not self.llm_enabled:
            return None

        # RAG Context (Few-Shot Learning)
        # Threshold 0.65 é mais permissivo para Few-Shot - mesmo similaridade parcial ajuda o LLM
        rag_context = ""
        try:
            match, score = self.rag.search(text, threshold=0.65)
            if match:
                rag_context = f"EXEMPLO HISTÓRICO: Texto: '{match['texto']}' -> {match['padrao']} (Sim: {score:.2f})"
        except:
            pass

        # Prompt melhorado com mais contexto
        prompt = f"""
Você é um auditor especializado em classificação de chamadas telefônicas.

CONTEXTO DO ÁUDIO:
- Transcrição: "{text}"
- Duração: {duration:.1f}s
- RMS Médio: {rms:.4f} {"(Áudio ativo)" if rms > 0.01 else "(Baixo volume)"}
- Beep Detectado: {"Sim" if is_beep else "Não"}

CONTEXTO HISTÓRICO (RAG):
{rag_context if rag_context else "Nenhum padrão similar encontrado no histórico."}

CATEGORIAS DISPONÍVEIS:
1. ATENDIMENTO_MAQUINA - Correio de voz, secretária eletrônica, mensagem automática
2. ANUNCIO_OPERADORA - Mensagem gravada da operadora (número inexistente, fora de área, etc)
3. HUMANO - Interação humana real com diálogo
4. FALHA_SINAL - Queda imediata (<3s) ou áudio corrompido
5. CLIENTE_MUDO - Silêncio de 3-9s sem fala detectada
6. LINHA_PRESA - Silêncio prolongado >9s indicando problema técnico
7. OUTRO - Caso não categorizado ou ambíguo

INSTRUÇÕES:
- Analise o contexto completo (texto + metadados de áudio)
- Se houver beep + texto sobre recado/caixa postal -> ATENDIMENTO_MAQUINA
- Se texto longo com saudação natural -> HUMANO
- Se mensagem formal sobre número/operadora -> ANUNCIO_OPERADORA
- Use a duração e RMS para validar a classificação

Responda APENAS em JSON válido:
{{ "categoria": "...", "confianca": "ALTA|MEDIA|BAIXA", "razao": "explicação detalhada" }}
"""

        # Lógica de Circuit Breaker / Sticky Fallback
        # Se o Fallback já estiver ativo (devido a falhas anteriores), usa Groq direto
        if getattr(self, "fallback_mode_active", False) and self.groq_api_key:
            print("⚡ Modo Fallback Ativo: Usando Groq direto.")
            fallback_res = self.call_groq_fallback(prompt)
            if fallback_res: 
                return json.dumps(fallback_res)
            else:
                # Se até o Fallback falhar, retornamos erro genérico para não travar
                return json.dumps({"categoria": "OUTRO", "razao": "Falha total APIs IA", "confianca": "BAIXA"})

        # Tenta Gemini (Principal)
        try:
            response = self._call_gemini_with_retry(prompt)
            return response.text.replace('```json', '').replace('```', '').strip()
            
        except Exception as e:
            print(f"❌ Gemini falhou: {e}")
            
            if self.groq_api_key:
                print("🛡️ ativando Fallback PERMANENTE: Groq (Llama 3)...")
                # Ativa o modo sticky para as próximas chamadas não sofrerem delay
                self.fallback_mode_active = True
                
                fallback_res = self.call_groq_fallback(prompt)
                if fallback_res:
                    return json.dumps(fallback_res)
                
            return json.dumps({"categoria": "OUTRO", "razao": "Falha APIs (Gemini Off)", "confianca": "BAIXA"})

    # Sobrescrevemos o método classify para injetar a inteligência no final
    def classify(self, file_path):
        # 1. Roda toda a lógica original (Silêncio, Beep, Transcrição Básica)
        result = super().classify(file_path)
        
        # Categorias que já consideramos finais e não precisam de LLM
        # Verifica de forma case-insensitive (classificação pode estar normalizada em minúsculas)
        classification_upper = result.get("classificacao", "").upper()
        
        # Lista de categorias que geralmente não precisam de LLM
        skip_keywords = [
            "LIGAÇÃO MUDA", 
            "LIGACAO MUDA",
            "ATENDIMENTO DE MÁQUINA",
            "ATENDIMENTO DE MAQUINA",
            "ANÚNCIO DE OPERADORA",
            "ANUNCIO DE OPERADORA",
            "ATENDIMENTO DE PADRÃO CONHECIDO",
            "ATENDIMENTO DE PADRAO CONHECIDO",
            "PADRÃO CONHECIDO",
            "PADRAO CONHECIDO",
            "CLIENTE MUDO",
            "FALHA DE SINAL",
            "LINHA PRESA",
            "DELAY"
        ]
        
        # Verifica se a classificação contém alguma das palavras-chave
        should_skip = any(keyword in classification_upper for keyword in skip_keywords)
        
        # CORREÇÃO PÓS-ANÁLISE (User Feedback):
        # Se foi classificado como "LIGAÇÃO MUDA" mas tem texto de caixa postal,
        # O sistema original (baseado em RMS/Zero Crossing) pode ter achado que era mudo,
        # mas o Whisper transcreveu algo. Nesse caso, NÃO devemos pular.
        # Devemos forçar uma reanálise ou correção direta.
        transcricao_lower = result.get("transcricao", "").lower().strip()
        
        keywords_caixa_postal = [
            "deixe sua mensagem", 
            "deixe a sua mensagem",
            "após o sinal", 
            "apos o sinal", 
            "enviar uma mensagem",
            "gravar um recado", 
            "caixa postal",
            "cobrada após o bip",
            "recado",
            "mensagem de voz"
        ]
        
        has_voicemail_text = any(k in transcricao_lower for k in keywords_caixa_postal)
        
        if "LIGAÇÃO MUDA" in classification_upper and has_voicemail_text:
            print(f"   ⚠️ CORREÇÃO: 'Ligação Muda' com texto de caixa postal detectado. Forçando reclassificação.")
            # Força mudança direta para poupar LLM (regra determinística)
            result["classificacao"] = "ATENDIMENTO DE MÁQUINA"
            result["detalhes"] += " [Auto-Correction: Texto de Caixa Postal em 'Ligação Muda']"
            return self.normalize_result(result)

        # Regra para evitar falso positivo de HUMANO em URA específica (Feedback da IA Review)
        # "olá se você disser seu nome" -> MÁQUINA
        ura_phrases = [
            "olá se você disser seu nome",
            "ola se voce disser seu nome",
            "não sei dizer seu nome",
            "nao sei dizer seu nome",
             "se você disser seu nome"
        ]
        is_ura_falsa = any(phrase in transcricao_lower for phrase in ura_phrases)

        if is_ura_falsa:
             print(f"   ⚠️ CORREÇÃO: Padrão URA 'Disser seu nome' detectado. Forçando MÁQUINA.")
             result["classificacao"] = "ATENDIMENTO DE MÁQUINA"
             result["detalhes"] += " [Auto-Correction: URA 'Disser seu nome' conhecida]"
             return self.normalize_result(result)

        # Regra solicitada: "beleza" -> MÁQUINA
        # Geralmente é um bot que fala "Beleza" e desliga ou espera interação.
        # Para evitar falsos positivos em diálogos reais ("Tudo beleza?"),
        # vamos restringir a frases curtas ou exatas.
        clean_text = transcricao_lower.replace(".", "").replace(",", "").replace("!", "").strip()
        if clean_text == "beleza" or clean_text == "beleza hoje" or clean_text == "beleza pura":
             print(f"   ⚠️ CORREÇÃO: Padrão 'Beleza' detectado. Forçando MÁQUINA.")
             result["classificacao"] = "ATENDIMENTO DE MÁQUINA"
             result["detalhes"] += " [Auto-Correction: Bot 'Beleza' identificado]"
             return self.normalize_result(result)


        # Também verifica se foi classificado pelo RAG (detecta nos detalhes)
        detalhes_upper = result.get("detalhes", "").upper()
        if "RAG SEMANTIC MATCH" in detalhes_upper or "RAG HIT" in detalhes_upper:
            should_skip = True
        
        # NOVO: Se detectar "RAG Near-Miss", FORÇAR LLM (bypass skip)
        if "RAG NEAR-MISS" in detalhes_upper:
            should_skip = False
            print(f"   🔍 RAG Near-Miss detectado - FORÇANDO análise via LLM")
        
        if should_skip:
            # Já foi classificado com alta confiança (RAG, regras, etc) - não precisa LLM
            return result

        # Se temos texto e o modo inteligente está ativo, refinamos a classificação
        if self.llm_enabled and result["transcricao"]:
            print(f"   🤖 Enviando para IA analisar contexto...")
                
            # Usa campos explícitos (sem parsing de string)
            duration = result.get("duracao", 0.0)
            rms = result.get("rms", 0.0)
            is_beep = result.get("is_beep", False)

            # Chama LLM com contexto completo
            llm_analysis = self.analyze_with_llm(
                result["transcricao"], 
                duration=duration,
                rms=rms,
                is_beep=is_beep
            )
            
            # Sleep só se realmente chamou API (tem resposta)
            # Controle de Taxa para Free Tier (10-15 RPM = 1 req a cada 4s é seguro)
            if llm_analysis:
                import time
                time.sleep(4)  # Rate limiting apenas quando chama API
            
            if not llm_analysis:
                return result 
            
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
                        # Usa campo explícito (sem parsing)
                        dur_val = result.get("duracao", 0.0)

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

    def call_groq_fallback(self, prompt):
        """
        Chama a API da Groq usando requests (Llama 3)
        """
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.groq_api_key}",
            "Content-Type": "application/json"
        }
        data = {
            "model": "llama-3.1-8b-instant", 
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1
        }
        
        try:
            resp = requests.post(url, headers=headers, json=data, timeout=10)
            if resp.status_code != 200:
                print(f"❌ Groq Error Body: {resp.text}")
                return None
            
            resp.raise_for_status()
            result = resp.json()
            content = result['choices'][0]['message']['content']
            
            # Tenta parsear JSON
            try:
                return json.loads(content)
            except:
                # Se não for JSON, tenta extrair com regex ou retorna texto bruto envelopado
                # Llama 3 as vezes responde texto livre se o prompt não for muito forte
                import re
                match = re.search(r'\{.*\}', content, re.DOTALL)
                if match:
                    return json.loads(match.group())
                
                # Se falhar tudo, envelopa o texto plano
                return {"categoria": "OUTRO", "razao": f"Groq Raw: {content[:100]}", "confianca": "BAIXA"}

        except Exception as e:
            print(f"❌ Erro no Fallback Groq: {e}")
            return None

    def organize_files(self, results, base_output_dir):
        """
        Organiza os arquivos processados em pastas baseadas na sua classificação.
        Separa claramente classificações feitas pela IA das feitas por regras.
        Quando o LLM (agente) é usado, os arquivos vão para uma pasta específica.
        """
        import shutil
        
        organized_count = 0
        print(f"\n📂 Organizando arquivos em: {base_output_dir}")
        
        # Pasta específica para classificações feitas pelo agente LLM
        agente_llm_dir = os.path.join(base_output_dir, "CLASSIFICADOS_PELO_AGENTE_LLM")
        
        for row in results:
            file_path = row.get("caminho_completo")
            classification = row.get("classificacao", "")
            detalhes = row.get("detalhes", "")
            
            # Detecta se foi classificado pela IA/LLM
            is_ia_classification = classification.startswith("IA:")
            # Também verifica se há indicação de uso do LLM nos detalhes
            is_llm_used = is_ia_classification or "IA Raw" in detalhes or "Gemini" in detalhes or "Groq" in detalhes
            
            # Extrai a categoria real (remove prefixo "IA:" se houver)
            if is_ia_classification:
                category = classification[3:].strip()  # Remove "IA:"
            else:
                category = classification.strip()
            
            # Normaliza o nome da categoria para nome de pasta
            if not category:
                category = "ERRO"
            
            # Normaliza: lowercase, substitui espaços e barras por underscore
            folder_name = category.lower()
            folder_name = folder_name.replace(" ", "_")
            folder_name = folder_name.replace("/", "_")
            folder_name = folder_name.replace("\\", "_")
            folder_name = folder_name.replace("-", "_")
            
            # Remove acentos e caracteres especiais, mantém apenas alfanuméricos e underscore
            import unicodedata
            # Normaliza unicode (NFD = decomposição) e remove diacríticos
            folder_name = unicodedata.normalize('NFD', folder_name)
            folder_name = ''.join([c for c in folder_name if unicodedata.category(c) != 'Mn'])
            # Remove caracteres especiais, mantém apenas alfanuméricos e underscore
            folder_name = "".join([c for c in folder_name if c.isalnum() or c == "_"]).strip()
            
            # Remove underscores múltiplos
            while "__" in folder_name:
                folder_name = folder_name.replace("__", "_")
            
            # Se foi classificado pelo agente LLM, vai para pasta específica
            if is_llm_used:
                # Cria estrutura: CLASSIFICADOS_PELO_AGENTE_LLM/categoria/
                target_dir = os.path.join(agente_llm_dir, folder_name)
            else:
                # Classificações por regras vão para pasta normal
                target_dir = os.path.join(base_output_dir, folder_name)
            
            if not os.path.exists(target_dir):
                os.makedirs(target_dir)
                # Cria um arquivo README explicativo se foi pela IA
                if is_llm_used:
                    readme_path = os.path.join(target_dir, "README_AGENTE_LLM.txt")
                    with open(readme_path, 'w', encoding='utf-8') as f:
                        f.write("=" * 60 + "\n")
                        f.write("CLASSIFICAÇÃO PELO AGENTE LLM\n")
                        f.write("=" * 60 + "\n\n")
                        f.write(f"Categoria: {category}\n")
                        f.write(f"Método: Classificação via Agente LLM (Gemini/Groq)\n")
                        f.write(f"Detalhes: {detalhes}\n")
                        f.write(f"\nNota: Estas gravações foram classificadas pelo agente de IA\n")
                        f.write(f"após análise contextual completa (transcrição + metadados).\n")
                        f.write(f"\nDiferente das classificações por regras (RAG, CSV, heurísticas),\n")
                        f.write(f"estas requereram processamento via API de LLM.\n")
                
            if file_path and os.path.exists(file_path):
                file_name = os.path.basename(file_path)
                target_path = os.path.join(target_dir, file_name)
                
                try:
                    shutil.copy2(file_path, target_path)
                    organized_count += 1
                except Exception as e:
                    print(f"Erro ao copiar {file_name}: {e}")
        
        print(f"✅ {organized_count} arquivos organizados com sucesso.")
        
        # Mostra resumo das pastas criadas
        ia_count = sum(1 for r in results if r.get("classificacao", "").startswith("IA:") or 
                      "IA Raw" in r.get("detalhes", "") or 
                      "Gemini" in r.get("detalhes", "") or 
                      "Groq" in r.get("detalhes", ""))
        rules_count = len(results) - ia_count
        if ia_count > 0:
            print(f"   📊 Classificações pelo Agente LLM: {ia_count} | Por regras: {rules_count}")
            print(f"   📁 Arquivos do Agente LLM em: {agente_llm_dir}")

    def process_batch(self, input_path, output_csv="relatorios/relatorio_inteligente.csv", organize=False):
        # 1. Roda o processamento original
        # Precisamos chamar o do pai, mas o do pai não retorna os results se chamarmos process_batch diretamente
        # Então vamos reimplementar levemente ou ajustar a classe pai.
        # Melhor abordagem: Ler o código da classe pai e ver que ela não retorna results.
        # Vamos ter que capturar os results aqui.
        
        results = []
        files = []
        
        if os.path.isdir(input_path):
            files = []
            for root, dirs, filenames in os.walk(input_path):
                for f in filenames:
                    if f.lower().endswith(('.wav', '.mp3', '.ogg', '.m4a')):
                        files.append(os.path.join(root, f))
        else:
            files = [input_path]

        print(f"Total de arquivos encontrados: {len(files)}")

        # Garante diretório de saída
        output_dir = os.path.dirname(output_csv)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)

        # LÓGICA DE RETOMADA (RESUME)
        processed_files = set()
        import csv  # Garantir importação aqui para o bloco try
        if os.path.exists(output_csv):
            try:
                with open(output_csv, 'r', encoding='utf-8') as f:
                    # Verifica se arquivo não está vazio antes de ler
                    f.seek(0, os.SEEK_END)
                    if f.tell() > 0:
                        f.seek(0)
                        reader = csv.DictReader(f)
                        for row in reader:
                            # Identifica pelo nome do arquivo ou caminho completo
                            if 'caminho_completo' in row and row['caminho_completo']:
                                processed_files.add(row['caminho_completo'])
                            elif 'arquivo' in row and row['arquivo']: # Fallback legado
                                processed_files.add(row['arquivo'])
                        print(f"🔄 Retomando processamento: {len(processed_files)} arquivos já processados detectados no CSV.")
            except Exception as e:
                print(f"⚠️ Erro ao ler CSV existente para retomada: {e}. Iniciando do zero processamento dos faltantes.")

        # Filtra arquivos que REALMENTE precisam ser processados (normaliza paths)
        files_to_process = []
        for f in files:
            abs_path = os.path.abspath(f)
            base_name = os.path.basename(f)
            # Verifica se algum dos identificadores está no set
            if abs_path not in processed_files and base_name not in processed_files:
                 files_to_process.append(f)

        print(f"▶️ Arquivos restantes para processar: {len(files_to_process)}")
        
        if not files_to_process:
            print("✅ Todos os arquivos já foram processados! Nada a fazer.")
            # Ainda assim gera o Excel se solicitado, caso tenha sido interrompido
            # Mas vamos deixar seguir para o resumo e geração de excel
        else:
            # Gerar CSV (Cabeçalho APENAS se arquivo não existir ou estiver vazio)
            import csv
            fieldnames = ['arquivo', 'classificacao', 'detalhes', 'transcricao', 'caminho_completo', 'duracao', 'rms', 'is_beep']
            
            file_exists = os.path.exists(output_csv) and os.path.getsize(output_csv) > 0
            
            if not file_exists:
                with open(output_csv, 'w', newline='', encoding='utf-8') as csvfile:
                    writer = csv.DictWriter(csvfile, fieldnames=fieldnames, extrasaction='ignore')
                    writer.writeheader()
            
            for i, f in enumerate(files_to_process):
                print(f"[{i+1}/{len(files_to_process)}] Processando: {os.path.basename(f)}...")
                try:
                    res = self.classify(f)
                    results.append(res)
                    
                    # Salva linha a linha (append)
                    with open(output_csv, 'a', newline='', encoding='utf-8') as csvfile:
                        writer = csv.DictWriter(csvfile, fieldnames=fieldnames, extrasaction='ignore')
                        writer.writerow(res)
                except Exception as e:
                    print(f"❌ Erro crítico ao processar {f}: {e}")
                    # Não para o loop, tenta o próximo
                    continue
        
        print(f"\nProcessamento concluído! Relatório salvo em: {output_csv}")
        
        # Resumo
        print("\n--- RESUMO ---")
        counts = {}
        for r in results:
            cat = r['classificacao']
            counts[cat] = counts.get(cat, 0) + 1
        for cat, count in counts.items():
            print(f"{cat}: {count}")

        # Gera Dashboard Excel automaticamente
        excel_path = None
        try:
            from generate_report import generate_report
            print("\n📊 Gerando dashboard Excel...")
            excel_path = generate_report(output_csv)
        except Exception as e:
            print(f"⚠️  Aviso: Não foi possível gerar dashboard Excel: {e}")
            print("   (O CSV foi salvo normalmente)")

        # Organização dos Arquivos
        if organize:
            # Cria pasta de arquivos organizados no mesmo nível do relatorio
            base_organized_dir = os.path.join(output_dir, "arquivos_organizados")
            self.organize_files(results, base_organized_dir)
            
            # Copia os relatórios para dentro da pasta organizada (Pedido do usuário)
            print("   📑 Copiando relatórios para a pasta organizada...")
            try:
                import shutil
                # Copia CSV
                csv_filename = os.path.basename(output_csv)
                shutil.copy2(output_csv, os.path.join(base_organized_dir, csv_filename))
                
                # Copia Excel (se foi gerado)
                if excel_path and os.path.exists(excel_path):
                    xlsx_filename = os.path.basename(excel_path)
                    shutil.copy2(excel_path, os.path.join(base_organized_dir, xlsx_filename))
                    print(f"   ✅ Relatórios copiados para: {base_organized_dir}")
            except Exception as e:
                print(f"   ⚠️ Falha ao copiar relatórios para pasta organizada: {e}")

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
