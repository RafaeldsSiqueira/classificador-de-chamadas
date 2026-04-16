import os
from google import genai
from google.genai import types
import requests
import json
from classifier import CallClassifier
import argparse
from dotenv import load_dotenv
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type
import sys
import sys
try:
    # Tenta importar módulos forenses
    from src.forensic_analyzer import compute_forensic_score, analyze_spectral_features
    from src.diarization import SpeakerDiarizer
    FORENSIC_AVAILABLE = True
except ImportError:
    # Tenta caminho relativo se rodando da raiz
    try:
        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
        from src.forensic_analyzer import compute_forensic_score, analyze_spectral_features
        from src.diarization import SpeakerDiarizer
        FORENSIC_AVAILABLE = True
    except ImportError:
        FORENSIC_AVAILABLE = False
        print("⚠️ Módulo Forense não encontrado. Análise avançada desativada.")
# Adiciona scripts ao path para importar ai_reviewer
try:
    sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'scripts'))
    import ai_reviewer
except ImportError:
    ai_reviewer = None

# Carrega variáveis de ambiente (para a API KEY)
load_dotenv()

class SmartCallClassifier(CallClassifier):
    def __init__(self, api_key=None, model_size="large-v3-turbo", device="cpu", compute_type="int8", use_groq_first=False):
        # Inicializa o classificador original (carrega Whisper, etc)
        super().__init__(model_size, device, compute_type)
        
        # Configura o Gemini
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.groq_api_key = os.getenv("GROQ_API_KEY")
        self.use_groq_first = use_groq_first
        
        # Configuração Forense
        self.forensic_enabled = FORENSIC_AVAILABLE
        # Herda self.diarizer do parent (CallClassifier) — NÃO sobrescrever com None!

        if not self.api_key:
            print("⚠️ AVISO: GEMINI_API_KEY não encontrada. A análise inteligente será pulada.")
            self.llm_enabled = False
            # Se não tem Gemini, mas tem Groq, força Groq
            if self.groq_api_key:
                 self.llm_enabled = True
                 self.use_groq_first = False
        else:
            try:
                # SDK v1+ Client
                self.client = genai.Client(api_key=self.api_key)
                # Modelo definido na chamada (stateless)
                self.model_name = "gemini-2.5-flash"  # Atualizado: 2.0-flash descontinuado em jun/2026
                self.llm_enabled = True
                print(f"✅ Modo Inteligente (LLM) Ativado! Modelo: {self.model_name}")
            except Exception as e:
                print(f"❌ Erro ao inicializar client Gemini: {e}")
                self.llm_enabled = False

            if self.groq_api_key:
                if self.use_groq_first:
                    print("✅ Modo Turbo Ativado: Usando Groq (Llama 3) como PRIMEIRA OPÇÃO para classificação.")
                else:
                    print("✅ Fallback Ativado: Groq (Llama 3)")

    # Método interno com retry para o Gemini
    @retry(
        retry=retry_if_exception_type(Exception), 
        wait=wait_exponential(multiplier=2, min=4, max=60),
        stop=stop_after_attempt(5),
        before_sleep=lambda retry_state: print(f"⚠️ Erro no Gemini (Tentativa {retry_state.attempt_number})...")
    )
    def _call_gemini_with_retry(self, prompt):
        # Chamada atualizada SDK v1+
        return self.client.models.generate_content(
            model=self.model_name,
            contents=prompt
        )

    def analyze_with_llm(self, text, duration=0.0, rms=0.0, is_beep=False, forensic_data=None):
        if not self.llm_enabled and not (self.use_groq_first and self.groq_api_key):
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

        # Contexto Forense (se disponível) — SEMPRE visível ao LLM como PRIMEIRA prioridade
        forensic_context_str = ""
        if forensic_data:
             spectral_prob = forensic_data.get('spectral_machine_prob')
             spectral_warning = forensic_data.get('spectral_warning', False)
             f_duration = forensic_data.get('duration', duration)

             spectral_alert = ""
             if spectral_warning and spectral_prob is not None:
                 spectral_alert = f"""
!!! ATENÇÃO PRIORITÁRIA: Análise espectral indica ALTA PROBABILIDADE de voz sintética
(TTS/URA). Score espectral de máquina = {spectral_prob:.2f} (limiar crítico: 0.50).
ISTO INCLINA FORTEMENTE PARA ATENDIMENTO_MAQUINA. Classifique como HUMANO APENAS se
há resposta contextual, emoção clara ou conversa bidirecional inequívoca.
Frases como 'se você está aqui, senhor', 'deixe a sua mente', 'diga seu nome' SÃO frases de URA!
!!!"""
             elif spectral_prob is not None and spectral_prob >= 0.25:
                 spectral_alert = f"\nATENÇÃO: Indicadores moderados de voz sintética (Score espectral={spectral_prob:.2f}). Analise com cuidado."

             score_val = forensic_data.get('score')
             score_str = f"{score_val:.2f}" if score_val is not None else "N/A"

             # Alerta de duração específico para áudios muito curtos
             duration_alert = ""
             if f_duration is not None and f_duration < 5.0:
                 duration_alert = f"\n!!! DURAÇÃO CRÍTICA: {f_duration:.1f}s é MUITO CURTO. URAs/TTS falam em blocos de 1-4s. Texto em áudio muito curto NÃO é evidência de humanidade. Priorize o Score Forense acima da transcrição. !!!"
             elif f_duration is not None and f_duration < 12.0:
                 duration_alert = f"\nATENÇÃO DURAÇÃO: {f_duration:.1f}s é curto. Frases articuladas em chamadas curtas são frequentemente URA/TTS."

             forensic_context_str = f"""
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
METADADOS FORENSES — PRIORIDADE MÁXIMA (leia antes da transcrição):
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
- Score Sintético: {score_str} (Interpretação: {forensic_data.get('verdict', 'N/A')})
- Falantes Detectados: {forensic_data.get('num_speakers', 0)}
- Taxa de Sobreposição (Overlap): {forensic_data.get('overlap_ratio', 0):.1%}
- Análise Espectral/Detalhes: {forensic_data.get('spectral_verdict', 'N/A')}
{duration_alert}
{spectral_alert}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

        # Prompt melhorado com mais contexto
        texto_final = text if text.strip() else "[MUDO/RUÍDO - Nenhuma fala isolada detectada pelo filtro]"
        
        vad_alert = ""
        if not text.strip() and forensic_data and forensic_data.get('score', 0) <= -0.15:
             vad_alert = """
!!! ATENÇÃO: O TEXTO ESTÁ VAZIO MAS A LINHA ESTÁ ATIVA COM SOBREPOSIÇÃO HUMANA !!!
O filtro de áudio (VAD) removeu todo o som porque a URA e um HUMANO estavam descrevendo um ruído complexo juntos (Falantes detectados fisicamente).
Baseado nestes metadados forenses, você DEVE classificar este áudio como HUMANO, pois há interação na linha.
!!!"""

        prompt = f"""
Você é um auditor especializado em classificação de chamadas telefônicas.

CONTEXTO DO ÁUDIO:
- Transcrição: "{texto_final}"
- Duração: {duration:.1f}s
- RMS Médio: {rms:.4f} {"(Áudio ativo)" if rms > 0.01 else "(Baixo volume)"}
- Beep Detectado: {"Sim" if is_beep else "Não"}
{vad_alert}
{forensic_context_str}

CONTEXTO HISTÓRICO (RAG):
{rag_context if rag_context else "Nenhum padrão similar encontrado no histórico."}

