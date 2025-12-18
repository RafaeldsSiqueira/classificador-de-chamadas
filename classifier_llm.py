import os
import google.generativeai as genai
from classifier import CallClassifier
import argparse
from dotenv import load_dotenv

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

    def analyze_with_llm(self, text):
        if not self.llm_enabled:
            return None

        prompt = f"""
        Analise a seguinte transcrição de uma chamada telefônica curta.
        
        Texto: "{text}"
        
        Sua tarefa é classificar a chamada em uma das seguintes categorias exatas:
        1. CAIXA_POSTAL (Se for correio de voz, secretária eletrônica, pedido de recado)
        2. URA_ROBO (Se for mensagem automática de operadora, 'número inexistente', 'saldo insuficiente', atendimento digital)
        3. HUMANO_VALIDO (Se for uma pessoa real falando 'alô', ou interagindo)
        4. HUMANO_MUDO_OU_RUIDO (Se for apenas barulho de fundo, ou alguém que atendeu e não falou nada inteligível)

        Responda APENAS no formato JSON:
        {{
            "categoria": "CATEGORIA_AQUI",
            "confianca": "ALTA/MEDIA/BAIXA",
            "razao": "Breve explicação do porquê"
        }}
        """
        
        try:
            response = self.llm_model.generate_content(prompt)
            # Limpeza básica para garantir que pegamos o JSON (caso o modelo seja verborrágico)
            return response.text.replace('```json', '').replace('```', '').strip()
        except Exception as e:
            print(f"Erro na API LLM: {e}")
            return None

    # Sobrescrevemos o método classify para injetar a inteligência no final
    def classify(self, file_path):
        # 1. Roda toda a lógica original (Silêncio, Beep, Transcrição Básica)
        result = super().classify(file_path)
        
        # Se já foi classificado como MUDA, BEEP ou RUÍDO pelo DSP, não gastamos API
        if result["classificacao"] in ["MUDA", "BEEP", "RUÍDO"]:
            return result

        # Se temos texto e o modo inteligente está ativo, refinamos a classificação
        if self.llm_enabled and result["transcricao"]:
            print(f"   🤖 Enviando para IA analisar contexto...")
            llm_analysis = self.analyze_with_llm(result["transcricao"])
            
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
                    result["classificacao"] = f"IA: {data.get('categoria', 'DESCONHECIDO')}"
                    result["detalhes"] = f"{data.get('razao')} (Conf: {data.get('confianca')})"
                except:
                    result["detalhes"] = f"IA Raw: {llm_analysis}"
        
        return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Classificador Inteligente com LLM")
    parser.add_argument("input_path", help="Arquivo ou Pasta")
    parser.add_argument("--api_key", help="Sua chave de API do Gemini (opcional se estiver no .env)", default=None)
    args = parser.parse_args()

    # Instancia a versão Smart
    classifier = SmartCallClassifier(api_key=args.api_key)
    classifier.process_batch(args.input_path, "relatorio_inteligente.csv")