CATEGORIAS DISPONÍVEIS:
1. ATENDIMENTO_MAQUINA - Correio de voz, secretária eletrônica, mensagem automática
2. ANUNCIO_OPERADORA - Mensagem gravada da operadora (número inexistente, fora de área, etc)
3. HUMANO - Interação humana real com diálogo
4. FALHA_SINAL - Queda imediata (<3s) ou áudio corrompido
5. CLIENTE_MUDO - Silêncio de 3-9s sem fala detectada
6. LIGACAO_MUDA - Silêncio prolongado >9s ou ruído sem fala
7. OUTRO - Caso não categorizado ou ambíguo

INSTRUÇÕES FUNDAMENTAIS DE DECISÃO (siga esta ordem de prioridade):

[PRIORIDADE 1 — FÍSICA DO ÁUDIO (Score Forense)]
- Score > 0.60 → CERTEZA DE MÁQUINA: classifique como ATENDIMENTO_MAQUINA independente do texto.
- Score entre 0.30 e 0.60 → SUSPEITA FORTE: classifique como ATENDIMENTO_MAQUINA SALVO SE houver conversa claramente reativa e humana (ex: recusa pessoal, emoção, contexto concreto e específico). Texto genérico ou frases curtas sem contexto NÃO são evidência de humanidade nesse range.
- Score entre 0.05 e 0.30 → SUSPEITA MODERADA: use todas as evidências. Priorize a qualidade da transcrição e o número de falantes.
- Score entre -0.10 e 0.05 → INCERTO: decida pelo texto e pela diarização.
- Score <= -0.10 → INDICATIVO DE HUMANO: classifique como HUMANO, mesmo sem texto expressivo.

[PRIORIDADE 2 — DURAÇÃO + CONTEXTO]
- Áudio < 5s com qualquer fala articulada: SUSPEITA MÁXIMA de TTS/URA. URAs falam em blocos de 1-4s.
- Áudio < 12s com frases complexas ou genéricas ("deixe a sua mente", "se você dissesse o nome", "diga seu nome", "um momento", "a questão é"): ATENDIMENTO_MAQUINA.
- Humanos em <12s falam de forma REATIVA ("alô?", "oi", "quem é?") — não fazem discursos.

[PRIORIDADE 3 — TEXTO (menor peso — pode ser URA conversacional)]
- Texto sozinho NÃO é suficiente para classificar como HUMANO se Score >= 0.05 e duração < 15s.
- Textos de 1-3 palavras como "alô" ou "oi" podem ser URA simulando atendimento — verifique o Score.
- Textos longos e contextuais com Score negativo → provavelmente HUMANO.

[OUTRAS REGRAS — BEEP]
- ATENÇÃO: Existem dois tipos de beep. Leia antes de classificar:
  * Beep PABX_RECORDER (beep curtíssimo de gravação do sistema): NÃO é indicador de máquina. IGNORE completamente.
  * Beep VOICEMAIL ou URA: é indicador forte de máquina, mas com exceções:
    - Se Score Forense <= -0.15 (humano) E Beep VOICEMAIL presente → HUMANO tem prioridade. Beep pode ser falso positivo.
    - Se Score Forense > 0.05 E Beep VOICEMAIL presente com texto gravado → ATENDIMENTO_MAQUINA.
    - Se Tipo de Beep = "TOQUE" sem fala: Score <= -0.15 → CLIENTE_MUDO; Score > 0.3 → ATENDIMENTO_MAQUINA.
    - Se Tipo de Beep = "CAIXA" com texto E Score > 0.0 → ATENDIMENTO_MAQUINA.
- Se a análise Espectral der ALERTA de Voz Sintética → ATENDIMENTO_MAQUINA.

Responda APENAS em JSON válido estrito, sem formatação markdown:
{{ "categoria": "HUMANO", "confianca": "ALTA|MEDIA|BAIXA", "razao": "explicação detalhada focada no peso forense" }}
"""

        # OPÇÃO 1: GROQ PRIMEIRO (Prioridade Máxima)
        if self.use_groq_first and self.groq_api_key:
             print("   ⚡ Enviando para Groq (Llama 3)...")
             fallback_res = self.call_groq_fallback(prompt)
             if fallback_res:
                 return json.dumps(fallback_res)
             else:
                 print("   ⚠️ Groq falhou. Tentando Gemini como backup...")
                 # Se falhar, cai para o bloco do Gemini abaixo (se tiver chave)
                 if not self.api_key:
                      return json.dumps({"categoria": "OUTRO", "razao": "Falha no Groq e sem Gemini", "confianca": "BAIXA"})

        # Lógica de Circuit Breaker / Sticky Fallback (Legado)
        if getattr(self, "fallback_mode_active", False) and self.groq_api_key:
            print("⚡ Modo Fallback Ativo: Usando Groq direto.")
            fallback_res = self.call_groq_fallback(prompt)
            if fallback_res: 
                return json.dumps(fallback_res)
            else:
                return json.dumps({"categoria": "OUTRO", "razao": "Falha total APIs IA", "confianca": "BAIXA"})

        # Tenta Gemini (Principal ou Backup)
        try:
            response = self._call_gemini_with_retry(prompt)
            return response.text.replace('```json', '').replace('```', '').strip()
            
        except Exception as e:
            print(f"❌ Gemini falhou: {e}")
            
            # Se a estratégia era Gemini First e falhou, tenta Groq
            if self.groq_api_key and not self.use_groq_first:
                print("🛡️ ativando Fallback PERMANENTE: Groq (Llama 3)...")
                self.fallback_mode_active = True
                
                fallback_res = self.call_groq_fallback(prompt)
                if fallback_res:
                    return json.dumps(fallback_res)
                
            return json.dumps({"categoria": "OUTRO", "razao": "Falha APIs (Gemini Off)", "confianca": "BAIXA"})



    # Sobrescrevemos o método classify para injetar a inteligência no final
    # Sobrescrevemos o método classify para injetar a inteligência no final
    def classify(self, file_path):
        # 1. Roda toda a lógica original (Silêncio, Beep, Transcrição Básica)
        result = super().classify(file_path)
        
        # ---------------------------------------------------
        # NOVO: Filtro Forense Universal (Executa IMEDIATAMENTE após base)
        # O objetivo é impedir que RAG ou Regras aceitem cegamente humanos.
        # ---------------------------------------------------
        forensic_veto = False
        # Só roda forense se tiver duração mínima (10s)
        duration = result.get('duracao', 0)

        # ──────────────────────────────────────────────────────────────────────────
        # DUPLA CHECAGEM 1: Beep Físico Pré-Atendimento
        # ──────────────────────────────────────────────────────────────────────────
        has_early_beep = False
        if self.forensic_enabled:
            try:
                from src.forensic_analyzer import detect_early_beep
                has_early_beep, beep_type, _ = detect_early_beep(file_path)
                if has_early_beep:
                    result["is_beep"] = True
                    result["beep_type"] = beep_type
                    result["detalhes"] = result.get("detalhes", "") + f" [BEEP {beep_type} DETECTADO]"
                    print(f"   🚨 BEEP {beep_type} DETECTADO na forense prévia!")
                elif beep_type == "PABX_RECORDER":
                    result["detalhes"] = result.get("detalhes", "") + " [BEEP PABX GRAVADOR - ignorado]"
                    print(f"   ℹ️  Beep de gravação PABX detectado e IGNORADO (não influi no score)")
            except Exception as e:
                print(f"   ⚠️ Falha ao checar beep inicial forense: {e}")


        # ──────────────────────────────────────────────────────────────────────────
        # NOVO: Verificação Espectral para Chamadas Curtas com Heurística HUMANO
        # Problema: chamadas curtas (< 10s) ignoram o forense completo.
        # Se a heurística votou HUMANO com base só na transcrição, e o áudio é
        # curto, existe alto risco de ser TTS/URA (voz sintética com palavras
        # naturais). A análise espectral sozinha (sem diarização) é suficiente
        # para detectar a periodicidade de voz sintética.
        # ──────────────────────────────────────────────────────────────────────────
        classification_now = result.get("classificacao", "").upper()
        rms_now = result.get("rms", 0.0)
        
        # ⚠️ O áudio de 3.8s ("se você está aqui senhor") não cai em nenhuma heurística
        # e sai da base como ERRO / EDGE CASE. Portanto, a verificação espectral DEVE
        # rodar para TODOS os áudios curtos que tenham voz (RMS > 0.005),
        # não apenas os previamente classificados como HUMANO.
        # Limiar 0.005 captura IVRs com volume moderado/baixo que antes escapavam.
        # Evita analisar espectro de ruído puro (Mudo/Falha) para não acionar falso robô por periodicidade estática
        is_mute_or_fail = any(kw in classification_now for kw in ["MUD", "FALHA", "REJEIÇÃO", "PRESA", "DELAY"])

        if (duration < 4.0 and rms_now > 0.005 and self.forensic_enabled and not is_mute_or_fail):            
            print(f"   🔬 Verificação Espectral: Áudio curto e ativo ({duration:.1f}s, RMS={rms_now:.3f}) - Classe base: {classification_now}")
            try:
                from src.forensic_analyzer import analyze_spectral_features
                spectral = analyze_spectral_features(file_path)
                
                # Indicadores espectrais de voz sintética (TTS/URA):
                # - f0_periodicity_ratio alto → voz muito regular = sintética
                # - zcr_std alto indica instabilidade sonora orgânica (sussurro, respiração humana constante cruzando o eixo zero caóticamente)
                f0_period   = spectral.get("f0_periodicity_ratio", 0.0)
                spec_flat   = spectral.get("spectral_flatness", 0.5)
                # O forensic analyzer agora traz o zcr
                zcr_std     = spectral.get("zcr_std", 0.0)
                rms         = result.get("rms", 0.05)
                
                # Score simples: alta periodicidade F0 + baixa "sujeira" espectral = máquina
                machine_prob = 0.0
                reasons = []
                
                if f0_period > 0.80:
                    machine_prob += 0.5
                    reasons.append(f"F0 muito periódico ({f0_period:.2f})")
                elif f0_period > 0.65:
                    machine_prob += 0.25
                    reasons.append(f"F0 moderadamente periódico ({f0_period:.2f})")
                    
                if spec_flat < 0.05:
                    machine_prob += 0.35
                    reasons.append(f"Espectro muito limpo ({spec_flat:.3f})")
                elif spec_flat < 0.12:
                    machine_prob += 0.15
                    reasons.append(f"Espectro limpo ({spec_flat:.3f})")
                
                # Áudio muito curto COM voz ativa = suspeito (URA curta ou TTS de bip)
                if duration < 5.0 and rms > 0.015:
                    machine_prob += 0.30
                    reasons.append(f"Áudio MUITO curto e ativo ({duration:.1f}s, RMS={rms:.3f}) - Risco Alto de Fragmento URA")
                    
                if has_early_beep:
                    machine_prob += 1.0
                    reasons.append(f"Veto Sintético Absoluto: Beep Pré-Atendimento")

                # ABSOLVIÇÃO FORENSE (Ruído Humano):
                # Se acumulamos probabilidade de máquina, mas o ZCR for MUITO instável (std > 0.05)
                # Isso indica fortemente Fricativas/Sussurros de um Humano ou ruído de ambiente vivo.
                if machine_prob > 0 and zcr_std > 0.05 and not has_early_beep:
                    machine_prob -= 0.25 # Dá o benefício da dúvida
                    reasons.append(f"ZCR Instável humano/fricativo detectado descontou penalidade (STD={zcr_std:.3f})")
                
                # Garante que não baixe de zero
                machine_prob = max(0.0, machine_prob)
                
                result["spectral_machine_prob"] = round(machine_prob, 2)
                print(f"   📊 Score Espectral de Máquina: {machine_prob:.2f} | Razões: {', '.join(reasons) if reasons else 'nenhuma'}")
                
                if machine_prob >= 0.5:
                    print(f"   ⚠️ ESPECTRO INDICA MÁQUINA ({machine_prob:.2f}) → Forçando confirmação via LLM")
                    result["force_llm"] = True
                    result["detalhes"] = result.get("detalhes", "") + \
                        f" [SUSPEITA ESPECTRAL: Indicadores de voz sintética detectados em chamada curta. Score={machine_prob:.2f}. {'; '.join(reasons)}]"
                elif machine_prob >= 0.25:
                    print(f"   ℹ️ ESPECTRO INCERTO ({machine_prob:.2f}) → LLM vai confirmar de qualquer forma")
                    result["detalhes"] = result.get("detalhes", "") + \
                        f" [ATENÇÃO ESPECTRAL: Score={machine_prob:.2f}. {'; '.join(reasons)}]"
                else:
                    print(f"   ✅ ESPECTRO CONFIRMA HUMANO ({machine_prob:.2f})")
                    result["detalhes"] = result.get("detalhes", "") + \
                        f" [Espectro confirma humano (Score={machine_prob:.2f})]"
                        
            except Exception as e:
                print(f"   ⚠️ Verificação espectral curta falhou: {e}")

        # ──────────────────────────────────────────────────────────────────────────
        # NOVO: Score Forense Parcial para áudios CURTOS (< 5s)
        # Para que o LLM sempre receba forensic_score mesmo em chamadas curtíssimas
        # (sem diarização, apenas espectral + beep + keywords)
        # ──────────────────────────────────────────────────────────────────────────
        if duration < 5.0 and self.forensic_enabled and "forensic_score" not in result:
            try:
                from src.forensic_analyzer import compute_forensic_score, analyze_spectral_features
                spectral_curto = result.get("spectral_features")
                if not spectral_curto:
                    spectral_curto = analyze_spectral_features(file_path)
                transcricao_curta = result.get("transcricao", "")
                score_parcial, details_parcial = compute_forensic_score(
                    overlap_ratio=0.0,
                    turns=0,
                    spectral=spectral_curto,
                    num_speakers=0,
                    transcricao=transcricao_curta.lower(),
                    is_likely_human_dialogue=False,
                    has_early_beep=has_early_beep
                )
                result["forensic_score"] = score_parcial
                result["forensic_details"] = "; ".join(details_parcial) + " [PARCIAL: sem diarização]"
                print(f"   📊 Score Forense Parcial (áudio curto {duration:.1f}s): {score_parcial:.2f}")
            except Exception as e:
                print(f"   ⚠️ Score forense parcial falhou: {e}")
        # ──────────────────────────────────────────────────────────────────────────
        # NOVO (v4.1.2): Proteção de Silêncio/Mudo
        # Se o sistema já identificou Silêncio (LIGAÇÃO MUDA) pela regra de RMS, 
        # nós pulamos a análise forense pesada para evitar falsos positivos
        # de Robô (visto que o silêncio absoluto tem baixa variância tonal).
        classification_upper = result.get("classificacao", "").upper()
        if "LIGAÇÃO MUDA" in classification_upper or "LIGACAO MUDA" in classification_upper:
            print(f"   🤫 Silêncio detectado (RMS: {result.get('rms',0):.5f}) - Respeitando veredito e pulando Forense.")
            return result
        # ──────────────────────────────────────────────────────────────────────────

        # ─── GUARD RAG: Veredito Final do RAG encerra todo o pipeline ─────────────
        # Se o classifier.py já definiu rag_final_verdict, não há nada a processar aqui.
        # RAG Acústico com score ≥ 0.72 é mais confiável que forensics ou LLM para padrões conhecidos.
        if result.get("rag_final_verdict"):
            cat_rag = result["rag_final_verdict"]
            padrao_rag = result.get("padrao_rag", "")
            score_rag = result.get("score_sintetico", 0.0)
            print(f"   🏆 RAG GUARD: Veredito '{cat_rag}' de '{padrao_rag}' (Score={score_rag:.3f}) — Forense e LLM ignorados.")
            result["categoria"] = cat_rag
            result["classificacao"] = cat_rag
            result["confianca"] = "ALTA"
            return result
        # ──────────────────────────────────────────────────────────────────────────
        
        if duration >= 5.0:
            # Garante que o diarizador está carregado (Lazy Loading)
            if self.diarizer is None:
                try:
                    from src.diarization import SpeakerDiarizer
                    self.diarizer = SpeakerDiarizer()
                    self.diarizer.load_model()
                except Exception as e:
                    print(f"   ⚠️ Falha ao carregar diarizador para análise universal: {e}")

            if self.diarizer:
                print(f"   🔍 Iniciando Análise Forense Universal ({duration:.1f}s)...")
                
                # Recupera dados espectrais se já rolou
                spectral = result.get("spectral_features", {})
                if not spectral and hasattr(self, 'analyze_spectral_features'):
                     try:
                         from src.forensic_analyzer import analyze_spectral_features
                         spectral = analyze_spectral_features(file_path)
                     except: 
                         spectral = {}

                # Tenta recuperar dados de diarização já processados pela base
                num_speakers = result.get("num_speakers", 0)
                overlap_ratio = result.get("overlap_ratio", 0.0)
                turns = result.get("trocas_turno", 0)
                is_human_dialogue = num_speakers >= 2 and turns >= 2

                # Se a base pulou a diarização (ex: por causa do RAG Early Check), 
                # mas agora o Forensic precisa dela (ex: p/ Veto), executamos.
                if num_speakers == 0:
                    try:
                        diar_result = self.diarizer.process_file(file_path)
                        num_speakers = diar_result.get("num_speakers", 0)
                        overlap_ratio = diar_result.get("overlap_ratio", 0.0)
                        turns = diar_result.get("turns", 0)
                        is_human_dialogue = diar_result.get("is_likely_human_dialogue", False)
                        
                        # Atualiza o dicionário principal para o LLM ver
                        result["num_speakers"] = num_speakers
                        result["overlap_ratio"] = overlap_ratio
                        result["trocas_turno"] = turns
                    except Exception as e:
                        print(f"   ⚠️ Erro na diarização forense (fallback): {e}")

                try:
                    # Transcrição já está em result["transcricao"]
                    transcricao_lower = result.get("transcricao", "").lower().strip()
                    
                    # Importa função de score
                    from src.forensic_analyzer import compute_forensic_score
                    
                    # Calcula Score
                    score, details = compute_forensic_score(
                        overlap_ratio=overlap_ratio, 
                        turns=turns, 
                        spectral=spectral, 
                        num_speakers=num_speakers, 
                        transcricao=transcricao_lower,
                        is_likely_human_dialogue=is_human_dialogue,
                        has_early_beep=has_early_beep
                    )
                        
                    print(f"   📊 Score Forense: {score:.2f} | Falantes: {num_speakers} | Overlap: {overlap_ratio:.1%}")
                    
                    # Armazena metadados
                    result["forensic_score"] = score
                    result["forensic_details"] = "; ".join(details)
                    result["num_speakers"] = num_speakers
                    result["overlap_ratio"] = overlap_ratio
                    # Armazena valores espectrais BRUTOS para o veto pós-LLM
                    # O score resume tudo; os valores brutos permitem verificar
                    # diretamente se a física indica áudio sintético (sem depender
                    # de limiares do score agregado).
                    if spectral:
                        result["spectral_raw"] = spectral
                        print((
                            f"   🔬 Espectral Bruto: "
                            f"centroid_std={spectral.get('centroid_std',0):.0f} | "
                            f"rolloff={spectral.get('rolloff_mean',0):.0f}Hz | "
                            f"flatness={spectral.get('flatness_mean',0):.4f}"
                        ))

                    if score <= -0.15:
                        print(f"   🛡️ FORENSE VETOU MÁQUINA! Detectado HUMANO/INCERTO (Score {score:.2f}). Forçando LLM.")
                        forensic_veto = True
                        result["force_llm"] = True # Força saida para LLM ignorando RAG
                        result["detalhes"] += f" [VETO FORENSE: Score {score:.2f}]"
                        
                        # Cancela vereditos automáticos anteriores
                        detalhes_upper = result.get("detalhes", "").upper()
                        if "RAG HIT" in detalhes_upper or "RAG SEMANTIC MATCH" in detalhes_upper:
                             print(f"   🚫 RAG HIT cancelado pelo Forense.")
                             result["classificacao"] = "INCERTO (RAG VETADO)"
                    elif score >= 0.60:
                         # ──────────────────────────────────────────────────────────────────
                         # VETO DE MÁQUINA INTELIGENTE (v4.3)
                         # Distingue silêncio digital (máquina) de ruído de presença humana:
                         #   RMS < 0.01  → silêncio absoluto/digital → URA aguardando DTMF → MÁQUINA
                         #   RMS 0.01-0.05 → ruído ambiente (respiração, AC) → humano quieto → CLIENTE MUDO
                         # Só aplica a distinção se: base era CLIENTE MUDO + sem transcrição.
                         # Se tiver voz transcrita, ignora (o forense tem autoridade plena).
                         # ──────────────────────────────────────────────────────────────────
                         rms_val = result.get("rms", 0.0)
                         base_class = result.get("classificacao", "").upper()
                         transcricao_veto = result.get("transcricao", "")
                         has_voice = bool(transcricao_veto.strip())
                         word_count_veto = len(transcricao_veto.split())

                         # ──────────────────────────────────────────────────────────────────
                         # PROTEÇÃO ANTI-VETO: Diálogo humano longo
                         # Uma URA/máquina NÃO gera 25+ palavras de conversa bidirecional
                         # em 30+ segundos. O beep inicial do PABX/gravador pode inflar
                         # artificialmente o score — não deve punir chamadas humanas longas.
                         # Ação: redirecionar para LLM em vez de veto direto.
                         # ──────────────────────────────────────────────────────────────────
                         is_long_human_dialogue = (
                             duration >= 20.0
                             and word_count_veto >= 8
                         )

                         is_ambient_human_silence = (
                             "CLIENTE MUDO" in base_class
                             and 0.01 <= rms_val < 0.05
                             and not has_voice
                         )

                         if is_long_human_dialogue:
                             # Chamada longa com muitas palavras → beep inicial provavelmente é do gravador
                             # Forense não tem autoridade para vetar — envia para LLM decidir
                             print(f"   🛡️ PROTEÇÃO ANTI-VETO: {duration:.0f}s + {word_count_veto} palavras → Diálogo longo suspeito de humano. Forçando LLM.")
                             result["force_llm"] = True
                             result["detalhes"] += f" [PROTEÇÃO DIÁLOGO LONGO: {word_count_veto}p {duration:.0f}s - Score {score:.2f} ignorado, enviando p/ LLM]"
                         elif is_ambient_human_silence:
                             # Ruído de presença humana: forense não tem autoridade para vetar → CLIENTE MUDO preservado
                             print(f"   ⚠️ FORENSE: Score {score:.2f} suspeita máquina, mas RMS {rms_val:.5f} indica presença humana (ruído ambiente) → CLIENTE MUDO preservado.")
                             result["detalhes"] += f" [Forense abstém: RMS ambiente ({rms_val:.5f}) indica presença humana, não silêncio digital]"
                         else:
                             # Silêncio absoluto (< 0.01) OU voz curta → forense tem autoridade plena
                             print(f"   🤖 FORENSE VETOU HUMANO! Confirmado ROBÔ (Score {score:.2f}). Bypass LLM.")
                             result["classificacao"] = "ATENDIMENTO DE MÁQUINA"
                             result["detalhes"] += f" [VETO FORENSE: Máquina Confirmada (Score {score:.2f})]"
                             result["force_llm"] = False
                             should_skip = True

                except Exception as e:
                    print(f"   ⚠️ Erro na análise forense: {e}")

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
            "LIGAÇÃO MUDA",
            "DELAY"
        ]
        
        # Verifica se a classificação contém alguma das palavras-chave
        should_skip = any(keyword in classification_upper for keyword in skip_keywords)
        
        # CORREÇÃO PÓS-ANÁLISE (User Feedback):
        # Regra determinística universal: qualquer transcrição com texto inequívoco de
        # voicemail/caixa postal/redirecionamento é ATENDIMENTO DE MÁQUINA — independente
        # do que o forense ou o LLM disseram. Texto de máquina é evidência direta.
        transcricao_lower = result.get("transcricao", "").lower().strip()

        # ─── Keywords de Voicemail / Caixa Postal / Redirecionamento ──────────────
        # Inclui todas as variações encontradas em campo (operadoras BR + ERPs + PABX)
        keywords_caixa_postal = [
            # Deixar mensagem
            "deixe sua mensagem",
            "deixe a sua mensagem",
            "deixe seu recado",
            "deixe uma mensagem",
            "deixar uma mensagem",
            "deixar seu recado",
            "grave sua mensagem",
            "grave seu recado",
            "gravar um recado",
            "gravar uma mensagem",
            "grave uma mensagem",
            "pode gravar",
            # Após o sinal/bip
            "após o sinal",
            "apos o sinal",
            "após o bip",
            "apos o bip",
            "após o beep",
            "apos o beep",
            "cobrada após o bip",
            "cobrada apos o bip",
            # Caixa postal / correio de voz
            "caixa postal",
            "caixa de mensagens",
            "correio de voz",
            "correio vocal",
            "mensagem de voz",
            "voicemail",
            "voice mail",
            "voice-mail",
            # Encaminhamento (variações de campo detectadas)
            "encaminhada ao voicemail",
            "encaminhada ao voice mail",
            "encaminhada ao correio de voz",
            "encaminhada a caixa postal",
            "encaminhada à caixa postal",
            "encaminhada para a caixa postal",
            "encaminhada para a caixa de mensagens",
            "encaminhada para o sistema de gravação",
            "foi encaminhada",
            "sua ligação foi encaminhada",
            "sua chamada foi encaminhada",
            "sua chamada está sendo encaminhada",
            "sua chamada será encaminhada",
            "ligação foi encaminhada",
            "chamada foi encaminhada",
            # Enviar mensagem
            "enviar uma mensagem",
            "enviar seu recado",
            "enviar uma mensagem de voz",
            # Outros padrões de secretária / atendedor
            "não está disponível",
            "não está disponivel",
            "nao esta disponivel",
            "momento não pode atender",
            "no momento não pode",
            "no momento nao pode",
            "tente ligar mais tarde",
            "ligue mais tarde",
        ]
        # ─────────────────────────────────────────────────────────────────────────

        has_voicemail_text = any(k in transcricao_lower for k in keywords_caixa_postal)

        # REGRA UNIVERSAL: intercepta qualquer classificação quando texto é de voicemail
        # (não apenas LIGAÇÃO MUDA — também pega casos onde o LLM errou)
        if has_voicemail_text:
            print(f"   ⚠️ VETO VOICEMAIL: Texto inequívoco de caixa postal/redirecionamento detectado. Forçando MÁQUINA.")
            result["classificacao"] = "ATENDIMENTO DE MÁQUINA"
            result["detalhes"] = result.get("detalhes", "") + " [VETO VOICEMAIL: Texto de redirecionamento/caixa postal detectado na transcrição]"
            return self.normalize_result(result)

        # Regra para evitar falso positivo de HUMANO em URA específica (Feedback da IA Review)
        # "olá se você disser seu nome" -> MÁQUINA
        # MAS, se tiver veto forense, IGNORAMOS essa regra e deixamos o LLM decidir!
        ura_phrases = [
            "olá se você disser seu nome",
            "ola se voce disser seu nome",
            "não sei dizer seu nome",
            "nao sei dizer seu nome",
            "se você disser seu nome",
            # Variantes com conjugação "dissesse" (detectadas em campo)
            "se você dissesse o nome",
            "se voce dissesse o nome",
            "se você dissesse seu nome",
            "você dissesse o nome",
            "dissesse o nome e",
            "diga o seu nome",
            "fale o seu nome",
        ]
        is_ura_falsa = any(phrase in transcricao_lower for phrase in ura_phrases)

        if is_ura_falsa and not forensic_veto:
             print(f"   ⚠️ CORREÇÃO: Padrão URA 'Disser seu nome' detectado. Forçando MÁQUINA.")
             result["classificacao"] = "ATENDIMENTO DE MÁQUINA"
             result["detalhes"] += " [Auto-Correction: URA 'Disser seu nome' conhecida]"
             return self.normalize_result(result)

        # Regra solicitada: "beleza" -> MÁQUINA
        # Geralmente é um bot que fala "Beleza" e desliga ou espera interação.
        clean_text = transcricao_lower.replace(".", "").replace(",", "").replace("!", "").replace("?", "").strip()
        
        machine_hallucinations = ["beleza", "beleza hoje", "beleza pura"]
        
        if clean_text in machine_hallucinations and not forensic_veto:
             print(f"   ⚠️ CORREÇÃO: Alucinação/Bot '{clean_text}' detectado. Forçando MÁQUINA.")
             result["classificacao"] = "ATENDIMENTO DE MÁQUINA"
             result["detalhes"] += f" [Auto-Correction: Padrão '{clean_text}' conhecido]"
             return self.normalize_result(result)



        # Também verifica se foi classificado pelo RAG (detecta nos detalhes)
        detalhes_upper = result.get("detalhes", "").upper()
        if "RAG SEMANTIC MATCH" in detalhes_upper or "RAG HIT" in detalhes_upper:
            should_skip = True
            result["metodo"] = "RAG (Memória)" # Garante que apareça no CSV
        
        if "RAG NEAR-MISS" in detalhes_upper:
            should_skip = False
            # Não define método aqui pois vai para LLM
            print(f"   🔍 RAG Near-Miss detectado - FORÇANDO análise via LLM")
        
        # LÓGICA SOLICITADA: Se for HUMANO, força LLM para garantir (Double Check)
        # MAS, se o forense já vetou como MÁQUINA absoluta, NÃO reavaliamos para evitar que o LLM estrague.
        if "HUMANO" in classification_upper and not (result.get("forensic_score", 0) >= 0.4):
            print(f"   🛡️ HUMANO detectado (Sem Veto Máquina) - FORÇANDO verificação via LLM (Double Check)")
            result["force_llm"] = True
            should_skip = False
        
        # NOVO: Verifica se há flag force_llm (edge cases que DEVEM passar pelo LLM)
        force_llm = result.get("force_llm", False)
        
        
        # (Bloco Forense Duplicado - Removido lógica redundante)
        if False:
            print(f"   🔍 Iniciando Análise Forense Universal ({duration:.1f}s)...")
            
            # Recupera dados espectrais se já rolou
            spectral = result.get("spectral_features", {})
            if not spectral and hasattr(self, 'analyze_spectral_features'):
                 # Fallback se não veio do super
                 try:
                     from src.forensic_analyzer import analyze_spectral_features
                     spectral = analyze_spectral_features(file_path)
                 except: 
                     spectral = {}

            # Roda Diarização
            try:
                diar_result = self.diarizer.process_file(file_path)
                num_speakers = diar_result.get("num_speakers", 0)
                overlap_ratio = diar_result.get("overlap_ratio", 0.0)
                turns = diar_result.get("turns", 0)
                is_human_dialogue = diar_result.get("is_likely_human_dialogue", False)
                
                # Importa função de score
                from src.forensic_analyzer import compute_forensic_score
                
                # Calcula Score
                score, details = compute_forensic_score(
                    overlap_ratio=overlap_ratio, 
                    turns=turns, 
                    spectral=spectral, 
                    num_speakers=num_speakers, 
                    transcricao=transcricao_lower,
                    is_likely_human_dialogue=is_human_dialogue
                )
                
                print(f"   📊 Score Forense: {score:.2f} | Falantes: {num_speakers} | Overlap: {overlap_ratio:.1%}")
                
                # Armazena metadados para o relatório final
                result["forensic_score"] = score
                result["forensic_details"] = "; ".join(details)
                result["num_speakers"] = num_speakers
                result["overlap_ratio"] = overlap_ratio
                
                # LÓGICA DE VETO
                # Se o forense diz que é HUMANO (score <= -0.15) ou INCERTO,
                # nós VETAMOS qualquer decisão automática de RAG ou regra simples.
                if score <= -0.15:
                    print(f"   🛡️ FORENSE VETOU MÁQUINA! Detectado HUMANO/INCERTO (Score {score:.2f}). Forçando LLM.")
                    forensic_veto = True
                    result["detalhes"] += f" [VETO FORENSE: Score {score:.2f}]"
                    
                    # Se tinha dado RAG, avisa que foi cancelado
                    if "RAG HIT" in detalhes_upper:
                        print(f"   🚫 RAG HIT cancelado pelo Forense.")
                        result["classificacao"] = "INCERTO (RAG VETADO)" # Reseta pra forçar análise
                        
                elif score >= 0.4:
                     result["detalhes"] += " [Confirmado Robô pelo Forense]"

            except Exception as e:
                print(f"   ⚠️ Erro na análise forense: {e}")
                # Continua para o LLM sem dados forenses
        # ---------------------------------------------------
        
        if should_skip and not force_llm:
            # Já foi classificado com alta confiança (RAG, regras, etc) - não precisa LLM
            return result
        
        if force_llm:
            print(f"   🔥 force_llm=True detectado - FORÇANDO análise LLM mesmo com classificação prévia")


        # Se temos texto OU temos um veto forense humano claro (mesmo sem texto do VAD), o LLM deve agir
        f_score = result.get("forensic_score", 1.0)
        has_human_physics = f_score <= -0.15 and result.get("num_speakers", 0) > 0
        
        if self.llm_enabled and (result["transcricao"] or has_human_physics or force_llm):
            print(f"   🤖 Enviando para IA analisar contexto...")
                
            # Usa campos explícitos (sem parsing de string)
            duration = result.get("duracao", 0.0)
            rms = result.get("rms", 0.0)
            is_beep = result.get("is_beep", False)

            # Reconstrói contexto forense se disponível
            forensic_context = None
            if "forensic_score" in result or "spectral_machine_prob" in result:
                f_score_val = result.get("forensic_score")
                # Veredicto forense com GRAU DE CONFIANÇA (para orientar o LLM com precisão)
                if f_score_val is None:
                    f_verdict = "INDETERMINADO"
                elif f_score_val <= -0.15:
                    f_verdict = "HUMANO (score negativo — reduz suspeita de máquina)"
                elif f_score_val <= 0.05:
                    f_verdict = "INCERTO — zona neutra, texto não é suficiente para decidir"
                elif f_score_val <= 0.30:
                    f_verdict = "SUSPEITA DE MÁQUINA (score positivo fraco — texto genérico deve ser interpretado como URA)"
                else:
                    f_verdict = "MÁQUINA (score alto — evidência física forte de síntese)"
                forensic_context = {
                    "score": f_score_val,
                    "verdict": f_verdict,
                    "num_speakers": result.get("num_speakers", 0),
                    "overlap_ratio": result.get("overlap_ratio", 0),
                    "spectral_verdict": result.get("forensic_details", "N/A"),
                    "duration": duration,
                    # espectral de chamadas curtas
                    "spectral_machine_prob": result.get("spectral_machine_prob"),
                    "spectral_warning": result.get("spectral_machine_prob", 0) >= 0.5
                }

            # Chama LLM com contexto completo
            llm_analysis = self.analyze_with_llm(
                result["transcricao"], 
                duration=duration,
                rms=rms,
                is_beep=is_beep,
                forensic_data=forensic_context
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
                    tx_raw = result.get("transcricao", "").strip().lower()

                    # ══════════════════════════════════════════════════════════════════
                    # SALVAGUARDA DE TURNO TEXTUAL (Pyannote-Bypass)
                    # Quando o Pyannote surdeja o 2º falante (falha em áudio comprimido),
                    # a transcrição ainda revela a troca de interlocutores. Detectamos
                    # padrões de pergunta→resposta de dois lados distintos.
                    # Se confirmado: força HUMANO e blinda contra qualquer veto forense.
                    # ══════════════════════════════════════════════════════════════════
                    def detect_turno_reativo(texto):
                        """
                        Retorna True quando a transcrição contém padrão de diálogo bidirecional:
                        uma chamada/pergunta E uma resposta de interlocutor diferente.
                        """
                        if not texto or len(texto.split()) < 6:
                            return False
                        # Padrões de abertura/chamada do lado A
                        abertura = ["alô", "alo", "posso falar", "quem fala", "com quem fala",
                                    "você ia", "eu ia", "tô ligando", "tava ligando"]
                        # Padrões de resposta clara do lado B (diferente de quem chama)
                        resposta_b = ["não pertence", "número errado", "engano", "não é daqui",
                                      "errou", "não é aqui", "não conheço", "não tenho",
                                      "pode deixar recado", "não posso atender", "deixa mensagem",
                                      "quem gostaria de falar", "de onde está ligando",
                                      "um momento", "aguarda", "transferindo",
                                      "não vou levar", "não tenho interesse"]
                        # Fechamento de diálogo (lado A fecha após ouvir resposta)
                        fechamento = ["desculpe", "obrigado", "tá bom", "tudo bem",
                                      "ok então", "entendi", "certo", "até mais"]

                        tem_abertura = any(p in texto for p in abertura)
                        tem_resposta = any(p in texto for p in resposta_b)
                        tem_fechamento = any(p in texto for p in fechamento)

                        # Diálogo confirmado: abertura + (resposta OU fechamento após resposta)
                        return tem_abertura and (tem_resposta or tem_fechamento)

                    turno_reativo_detectado = detect_turno_reativo(tx_raw)
                    duracao_longa = result.get("duracao", 0.0) >= 8.0
                    f_score_pre = result.get("forensic_score", 0.0)

                    if turno_reativo_detectado and duracao_longa and f_score_pre < 0.80:
                        # Pyannote falhou mas o texto prova o diálogo → forçar HUMANO
                        print(f"   🛡️ SALVAGUARDA DE TURNO: Diálogo bidirecional detectado na transcrição "
                              f"(Pyannote pode ter falhado). Score {f_score_pre:.2f} ignorado. → HUMANO")
                        final_result["categoria"] = "HUMANO"
                        final_result["razao"] = (
                            f"SALVAGUARDA TEXTUAL: Troca de interlocutores confirmada na transcrição "
                            f"(abertura + resposta de lado B + fechamento). "
                            f"Score físico {f_score_pre:.2f} atribuído a beep de discador/codec, "
                            f"não à qualidade da voz. Diarização possivelmente prejudicada pelo beep inicial. "
                            + final_result.get("razao", "")
                        )
                        final_result["confianca"] = "ALTA"
                        cat_ia = "HUMANO"

                    # Garantia Absoluta Pós-LLM: Se o Forense disse que é Robô, o LLM não pode reverter.
                    # Hierarquia de vetos por força crescente de evidência forense:
                    if cat_ia == "HUMANO" or "HUMANO" in cat_ia:
                        f_score = result.get("forensic_score", 0.0)
                        spec_score = result.get("spectral_machine_prob", 0.0)
                        num_sp = result.get("num_speakers", 0)
                        tx_lower = result.get("transcricao", "").strip().lower()
                        word_count = len(tx_lower.split()) if tx_lower else 0

                        # Keywords que APENAS humanos usam em conversa real (não URAs)
                        keywords_humano_fortes = [
                            "alô", "oi", "quem fala", "com quem fala", "tô aqui", "to aqui",
                            "pode falar", "sim senhor", "sim senhora", "tudo bem", "obrigado",
                            "vou pagar", "já paguei", "não consigo", "me chama", "qual é",
                            "tá bom", "ta bom", "tá certo", "ta certo", "pode sim",
                            "senhor", "senhora", "cpf", "boleto", "quitar", "veículo",
                            "posso falar", "desculpe", "desculpe o incômodo", "não pertence",
                            "esse número", "número errado", "engano", "você ia",
                        ]
                        has_strong_human_kw = any(kw in tx_lower for kw in keywords_humano_fortes)

                        # ── PROTEÇÃO ANTI-VETO: Diálogo Reativo Humano Confirmado ──────────
                        # Se o LLM deu HUMANO/ALTA + há keywords fortíssimas de diálogo real
                        # + duração longa + score na zona intermediária (< 0.60),
                        # o veto físico NÃO deve sobrepor evidência semântica irrefutável.
                        # Exemplo: "alô? posso falar? desculpe o incômodo" = humano inequívoco.
                        llm_confianca = final_result.get("confianca", "").upper()
                        duracao_audio = result.get("duracao", 0.0)
                        dialogo_reativo = (
                            has_strong_human_kw
                            and llm_confianca == "ALTA"
                            and duracao_audio >= 10.0
                            and f_score < 0.60   # Score abaixo do veto absoluto
                        )

                        if f_score >= 0.35 and not dialogo_reativo:
                            print(f"   🛑 CORREÇÃO PÓS-IA: VETO FORENSE FORTE (Score {f_score:.2f} >= 0.35). Revertendo HUMANO → MÁQUINA.")
                            final_result["categoria"] = "ATENDIMENTO DE MÁQUINA"
                            final_result["razao"] = (
                                f"VETO FORENSE: Score {f_score:.2f} > 0.35 — evidência física de síntese. "
                                f"[Parecer do LLM Descartado: {final_result.get('razao', '')}]"
                            )
                            final_result["confianca"] = "MÁQUINA/FÍSICO"

                        elif spec_score >= 0.30:
                            print(f"   🛑 CORREÇÃO PÓS-IA: VETO ESPECTRAL (Spec Score {spec_score:.2f} >= 0.30). Revertendo HUMANO → MÁQUINA.")
                            final_result["categoria"] = "ATENDIMENTO DE MÁQUINA"
                            final_result["razao"] = (
                                f"VETO ESPECTRAL: Score espectral {spec_score:.2f} >= 0.30 indica voz sintética. "
                                f"[Parecer do LLM Descartado: {final_result.get('razao', '')}]"
                            )
                            final_result["confianca"] = "MÁQUINA/FÍSICO"

                        elif f_score >= 0.05 and num_sp <= 1 and not has_strong_human_kw:
                            # ─────────────────────────────────────────────────────────────────────
                            # VETO COMBINADO: Score positivo fraco + monólogo + sem keywords humanas
                            # Lógica: URA/TTS fala de 1 lado (monólogo). Se a física já aponta
                            # levemente para sintético AND não há evidência clara de humano no texto,
                            # a combinação é assinatura de URA independente da duração.
                            #
                            # Adicionalmente: se os valores espectrais BRUTOS confirmam síntese
                            # (centroid_std < 700 OU rolloff < 2200), aumenta a certeza do veto.
                            # ─────────────────────────────────────────────────────────────────────
                            raw = result.get("spectral_raw", {})
                            centroid_std = raw.get("centroid_std", 9999)
                            rolloff_mean  = raw.get("rolloff_mean",  9999)
                            flatness_mean = raw.get("flatness_mean", 0.0)

                            # Confirmação espectral: pelo menos 1 indicador físico de síntese
                            spectral_confirms_synth = (
                                centroid_std < 700     # variância tonal baixa = sintético
                                or rolloff_mean < 2200  # corte de frequência = codec URA
                                or flatness_mean > 0.25 # espectro plano = TTS
                            )

                            if spectral_confirms_synth:
                                confirmacao = (
                                    f"centroid_std={centroid_std:.0f}<700" if centroid_std < 700
                                    else f"rolloff={rolloff_mean:.0f}Hz<2200" if rolloff_mean < 2200
                                    else f"flatness={flatness_mean:.3f}>0.25"
                                )
                                print(f"   🛑 VETO FÍSICO CONFIRMADO: Score {f_score:.2f} + {num_sp} falante(s) + espectro sintético ({confirmacao}). MÁQUINA.")
                                final_result["categoria"] = "ATENDIMENTO DE MÁQUINA"
                                final_result["razao"] = (
                                    f"VETO FÍSICO: Score forense ({f_score:.2f}) + monólogo ({num_sp} falante(s)) + "
                                    f"espectro confirma síntese ({confirmacao}). Padrão URA/TTS. "
                                    f"[Parecer do LLM Descartado: {final_result.get('razao', '')}]"
                                )
                                final_result["confianca"] = "MÁQUINA/FÍSICO"
                            else:
                                # Score positivo fraco + monólogo, mas física inconclusiva
                                # Ainda aplica veto combinado (comportamental + semântico)
                                print(f"   🛑 VETO COMBINADO: Score {f_score:.2f} + {num_sp} falante(s) + sem keywords humanas. Espectro inconclusivo mas padrão URA. MÁQUINA.")
                                final_result["categoria"] = "ATENDIMENTO DE MÁQUINA"
                                final_result["razao"] = (
                                    f"VETO COMBINADO: Score positivo ({f_score:.2f}) + "
                                    f"monólogo ({num_sp} falante(s)) + "
                                    f"texto genérico ({word_count} palavra(s)) — padrão comportamental de URA. "
                                    f"[Parecer do LLM Descartado: {final_result.get('razao', '')}]"
                                )
                                final_result["confianca"] = "MÁQUINA/FÍSICO"


                    # Se a IA disse "OUTRO" (ou seja, não entendeu nada), tentamos salvar com regras de sinal
                    if cat_ia == "OUTRO":
                        # Usa campo explícito (sem parsing)
                        dur_val = result.get("duracao", 0.0)

                        # PRIORIDADE: Verifica se há sinais de HUMANO (transcrição + diarização)
                        # Sem verificação por diarização, uma URA longa seria classificada como humano.
                        palavras_transcricao = len(result.get("transcricao", "").split())
                        trocas = result.get("trocas_turno", 0)
                        num_speakers = result.get("num_speakers", 0)
                        transcricao_lower = result.get("transcricao", "").lower()

                        # Palavras que URA raramente usa, mas humano usa em conversação real
                        keywords_humano = [
                            "pode falar", "quem fala", "com quem fala", "tô aqui", "to aqui",
                            "sim senhor", "sim senhora", "vou pagar", "já paguei", "não consigo",
                            "me chama", "qual é", "é o rafael", "tudo bem", "obrigado",
                            "pode sim", "tá bom", "ta bom", "tá certo", "ta certo"
                        ]
                        tem_conversa_humana = any(k in transcricao_lower for k in keywords_humano)

                        # Condição: transcrição longa E (diálogo real OU palavras humanas OU múltiplos falantes)
                        if palavras_transcricao > 8 and (trocas > 0 or num_speakers >= 2 or tem_conversa_humana):
                            final_result["categoria"] = "ATENDIMENTO HUMANO"
                            final_result["razao"] += f" [Auto-Correction: Transcrição ({palavras_transcricao}p) + sinais humanos (trocas:{trocas}, falantes:{num_speakers}) — LLM indisponível]"
                            print(f"   🛡️ CORREÇÃO: LLM retornou OUTRO mas sinais apontam HUMANO → ATENDIMENTO HUMANO")

                        # Regra 2: Silêncio Longo (>15s) e sem transcrição → LIGAÇÃO MUDA
                        elif dur_val > 15.0:
                            final_result["categoria"] = "LIGAÇÃO MUDA"
                            final_result["razao"] += " [Auto-Correction: Duração longa sem fala inteligível]"

                        
                        # Regra 2: Beep Fraco (se detectado no base, mas descartado antes) -> MÁQUINA
                        # Recupera se houve beep fraco nos detalhes originais
                        elif "Beep detectado" in result.get("detalhes", ""):
                            final_result["categoria"] = "ATENDIMENTO DE MÁQUINA"
                            final_result["razao"] += " [Auto-Correction: Beep detectado no sinal]"

                    # Atualiza o resultado final
                    result["classificacao"] = f"IA: {final_result.get('categoria', 'ERRO')}"
                    result["detalhes"] = final_result.get("razao", "Sem razão") + f" (Conf: {final_result.get('confianca', '?')})"
                    
                    # CORREÇÃO DA COLUNA METODO:
                    # Se usar Groq First, marca Groq. Se não, marca Gemini/IA Genérica.
                    provider_name = "Groq (Llama 3)" if (self.use_groq_first and self.groq_api_key) else "Gemini 2.5 Flash"
                    result["metodo"] = f"Inteligência Artificial ({provider_name})"
                    
                    # Normaliza para os 5 padrões canônicos
                    return self.normalize_result(result)
                except:
                    result["detalhes"] = f"IA Raw: {llm_analysis}"
                    return self.normalize_result(result)
        # ==========================================================
        # 5. AUTO-FALLBACK FINAL (VAD Limbo Bypass)
        # ==========================================================
        # Se o áudio passou por CLASSIFIER.PY como DESCONHECIDO e 
        # o LLM ignorou a chamada porque a transcrição estava vazia e 
        # a forense disse que não haviam falantes (score ruim).
        if result.get("classificacao") == "DESCONHECIDO" and not result.get("transcricao"):
            dur_val = result.get("duracao", 0.0)
            if dur_val <= 2.9:
                result["classificacao"] = "FALHA DE SINAL / REJEIÇÃO"
            elif 2.9 < dur_val < 9.0:
                result["classificacao"] = "CLIENTE MUDO"
            else:
                result["classificacao"] = "LIGAÇÃO MUDA"
            
            result["detalhes"] = f"[Auto-Fallback VAD: Ruído de Fundo sem fala útil detectada] - Dur: {dur_val:.1f}s"
            result["metodo"] = "Heurística (LLM Bypass)"
            print(f"   🛡️ FALLBACK FINAL: Classificador retificou DESCONHECIDO (sem fala) para {result['classificacao']}")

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
            # Adicionado campos extras para paridade com classifier.py e suporte ao relatório Excel completo
            fieldnames = [
                'arquivo', 'classificacao', 'subcategoria', 'detalhes', 
                'transcricao', 'transcricao_original', 'caminho_completo', 
                'duracao', 'rms', 'is_beep', 'padrao_rag', 'metodo',
                'num_speakers', 'trocas_turno', 'origem_conhecida',
                'candidato_rag', 'requer_auditoria', 'motivo_auditoria', 'force_llm'
            ]
            
            file_exists = os.path.exists(output_csv) and os.path.getsize(output_csv) > 0
            
            if not file_exists:
                with open(output_csv, 'w', newline='', encoding='utf-8') as csvfile:
                    writer = csv.DictWriter(csvfile, fieldnames=fieldnames, extrasaction='ignore', restval='')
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
        # 2. Gera Relatórios de IA (Automático)
        if ai_reviewer:
            try:
                print("\n🧠 Iniciando revisão automática via IA...")
                # O script ai_reviewer usa o path relativo da biblioteca google-genai
                ai_reviewer.run_audit(output_csv)
            except Exception as e:
                print(f"⚠️ Erro ao gerar AI Review: {e}")
        else:
            print("\n⚠️ Script ai_reviewer não encontrado. Pulando revisão de IA.")

        # Organização dos Arquivos
        if organize:
            # Cria pasta de arquivos organizados no mesmo nível do relatorio
            base_organized_dir = os.path.join(output_dir, "arquivos_organizados")
            self.organize_files(results, base_organized_dir)
            
            # Copia os relatórios para dentro da pasta organizada (Pedido do usuário)
            try:
                # Copia CSV e Excel
                shutil.copy2(output_csv, os.path.join(base_organized_dir, os.path.basename(output_csv)))
                if excel_path and os.path.exists(excel_path):
                    shutil.copy2(excel_path, os.path.join(base_organized_dir, os.path.basename(excel_path)))

                # Copia Relatórios de IA (Markdown)
                import glob
                base_name = os.path.basename(output_csv).replace(".csv", "")
                md_reports = glob.glob(os.path.join(output_dir, f"REVIEW_IA_*{base_name}*.md"))
                for md_path in md_reports:
                    shutil.copy2(md_path, os.path.join(base_organized_dir, os.path.basename(md_path)))
                    
                print(f"✅ Relatórios copiados para: {base_organized_dir}")
            except Exception as e:
                print(f"⚠️ Erro ao copiar relatórios para pasta organizada: {e}")

            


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
