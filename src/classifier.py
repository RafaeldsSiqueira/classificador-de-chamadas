import sys
import librosa
import numpy as np
from faster_whisper import WhisperModel
import argparse
import os
import csv
import shutil
import subprocess
from datetime import datetime
from rag_search import RagSearchEngine
from padroes_operadoras import detectar_padrao_operadora, PADROES_OPERADORAS, TRIGGERS_ANUNCIO_OPERADORA
from diarization import SpeakerDiarizer

class CallClassifier:
    def __init__(self, model_size="large-v3-turbo", device="cpu", compute_type="int8"):
        """
        Inicializa o classificador com Whisper para transcrição de áudio.
        
        ATUALIZADO v3.2: Default agora é large-v3-turbo
        
        Modelos disponíveis:
        - small: Rápido mas impreciso (não recomendado)
        - medium: Equilibrado (português OK)
        - large-v3: Mais preciso mas muito lento
        - distil-large-v3: 5.8x rápido mas falha em português ❌
        - large-v3-turbo: 3x rápido, qualidade excelente ✅ NOVO DEFAULT
        """
        print(f"Carregando modelo Whisper: {model_size}...")
        self.model = WhisperModel(model_size, device=device, compute_type=compute_type)

        # ── Silero VAD v4.0 — pré-filtro neural de voz (substitui webrtcvad) ────────────────
        # Modelo leve (2 MB), carregado 1 vez e reutilizado em cada transcribe().
        # Distingue voz real de chiado, ruído de linha e beep — webrtcvad não conseguia.
        self._silero_vad = None
        try:
            import torch
            _silero_model, _ = torch.hub.load(
                repo_or_dir="snakers4/silero-vad",
                model="silero_vad",
                trust_repo=True,
                force_reload=False,
            )
            _silero_model.eval()
            self._silero_vad = _silero_model
            print("✅ Silero VAD carregado (v4.0 — substituindo webrtcvad)")
        except Exception as e_silero_init:
            print(f"⚠️  Silero VAD não pôde ser carregado ({e_silero_init}). "
                  "Continuando com o VAD interno do faster-whisper.")

        # Inicializa RAG (Busca Semântica)
        self.rag = RagSearchEngine()
        
        # Inicializa Diarizador (v3.3)
        self.diarizer = SpeakerDiarizer()
        
        # Definição dos Gatilhos por Categoria
        self.triggers = {
            "ATENDIMENTO DE MÁQUINA": [
                "deixe seu recado", "após o sinal", "caixa postal", 
                "grave seu recado", "após o bip", "deixe o seu recado",
                "sua chamada está sendo encaminhada"
            ],
            "ANÚNCIO DE OPERADORA": TRIGGERS_ANUNCIO_OPERADORA
        }
        
        # Padrões Conhecidos
        self.known_patterns = {}
        
        # Lista de Alucinações Comuns do Whisper (Stopwords de erro)
        # ATUALIZADO v3.2: Adicionados padrões do large-v3-turbo detectados em validação
        self.hallucinations = [
            # Português (alucinações genéricas)
            "amara.org", "legendas pela comunidade", "legendas por", "legenda por", "legenda", 
            "dê um like", "inscreva-se", "copyright", "oscar gaming",
            # Inglês (distil-large-v3 às vezes alucina em inglês)
            "sous-titres", "subtitles", "mbc", "bip", "beep",
            "bees", "your", "viii", "bor", "endesa",
            "thank you", "bye", "hello", "thanks for watching",
            # NOVO v3.2: Alucinações do large-v3-turbo em áudios mudos/com ruído
            # Validação Rodada 1: 30 arquivos, 20 alucinações
            "se inscreva no canal",        # 39% dos erros
            "a cidade no brasil",          # 30% dos erros
            "transcrição e legendas",      # 17% dos erros
            "pedro negri",                 # 17% dos erros
            "obrigado por assistir",       # Comum em alucinações
            "se inscreva",                 # Variação
            "inscreva-se no canal",        # Variação
            # Validação Rodada 2: Confirmado por auditoria manual (12 arquivos)
            "tchau",                       # Sozinho ou combinado
            "obrigado",                    # Sozinho ou combinado
            "amém",                        # Aparece em combinações
            # Validação Rodada 3: Combinações exatas que passaram pelos filtros
            "se inscreva no canal.  tchau.",          # 4 ocorrências
            "se inscreva no canal. tchau.",           # Sem espaços duplos
            "transcrição e legendas pedro negri  tchau.",  # 1 ocorrência
            "transcrição e legendas pedro negri tchau.",   # Variação
            # Validação Rodada 4 (02/02/2026): Auditoria manual de cliente mudo
            "abertura",                        # Alucinação em ruído de conexão
            "boa noite",                       # Alucinação em ruído de conexão
            # Validação (05/02/2026): Pedido do usuário
            "tchau, tchau.  tchau...",
            "tchau, tchau.",
            # Validação (01/04/2026): Alucinação de loop em silêncio/ruído
            "e aí",                            # Repete 5-10x em áudios mudos (2 palavras = seguro)
            # NÃO adicionar "alô" aqui — é palavra real de atendimento humano!
        ]
        
        # Os 22 padrões legados foram migrados e incorporados aos 84 padrões do RAG.
        # Carregá-los separadamente é redundante e pode causar confusão.
        # Mantido comentado para referência:
        # default_patterns_file = "Audio de atendimento de padrão conhecido/resumo_padroes_identificados.csv"
        # if os.path.exists(default_patterns_file):
        #     self.load_patterns_from_csv(default_patterns_file)

    def is_hallucination(self, text):
        """
        Verifica se o texto é uma alucinação conhecida.
        """
        if not text:
            return False
            
        text_lower = text.lower().strip()
        
        # 1. Filtro por Substring (Para frases longas/específicas)
        # PRIORIDADE MÁXIMA: Se aparecer isso, é alucinação, independente do resto.
        substring_hallucinations = [
             "amara.org", "legendas pela comunidade", "legendas por", "legenda por", "legenda",
             "dê um like", "inscreva-se", "copyright", "oscar gaming",
             "sous-titres", "subtitles", "mbc", 
             "bees", "thanks for watching", "transcrição e legendas",
             "pedro negri", "se inscreva no canal", "a cidade no brasil",
             "obrigado por assistir", "sinscreva", "legendado por",
             "adriana zanotto", "sônia ruberti", "pedro ribeiro carvalho",
             "extensão 558", "grave-se o rick", "projeto caminhos"
        ]
        
        for h in substring_hallucinations:
            if h in text_lower:
                return True

        # SALVA-VIDAS DE VOICEMAIL (CRÍTICO):
        # Se contiver palavras-chave de caixa postal, e NÃO for uma alucinação forte acima,
        # então salvamos (NUNCA é alucinação).
        voicemail_whitelist = [
            "deixe", "recado", "mensagem", "caixa postal", 
            "sinal", "bip", "beep", "encaminhada", "gravada", 
            "atender", "ligação", "momento", "tente novamente",
            "voice", "mail", "mind", "mente",
            "deixe-se", "deixa-se", "deixa so", "deixa só", "deixa-so", "deixas"
        ]
        
        # Verifica palavras inteiras ou substrings relevantes
        for kw in voicemail_whitelist:
            if kw in text_lower:
                return False
                
        # 2. Filtro por Match Exato ou Quase Exato 
        # Combinamos a lista da classe + lista local
        exact_hallucinations = set([
            "obrigado", "tchau", "amém", "hello", "bye", "vii", "viii", "bor", "endesa", "abertura", "boa noite"
        ])
        # Adiciona os da classe também
        for h in self.hallucinations:
            exact_hallucinations.add(h.lower().strip())
        
        # Normaliza pontuação básica e ELLIPSIS
        import re
        text_clean = re.sub(r'[.,!?…]', '', text_lower).strip()
        text_normalized_spaces = re.sub(r'\s+', ' ', text_clean)
        words = text_normalized_spaces.split()
        
        # Check direto
        if text_clean in exact_hallucinations:
            return True
            
        # Verifica combinações curtas (ex: "Obrigado. Tchau.")
        if len(words) <= 4:
             for h in exact_hallucinations:
                 if h == text_clean: # Match exato da frase limpa
                     return True
                 if len(h.split()) == 1 and h in words: # Palavra isolada na frase curta
                      return True
                      
        # FILTRO DE REPETIÇÃO: Alucinações que se repetem ("e aí e aí e aí")
        if len(words) >= 3:
            for h in exact_hallucinations:
                if 1 <= len(h.split()) <= 3:
                    # Verifica se a string limpa é APENAS composta pela repetição sequencial de 'h'
                    parts = text_normalized_spaces.split(h)
                    is_pure_repetition = all(p.strip() == '' for p in parts)
                    if is_pure_repetition and text_normalized_spaces != "":
                        return True
        
        # Verifica se o texto original (lower) é exatamente igual a algum padrão complexo
        for h in self.hallucinations:
             if h.lower().strip() == text_lower:
                 return True

        return False



    def extract_classification_from_rag_match(self, rag_match, transcription=""):
        """
        Extrai classificação específica de um match RAG.
        Analisa o texto do padrão para determinar o tipo específico.
        
        Returns:
            tuple: (classificacao_especifica, confianca_tipo)
        """
        if not rag_match:
            return None, 0.0
        
        texto_padrao = rag_match.get('texto', '').lower()
        
        # Palavras-chave por categoria (prioridade decrescente)
        keywords = {
            "caixa postal": [
                "caixa postal", "voicemail", "voice mail", "correio de voz",
                "deixe seu recado", "deixe o seu recado", "grave seu recado",
                "após o sinal", "após o bip", "after the beep"
            ],
            "atendimento eletrônico": [
                "pressione", "digite", "para falar com", "menu", "opções",
                "aguarde", "transferindo", "ura", "atendimento eletrônico",
                "departamento", "setor"
            ],
            "atendimento humano": [
                "alô", "oi", "bom dia", "boa tarde", "boa noite",
                "quem fala", "quem gostaria", "pois não", "sim",
                "posso ajudar", "em que posso"
            ],
            "anúncio de operadora": [
                "não existe", "inexistente", "fora de área", 
                "não foi possível", "temporariamente", "operadora",
                "número", "desligado", "bloqueado"
            ]
        }
        
        # Conta matches para cada categoria
        scores = {}
        for categoria, palavras in keywords.items():
            score = sum(1 for palavra in palavras if palavra in texto_padrao)
            if score > 0:
                scores[categoria] = score
        
        # Retorna a categoria com mais matches
        if scores:
            melhor_categoria = max(scores, key=scores.get)
            confianca = min(scores[melhor_categoria] / 3.0, 1.0)  # Normaliza para 0-1
            return melhor_categoria, confianca
        
        # Se não encontrou nenhuma palavra-chave, tenta inferir pela transcrição
        if transcription:
            for categoria, palavras in keywords.items():
                if any(palavra in transcription.lower() for palavra in palavras):
                    return categoria, 0.6  # Confiança média
        
        # Fallback: classifica como atendimento eletrônico (mais comum em padrões)
        return "atendimento eletrônico", 0.4


    def normalize_text_for_rag(self, text):
        """
        Normaliza texto antes da busca no RAG para melhorar matches.
        Corrige erros comuns de transcrição automaticamente.
        """
        if not text:
            return text
        
        normalized = text.lower().strip()
        
        # Correções de erros comuns de transcrição
        # Ordem importa: correções mais específicas primeiro
        corrections = [
            # Voicemail/Voice Mail (correções específicas primeiro)
            ('vocemail', 'voicemail'),
            ('voizmel', 'voicemail'),
            ('voiz meio', 'voicemail'),
            ('voce meio', 'voicemail'),
            ('voiz mail', 'voicemail'),
            ('voce mail', 'voicemail'),
            ('vois mail', 'voicemail'),
            ('voice meio', 'voicemail'),
            ('voise mail', 'voicemail'),
            
            # Correio de voz
            ('correio devoz', 'correio de voz'),
            ('correio de vos', 'correio de voz'),
            # Substitui "correio de vo" apenas quando não é seguido de "z" (para não alterar "voz" correto)
            # Usa regex-like com verificação manual
            ('correio de vo', 'correio de voz'),
            
            # Ligação
            ('ligastrão', 'ligação'),
            ('ligastrao', 'ligação'),
            ('ligacão', 'ligação'),
            ('ligacao', 'ligação'),
            
            # Encaminhada/Encaminhado
            ('encaminhadao', 'encaminhada'),
            ('encaminhado', 'encaminhada'),
            
            # Caixa postal
            ('caixa posta l', 'caixa postal'),
            ('caixa posta', 'caixa postal'),
            
            # Recado (plural)
            ('recados', 'recado'),
            
            # Não foi possível
            ('nao foi possivel', 'não foi possível'),
            ('não foi possivel', 'não foi possível'),
            ('nao foi possível', 'não foi possível'),
        ]
        
        # Aplica correções na ordem especificada
        # Evita substituições que corrompem texto já correto
        for error, correction in corrections:
            # Verifica se o erro existe antes de substituir
            if error in normalized:
                # Caso especial: não substituir "correio de voz" se já estiver correto
                if error == 'correio de vo' and 'correio de voz' in normalized:
                    continue
                normalized = normalized.replace(error, correction)
        
        # Remove espaços múltiplos
        import re
        normalized = re.sub(r'\s+', ' ', normalized)
        
        return normalized.strip()

    def load_patterns_from_csv(self, csv_path):
        if not os.path.exists(csv_path):
            return
        
        print(f"Carregando padrões de: {csv_path}")
        try:
            with open(csv_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                loaded = 0
                for row in reader:
                    # Espera colunas: padrao, texto_mais_comum
                    if 'texto_mais_comum' in row and 'padrao' in row:
                        text = row['texto_mais_comum'].strip().lower()
                        name = row['padrao']
                        if text and len(text) > 5 and "sem transcricao" not in text:
                            self.known_patterns[text] = name
                            loaded += 1
            print(f"✅ {loaded} padrões de áudio carregados.")
        except Exception as e:
            print(f"Erro ao carregar padrões: {e}")

    def load_audio(self, file_path):
        try:
            # Uso FFmpeg via subprocess para robustez (suporta GSM WAV, etc.)
            cmd = [
                "ffmpeg",
                "-nostdin",
                "-threads", "0",
                "-i", file_path,
                "-f", "s16le",
                "-ac", "1",
                "-acodec", "pcm_s16le",
                "-ar", "16000",
                "-"
            ]
            out = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
            # Converte bytes para float32 normalizado (-1.0 a 1.0)
            return np.frombuffer(out, np.int16).flatten().astype(np.float32) / 32768.0, 16000
        except Exception as e:
            print(f"Erro ao carregar áudio {file_path} via FFmpeg: {e}")
            try:
                # Fallback para librosa
                y, sr = librosa.load(file_path, sr=16000)
                return y, sr
            except Exception as e2:
                print(f"Erro fallback librosa: {e2}")
                return None, None

    def detect_silence(self, y, threshold=0.005):
        if len(y) == 0:
            return True, 0.0
        rms = librosa.feature.rms(y=y)[0]
        media_rms = np.mean(rms)
        return media_rms < threshold, media_rms

    def detect_beep(self, y, sr, duration_total=0.0):
        """
        Detecta beep inicial e CLASSIFICA o tipo para evitar falsos positivos.

        Distingue:
        - VOICEMAIL/URA: tom puro (>= 480 Hz) longo (>= 0.28s) ou seguido de silêncio → retorna True
        - PABX_RECORDER: tom curto (< 0.18s) seguido de fala imediata → retorna False
        - PABX_RECORDER: tom na faixa 380–470 Hz (toque de discagem / Lá musical 440 Hz) → retorna False

        CORREÇÃO v4.5 (2026-04-29): Frequências 380–470 Hz são típicas de beep de início
        de gravação PABX (425 Hz Brasil, 440 Hz Lá musical). Não são caixa postal.

        Mantém assinatura original (bool, float) para compatibilidade com chamadores.
        """
        if len(y) == 0:
            return False, 0.0

        # ─── 1. Volume mínimo ─────────────────────────────────────────────────
        rms = librosa.feature.rms(y=y)[0]
        max_rms = np.max(rms) if len(rms) > 0 else 0.0
        if max_rms < 0.05:
            print(f"DEBUG: RMS muito baixo ({max_rms:.4f}), ignorando possível beep.")
            return False, 0.0

        # ─── 2. FFT: detecta tom puro dominante ──────────────────────────────
        fourier   = np.abs(np.fft.rfft(y))
        freqs     = np.fft.rfftfreq(len(y), d=1.0/sr)

        # Banda PSTN: 300-3400 Hz
        band_mask = (freqs >= 300) & (freqs <= 3400)
        if not np.any(band_mask):
            return False, 0.0

        band_mag   = fourier[band_mask]
        band_freqs = freqs[band_mask]
        peak_idx   = np.argmax(band_mag)
        peak_freq  = float(band_freqs[peak_idx])
        peak_val   = band_mag[peak_idx]
        mean_val   = np.mean(band_mag)

        # ─── 2.5 Filtro de Frequência: Rejeita faixa de toque/discagem PABX ────
        # CORREÇÃO v4.5 (2026-04-29): Frequências 380–470 Hz são típicas de:
        #   - Toque de discagem PSTN (425 Hz — padrão BR/Europa)
        #   - Beep de início de gravação PABX (440 Hz = Lá musical)
        # Caixas postais reais operam acima de 480 Hz.
        # Esses tons causavam falso positivo de "Atendimento de Máquina" em
        # ligações com beep de gravação do próprio discador da empresa.
        if 380 <= peak_freq <= 470:
            print(f"   ℹ️  Beep PABX GRAVADOR ignorado: {peak_freq:.0f}Hz está na faixa de toque/discagem (380–470Hz) — não é caixa postal")
            return False, 0.0

        # Tom puro: pico >= 60x a média da banda E magnitude suficiente
        # (60x é o limiar correto para rfft com band-mask 300-3400Hz,
        #  equivalente fisicamente ao 600x do código antigo que usava FFT full-spectrum)
        is_pure_tone = (peak_val > mean_val * 60) and (peak_val > 15.0)
        if not is_pure_tone:
            return False, 0.0

        # ─── 3. Duração do tom puro (janelas de 10ms) ─────────────────────────
        try:
            from scipy.signal import butter, sosfilt
            low  = max(100, peak_freq - 80)
            high = min(sr / 2 - 1, peak_freq + 80)
            sos  = butter(4, [low, high], btype='band', fs=sr, output='sos')
            y_filtered = sosfilt(sos, y)
        except Exception:
            y_filtered = y  # fallback sem filtro

        hop      = int(0.01 * sr)   # 10ms
        win_size = int(0.02 * sr)   # 20ms
        rms_global = np.sqrt(np.mean(y**2))

        tone_frames = []
        for i in range(0, len(y_filtered) - win_size, hop):
            frame   = y_filtered[i: i + win_size]
            frame_e = np.sqrt(np.mean(frame**2))
            tone_frames.append(frame_e > rms_global * 0.3)

        # Maior sequência contínua de frames ativos
        max_run = current_run = 0
        for active in tone_frames:
            current_run = (current_run + 1) if active else 0
            max_run = max(max_run, current_run)
        tone_duration_s = max_run * 0.01

        # ─── 4. Silêncio após o beep ──────────────────────────────────────────
        tone_end_frame = None
        in_tone = False
        for i, active in enumerate(tone_frames):
            if active and not in_tone:
                in_tone = True
            elif not active and in_tone:
                tone_end_frame = i
                break

        silence_after = False
        if tone_end_frame is not None:
            s_start = tone_end_frame * hop + win_size
            s_end   = s_start + int(0.35 * sr)
            if s_start < len(y):
                s_end_actual = min(s_end, len(y))
                post_rms = np.sqrt(np.mean(y[s_start:s_end_actual]**2))
                silence_after = post_rms < (rms_global * 0.15)
            else:
                silence_after = True

        # ─── 5. Decisão ───────────────────────────────────────────────────────
        # VOICEMAIL/URA: tom longo OU tom curto seguido de silêncio
        if tone_duration_s >= 0.28:
            print(f"   🚨 Beep VOICEMAIL detectado: {peak_freq:.0f}Hz, duração={tone_duration_s:.3f}s")
            return True, peak_freq

        if tone_duration_s >= 0.08 and silence_after:
            print(f"   🚨 Beep URA detectado: {peak_freq:.0f}Hz, curto+silêncio pós")
            return True, peak_freq

        if tone_duration_s > 0.0:
            if silence_after:
                print(f"   🚨 Beep URA (muito curto) detectado: {peak_freq:.0f}Hz, {tone_duration_s:.3f}s+silêncio pós")
                return True, peak_freq
            else:
                # Beep curto seguido de fala → beep de gravação PABX → ignorar
                print(f"   ℹ️  Beep PABX GRAVADOR ignorado: {peak_freq:.0f}Hz, {tone_duration_s:.3f}s (seguido de fala)")
                return False, 0.0

        return False, 0.0



    def transcribe(self, file_path, use_vad=True, is_rescue=False):
        """
        Transcreve o áudio usando faster-whisper com Silero VAD como pré-filtro neural.

        MELHORIA v4.0 — Silero VAD (substitui webrtcvad):
        - O webrtcvad era baseado em energia (volume), confundindo chiado/ruído/beep com voz.
        - O Silero é uma rede neural leve (2 MB) que entende o que é voz de verdade.
        - Efeito prático: elimina alucinações do Whisper em áudios sem fala e acelera
          a transcrição ao descartar frames mudos antes de chegarem ao modelo pesado.
        """

        # ── Silero VAD: pré-triagem neural (só executa se use_vad=True e modelo carregado) ─────
        if use_vad and hasattr(self, '_silero_vad') and self._silero_vad is not None:
            try:
                import torch
                import torchaudio

                # Carrega o áudio como tensor float32 mono 16 kHz
                waveform, sr_orig = torchaudio.load(file_path)
                if waveform.shape[0] > 1:
                    waveform = waveform.mean(dim=0, keepdim=True)  # Mono
                if sr_orig != 16000:
                    resampler = torchaudio.transforms.Resample(sr_orig, 16000)
                    waveform = resampler(waveform)

                audio_1d = waveform.squeeze(0)  # shape: [N]

                # Silero requer chunks exatos de 512 amostras @ 16kHz
                CHUNK_SIZE = 512
                speech_probs = []
                self._silero_vad.reset_states()
                with torch.no_grad():
                    for i in range(0, len(audio_1d) - CHUNK_SIZE + 1, CHUNK_SIZE):
                        chunk = audio_1d[i:i + CHUNK_SIZE].unsqueeze(0)
                        p = self._silero_vad(chunk, 16000).item()
                        speech_probs.append(p)

                # Se nenhum frame ultrapassar o limiar de 0.45, não há voz real
                has_voice = any(p > 0.45 for p in speech_probs) if speech_probs else True

                if not has_voice:
                    if not is_rescue:
                        print("   🔇 Silero VAD: nenhuma voz detectada — acionando modo resgate sem VAD.")
                        return self.transcribe(file_path, use_vad=False, is_rescue=True)
                    else:
                        print("   🔇 Silero VAD (resgate): áudio realmente sem fala. Retornando vazio.")
                        return ""
                else:
                    voiced_ratio = sum(1 for p in speech_probs if p > 0.45) / max(len(speech_probs), 1)
                    print(f"   🗣️  Silero VAD: voz confirmada em {voiced_ratio:.0%} dos frames.")

            except Exception as e_silero:
                # Falha silenciosa: o Whisper decide sozinho se não houver voz
                print(f"   ⚠️  Silero VAD falhou ({e_silero}), prosseguindo com Whisper direto.")

        # ── Whisper (faster-whisper) ─────────────────────────────────────────────────────────
        # MELHORIA v3.2: Parâmetros otimizados para large-v3-turbo
        # - Removido initial_prompt (estava sendo transcrito literalmente!)
        # - language="pt" + task="transcribe" força português
        # - temperature=0 para determinismo
        # - beam_size=10 para melhor qualidade
        # - vad_filter do faster-whisper permanece ATIVO como segunda camada de proteção
        segments, _ = self.model.transcribe(
            file_path,
            language="pt",
            task="transcribe",
            beam_size=10,
            temperature=0.0,
            condition_on_previous_text=False,
            no_speech_threshold=0.95,
            compression_ratio_threshold=2.4,
            log_prob_threshold=-1.0,
            vad_filter=use_vad,
            vad_parameters=dict(min_silence_duration_ms=3000, speech_pad_ms=400) if use_vad else None
        )
        text = " ".join([s.text for s in segments]).strip().lower()

        # ── Filtro de Alucinação (v3.5) ─────────────────────────────────────────────────────
        if self.is_hallucination(text):
            print(f"   ⚠️  Alucinação detectada e filtrada: '{text}'")
            text = ""

        # ── Resgate final (áudio longo que o VAD cortou todo) ────────────────────────────────
        if use_vad and not text and not is_rescue:
            try:
                import librosa
                dur = librosa.get_duration(path=file_path)
                if dur >= 5.0:
                    print("   ⚠️  Whisper+VAD retornou vazio. Tentando resgate sem VAD...")
                    return self.transcribe(file_path, use_vad=False, is_rescue=True)
            except Exception as e:
                print(f"   ⚠️  Erro ao ler duração para resgate VAD: {e}")

        return text

    def classify(self, file_path):
        print(f"Analisando: {os.path.basename(file_path)}")
        y, sr = self.load_audio(file_path)
        
        result = {
            "arquivo": os.path.basename(file_path),
            "caminho_completo": os.path.abspath(file_path),
            "classificacao": "ERRO",
            "detalhes": "",
            "transcricao": "",
            "duracao": 0.0,  # Campo explícito para duração
            "rms": 0.0,      # Campo explícito para RMS
            "is_beep": False # Campo explícito para beep
        }

        if y is None or len(y) == 0:
            result["detalhes"] = "Falha ao carregar arquivo ou áudio vazio"
            return result

        # 1. Detectar Ligação Muda (Silêncio Absoluto/Baixo RMS)
        is_silence, rms_val = self.detect_silence(y)
        duration = len(y) / sr
        result["duracao"] = duration
        result["rms"] = rms_val
        
        force_human_pipeline = False
        text_resgatado = ""
        
        # Verifica se realmente não tem áudio (RMS muito baixo)
        # Threshold ajustado: RMS < 0.005 para considerar sem áudio útil
        if rms_val < 0.005:
            # Silêncio absoluto ou ruído mínimo
            # Mas antes de marcar como LIGAÇÃO MUDA, vamos tentar transcrever se houver o mínimo de sinal
            # Voicemail muitas vezes tem volume baixo
            classification = "LIGAÇÃO MUDA"
            detalhes = f"Silêncio Técnico (Sem áudio) - RMS: {rms_val:.5f}"
            force_machine = False
            
            if rms_val > 0.001: # Reduzi threshold para tentar pegar sussurros de linha
                # Tenta transcrever para salvar Voicemail Baixo
                try:
                    # 1. Tentativa Padrão (VAD Ativado) - Evita alucinações e ruído
                    text_low = self.transcribe(file_path, use_vad=True)
                    
                    # 2. Tentativa de Resgate (Mode Rescue) - Se VAD filtrou tudo
                    if not text_low:
                         # print("   ⚠️  VAD filtrou tudo. Tentando resgate sem VAD...")
                         text_low = self.transcribe(file_path, use_vad=False)

                    if text_low:
                        # Verifica keywords de resgate
                        voicemail_keywords = [
                            "deixe", "recado", "mensagem", "caixa postal", 
                            "sinal", "bip", "beep", "encaminhada", "gravada", 
                            "atender", "ligação", "momento", "tente novamente",
                            "voice", "mail", "deixe-se", "deixa-se", 
                            "deixa so", "deixa só", "deixas"
                        ]
                        is_voicemail = any(kw in text_low.lower() for kw in voicemail_keywords)
                        
                        human_keywords = [
                            "alô", "alo", "oi", "pronto", "quem", "bom dia", "boa tarde", "boa noite",
                            "tá bom", "sim", "não", "próximo", "fala", "diga"
                        ]
                        is_human = any(kw in text_low.lower() for kw in human_keywords)
                        
                        if is_voicemail:
                            print(f"   🎙️  Voicemail RESGATADO em baixo volume (RMS: {rms_val:.5f}): '{text_low}'")
                            classification = "ATENDIMENTO DE MÁQUINA"
                            detalhes = f"Voicemail de baixo volume detectado - RMS: {rms_val:.5f}"
                            force_machine = True
                            result["transcricao"] = text_low
                        elif is_human:
                            print(f"   🗣️  Fala HUMANA RESGATADA em baixo volume (RMS: {rms_val:.5f}): '{text_low}'")
                            force_human_pipeline = True
                            text_resgatado = text_low
                except Exception as e:
                    print(f"Erro ao transcrever baixo volume: {e}")

            if force_human_pipeline:
                 text = text_resgatado
                 is_silence = False
            elif not force_machine:
                if rms_val < 0.002:
                    result["classificacao"] = "LIGAÇÃO MUDA"
                    result["metodo"] = "Regra"
                    result["origem_conhecida"] = False
                    result["candidato_rag"] = True
                    result["detalhes"] = f"Silêncio Técnico (Sem áudio) - RMS: {rms_val:.5f}"
                else:
                    # RMS muito baixo (0.002-0.005) - também é ligação muda se não salvou acima
                    result["classificacao"] = "LIGAÇÃO MUDA"
                    result["metodo"] = "Regra"
                    result["origem_conhecida"] = False
                    result["candidato_rag"] = True
                    result["detalhes"] = f"Áudio mínimo/ruído (Sem fala inteligível) - RMS: {rms_val:.5f} - Dur: {duration:.1f}s"
                return self.normalize_result(result)
            else:
                 # Se foi resgatado como máquina, deixa seguir o fluxo ou retorna direto
                 result["classificacao"] = classification
                 result["detalhes"] = detalhes
                 result["metodo"] = "Heurística (Resgate Low RMS)"
                 return self.normalize_result(result)
        
        if is_silence:
            # NOVA LÓGICA DE DURAÇÃO E RMS (Refinada v3.0)
            # Lógica Temporal para Silêncio Ativo (RMS entre 0.01 e 0.05)
            # Existe "ar" na linha, mas ninguém fala.
            if duration <= 2.5:
                result["classificacao"] = "FALHA DE SINAL / REJEIÇÃO"
                result["metodo"] = "Heurística"
                result["origem_conhecida"] = False
                result["candidato_rag"] = True
            elif 2.5 < duration < 8.0:
                 result["classificacao"] = "CLIENTE MUDO / DELAY"
                 result["metodo"] = "Heurística"
                 result["origem_conhecida"] = False
                 result["candidato_rag"] = True
            elif duration >= 9.5:
                 # Antes: "LINHA PRESA / PROBLEMA TÉCNICO"
                 # Agora: "LIGAÇÃO MUDA" (Solicitado pelo usuário)
                 result["classificacao"] = "LIGAÇÃO MUDA"
                 result["metodo"] = "Heurística"
                 result["origem_conhecida"] = False
                 result["candidato_rag"] = True
            else:
                 result["classificacao"] = "CLIENTE MUDO" # Fallback (ex: 8.5s)
                 result["metodo"] = "Regra"
                 result["origem_conhecida"] = False
                 result["candidato_rag"] = True
                 
            result["detalhes"] = f"RMS: {rms_val:.4f} - Dur: {duration:.1f}s"
            return self.normalize_result(result)

        # 2. Detectar Atendimento de Máquina via Beep (Mas não retorna ainda!)
        # IMPORTANTE: Se RMS muito baixo, não é beep real de atendimento
        is_beep, freq = self.detect_beep(y, sr)
        # Se RMS muito baixo (< 0.02), mesmo que detecte beep, não confia
        # Pode ser apenas ruído de linha, não beep de atendimento
        # MELHORIA v3.1: Threshold aumentado de 0.01 para 0.02 para reduzir alucinações
        if is_beep and rms_val < 0.02:
            is_beep = False  # Ignora beep fraco quando RMS muito baixo
            print(f"   ⚠️  Beep descartado (RMS: {rms_val:.5f} < 0.02)")
        
        result["is_beep"] = is_beep
        beep_details = ""
        if is_beep:
            beep_details = f"Beep detectado: {freq:.1f}Hz"

        # 3. Transcrever - SEMPRE transcreve, independente do RMS
        text = self.transcribe(file_path, use_vad=True)
        result["transcricao"] = text
        result["transcricao_original"] = text # Mantém original para auditoria mesmo se filtrado
        
        # MELHORIA: Normaliza variações ortográficas ANTES de qualquer análise
        text_normalized = text.lower().strip()

        # OTIMIZAÇÃO (v3.4 / fix v3.5): Verifica RAG antes para pular Diarização se for máquina óbvia
        # v3.5 FIX: rag_skip_diarization agora só é True quando rag_final_verdict é confirmado.
        # Antes era ativado com qualquer match ≥ 0.60, fazendo o LLM trabalhar sem dados de diarização
        # em casos ambíguos (score 0.60-0.81). Com a correção, casos ambíguos rodam diarização completa.
        rag_skip_diarization = False
        rag_final_verdict = None   # Sinal para encerrar pipeline inteiro
        if len(text) > 10:
            try:
                norm_rag = self.normalize_text_for_rag(text_normalized)
                match_early, score_early = None, 0.0
                try:
                    match_early, score_early = self.rag.search(norm_rag, threshold=0.60)
                except Exception as e:
                    import logging
                    logging.error(f"Erro na busca RAG (Early Check): {e}")
                
                if match_early:
                    padrao_nome = match_early.get('padrao', '')
                    cat_rag = match_early.get('classificacao', '').upper()
                    print(f"   ⚡ RAG Confiança Turbo ({score_early:.2f} - {padrao_nome}) - Pulando Diarização")
                    print(f"   🎯 RAG HIT: {padrao_nome} (Score: {score_early:.3f})")
                    
                    # ─── VEREDITO FINAL RAG (v3.5) ────────────────────────────────────────
                    # Score alto (≥0.82) + categoria de máquina + validação de contexto.
                    # Threshold elevado de 0.72→0.82 para reduzir falsos positivos:
                    # ligações humanas têm vocabulário similar a voicemail (alô, recado, etc).
                    CATEGORIAS_MAQUINA = {"ATENDIMENTO DE MÁQUINA", "CAIXA POSTAL", "VOICEMAIL",
                                          "ANÚNCIO DE OPERADORA", "ATENDIMENTO ELETRONICO",
                                          "ATENDIMENTO ELETRÔNICO"}

                    # ── GUARDA 1: Indicadores de diálogo humano real ──────────────────────
                    # Se a transcrição contém sinais claros de conversa humana,
                    # bloqueia o early exit (mesmo com score alto) e envia para LLM.
                    HUMAN_DIALOG_INDICATORS = [
                        'se encontra', 'você pode', 'pode passar', 'pode chamar',
                        'não é não', 'não vou', 'não moro', 'não sou', 'não está',
                        'posso falar', 'quem fala', 'da parte de', 'ele está',
                        'ela está', 'tá ocupado', 'tá em reunião', 'não sou eu',
                        'eu não moro', 'não é aqui', 'número errado', 'engano',
                        'vou tentar', 'vou passar', 'pode deixar recado',
                    ]
                    has_human_dialog = any(ind in text_normalized for ind in HUMAN_DIALOG_INDICATORS)
                    if has_human_dialog and score_early < 0.92:
                        print(f"   🚫 EARLY EXIT BLOQUEADO (v3.5): diálogo humano detectado → encaminhando para LLM")
                    else:
                        # ── GUARDA 2: Threshold ≥ 0.82 + categoria de máquina ─────────────
                        if score_early >= 0.82 and cat_rag in CATEGORIAS_MAQUINA:
                            pattern_text_lower = match_early.get('texto', '').lower()

                            # ── GUARDA 3: Validação de keywords para padrão VoiceEmail ────
                            # Se o padrão é voicemail, exige keywords na transcrição atual.
                            # Evita que ligações humanas (com "alô, recado, mensagem")
                            # sejam capturadas pelo embedding de voicemail.
                            is_voicemail_pattern = any(kw in padrao_nome.lower() for kw in
                                ['voicemail', 'voice', 'email', 'caixa', 'postal', 'recado']) \
                                or any(kw in pattern_text_lower for kw in [
                                    'encaminhada', 'caixa postal', 'correio de voz',
                                    'após o sinal', 'após o bip', 'grave seu',
                                    'deixe seu recado', 'deixe sua mensagem',
                                ])

                            if is_voicemail_pattern:
                                # Exige que a transcrição atual tenha keywords de voicemail
                                VOICEMAIL_KW = [
                                    'encaminhada', 'caixa postal', 'correio de voz',
                                    'após o sinal', 'após o bip', 'grave seu',
                                    'deixe seu recado', 'deixe sua mensagem',
                                    'voicemail', 'voice mail', 'não está disponível',
                                ]
                                has_voicemail_kw = any(kw in text_normalized for kw in VOICEMAIL_KW)
                                if has_voicemail_kw:
                                    print(f"   🏆 VEREDITO FINAL RAG: {cat_rag} (Score: {score_early:.3f} ≥ 0.82 + keywords confirmadas) → Encerrando pipeline!")
                                    rag_final_verdict = cat_rag
                                    rag_skip_diarization = True
                                else:
                                    print(f"   🚫 EARLY EXIT BLOQUEADO (v3.5): {padrao_nome} ({score_early:.3f}) — sem keywords de voicemail na transcrição → LLM")
                            else:
                                # Outros padrões de máquina (URA, operadora) — confiar no score
                                print(f"   🏆 VEREDITO FINAL RAG: {cat_rag} (Score: {score_early:.3f} ≥ 0.82) → Encerrando pipeline!")
                                rag_final_verdict = cat_rag
                                rag_skip_diarization = True  # ← diarização pulada: máquina confirmada

                        elif score_early >= 0.82 and not cat_rag:
                            # Padrão sem categoria mas com score muito alto → assume máquina
                            print(f"   🏆 VEREDITO FINAL RAG: ATENDIMENTO DE MÁQUINA (sem categoria, Score: {score_early:.3f})")
                            rag_final_verdict = "ATENDIMENTO DE MÁQUINA"
                            rag_skip_diarization = True  # ← diarização pulada: máquina confirmada
                        else:
                            # Score 0.60-0.81: match existe mas insuficiente para early exit
                            # → diarização roda para dar contexto ao secondary RAG + LLM
                            print(f"   ⚡ RAG Near-Hit: {padrao_nome} ({score_early:.3f}) — score insuficiente para early exit → diarização + LLM")
                    # ──────────────────────────────────────────────────────────────────────
            except Exception as e:
                print(f"Erro no RAG early check: {e}")
                pass

        # ─── RETORNO ANTECIPADO: RAG com veredito definitivo ──────────────────────
        if rag_final_verdict:
            result["categoria"] = rag_final_verdict
            result["classificacao"] = rag_final_verdict
            result["rag_final_verdict"] = rag_final_verdict  # Flag lido pelo classifier_llm.py
            result["confianca"] = "ALTA"
            result["metodo"] = f"RAG Acústico ({match_early.get('padrao', '')}: {score_early:.2f})"
            result["padrao_rag"] = match_early.get('padrao', '')
            result["num_speakers"] = 0
            result["trocas_turno"] = 0
            result["score_sintetico"] = score_early
            result["detalhes"] = f"Padrão acústico '{match_early.get('padrao', '')}' reconhecido com similaridade {score_early:.1%}. Classificação direta por RAG sem necessidade de análise adicional."
            return result
        # ──────────────────────────────────────────────────────────────────────────

        # 4. Diarização (Identificação de Falantes) - v3.3
        # Executa se tiver transcrição original (áudio audível) e duração > 3s
        # Objetivo: Diferenciar Agente vs Operador
        # OTIMIZAÇÃO: Não roda se já confirmamos ser máquina pelo RAG (rag_skip_diarization)
        if text and duration >= 3.0 and not rag_skip_diarization:
            print(f"   🗣️  Executando Diarização...")
            diar_res = self.diarizer.process_file(file_path)
            result["num_speakers"] = diar_res.get("num_speakers", 0)
            result["trocas_turno"] = diar_res.get("turns", 0)
            
            # Se detectar diálogo real (2+ falantes, 2+ turnos), marca como potencial Humano
            if result["num_speakers"] >= 2 and result["trocas_turno"] >= 2:
                result["detalhes"] += f" [Diálogo: {result['num_speakers']} falantes]"
        else:
            result["num_speakers"] = 0
            result["trocas_turno"] = 0
        
        # MELHORIA: Normaliza variações ortográficas ANTES de qualquer análise
        # text_normalized já foi definido acima para o RAG Turbo check

        # Correções ortográficas comuns do Whisper para voicemail
        text_normalized = text_normalized.replace("voiz meio", "voicemail")
        text_normalized = text_normalized.replace("voiz-meio", "voicemail")
        text_normalized = text_normalized.replace("voiz", "voicemail")
        text_normalized = text_normalized.replace("voar sinistro", "voicemail")
        text_normalized = text_normalized.replace("voce meio", "voicemail")
        text_normalized = text_normalized.replace("voice meio", "voicemail")
        text_normalized = text_normalized.replace("correio voz", "correio de voz")
        
        # FILTRO ANTI-ALUCINAÇÃO MELHORADO:
        # Verifica palavras-chave importantes ANTES de ignorar
        important_keywords = ['encaminhada', 'voicemail', 'voice mail', 'correio', 'recado', 'mensagem']
        has_important_content = any(keyword in text_normalized for keyword in important_keywords)
        
        # Se RMS muito baixo mas tem conteúdo importante, MANTÉM a transcrição
        if rms_val < 0.05 and text and not has_important_content:
            text_lower = text.lower().strip()
            # Palavras comuns em alucinações quando não há áudio real
            alucinacao_keywords = ['o que', 'isso', 'bim', 'bip', 'beep', 'ah', 'eh']
            # Textos muito curtos (< 10 chars) ou com palavras suspeitas são alucinações
            is_short = len(text_lower) < 10
            has_suspicious_words = any(word in text_lower for word in alucinacao_keywords)
            
            if is_short or has_suspicious_words:
                print(f"   ⚠️  Transcrição de baixa confiança (RMS: {rms_val:.5f}) - mas mantida para análise")
                # NÃO limpa mais o texto - mantém para análise
                clean_text = text_normalized.replace(".", "").replace(" ", "").strip()
            else:
                clean_text = text_normalized.replace(".", "").replace(" ", "").strip()
        else:
            clean_text = text_normalized.replace(".", "").replace(" ", "").strip()
        
        # Limpeza básica para ignorar alucinações de silêncio do Whisper (ex: "..." ou ". .")
        clean_text = text.replace(".", "").replace(" ", "").strip()
        
        # FILTRO DE ALUCINAÇÕES (v3.3 - Agora via is_hallucination dentro do transcribe)
        # O filtro já foi aplicado na chamada de self.transcribe()
        pass
        
        # MELHORIA v3.1: Filtro de texto repetido (alucinação típica em silêncio)
        # Detecta padrões como "e aí e aí e aí" ou "bip bip bip" que indicam alucinação
        if clean_text and text:
            import re
            text_lower = text.lower().strip()
            
            # Normaliza espaços múltiplos para um único espaço
            text_normalized_spaces = re.sub(r'\s+', ' ', text_lower)
            
            # Detecta palavra/frase repetida 3+ vezes seguidas
            # Suporta "e aí e aí e aí" ou "bip bip bip"
            # Filtro de texto repetido REMOVIDO na v3.3
            # Motivo: Bloqueava falas humanas repetitivas ("pode ligar", "alô alô")
            pass
            
            # MELHORIA v3.1: Proteção de voicemail
            # Verifica se o texto contém keywords de voicemail ANTES de filtrar como alucinação
            keywords_voicemail = [
                "recado", "mensagem", "caixa postal", "voicemail", "correio de voz",
                "encaminhada", "após o sinal", "após o bip", "grave seu", "deixe seu",
                "deixe sua", "sua chamada", "sua ligação", "caixa de mensagens"
            ]
            is_voicemail = any(kw in text_lower for kw in keywords_voicemail)
            
            # Detecta frases muito curtas em áudio com RMS baixo (provável alucinação)
            # Ex: "graças a deus" em áudio de 2.6s com RMS 0.01
            # MAS v3.4: Só descarta se NÃO tem match RAG forte (score < 0.6)
            # Isso protege voicemails com transcrições curtas mas identificados pelo RAG
            rag_score = result.get("rag_score", 0.0)
            has_strong_rag = rag_score >= 0.6
            if rms_val < 0.02 and len(text.split()) <= 4 and duration < 5.0 and not is_voicemail and not has_strong_rag:
                frases_suspeitas = ["graças a deus", "amém", "obrigado", "tchau", "ok"]
                if any(frase in text_lower for frase in frases_suspeitas):
                    print(f"   ⚠️  Alucinação suspeita: frase curta '{text}' com RMS baixo ({rms_val:.4f})")
                    clean_text = ""
                    text = ""
                    result["transcricao"] = ""
            
            # Se é voicemail mas foi marcado para filtrar, restaura
            if is_voicemail and not clean_text and result.get("transcricao") == "":
                print(f"   ✅ Voicemail detectado: restaurando transcrição")
                clean_text = text_normalized_spaces
                text = text_lower
                result["transcricao"] = text_lower
        
        # DEBUG (Remover depois)
        # print(f"DEBUG [{os.path.basename(file_path)}]: Beep={is_beep}, Text='{text}', Clean='{clean_text}'")

        if not clean_text:
            # Tem áudio (não é silêncio absoluto), mas sem fala inteligível
            
            # NOVA LÓGICA v3.2: CLIENTE MUDO vs LIGAÇÃO MUDA
            # Cliente Mudo = Conexão estabelecida (duração ≥3s) + Presença de áudio (beep OU RMS >0.002)
            # Ligação Muda = Sem conexão/atendimento
            
            # Verifica se há indicadores de CONEXÃO ESTABELECIDA
            conexao_estabelecida = duration >= 3.0 and (is_beep or rms_val > 0.002)
            
            if conexao_estabelecida:
                if is_beep:
                    # BEEP + SILÊNCIO: distinguir Caixa Postal vs Cliente Mudo pela DURAÇÃO
                    #
                    # Caixa Postal / URA gravadora:
                    #   → Beep curto → silêncio breve → áudio encerra (duração tipicamente < 8s)
                    #
                    # Cliente Mudo com beep de PABX:
                    #   → Beep de aviso de gravação → cliente atende mas não fala
                    #   → A linha FICA ABERTA por muito tempo (>= 8s)
                    #
                    # Regra: se duração >= 8s com beep → provavelmente CLIENTE MUDO (linha presa)
                    #        se duração <  8s com beep → provavelmente MÁQUINA (caixa postal/URA)
                    LIMIAR_CLIENTE_MUDO_COM_BEEP = 8.0  # segundos
                    if duration >= LIMIAR_CLIENTE_MUDO_COM_BEEP:
                        print(f"   🔍 Beep detectado MAS duração longa ({duration:.1f}s ≥ {LIMIAR_CLIENTE_MUDO_COM_BEEP}s) → provável CLIENTE MUDO com beep de PABX")
                        result["classificacao"] = "CLIENTE MUDO"
                        result["metodo"] = "Regra"
                        result["origem_conhecida"] = False
                        result["candidato_rag"] = True
                        result["detalhes"] = f"Beep de PABX + linha presa longa sem fala - RMS: {rms_val:.5f} - Dur: {duration:.1f}s"
                    else:
                        print(f"   🤖 Beep + silêncio curto ({duration:.1f}s) → ATENDIMENTO DE MÁQUINA (Caixa Postal/URA)")
                        result["classificacao"] = "ATENDIMENTO DE MÁQUINA"
                        result["metodo"] = "Regra"
                        result["origem_conhecida"] = False
                        result["candidato_rag"] = True
                        result["detalhes"] = f"Atendimento após beep sem fala (Caixa Postal detectada) - RMS: {rms_val:.5f} - Dur: {duration:.1f}s"
                else:
                    # CLIENTE MUDO: Alguém atendeu mas não fala (sem beep algum)
                    result["classificacao"] = "CLIENTE MUDO"
                    result["metodo"] = "Regra"
                    result["origem_conhecida"] = False
                    result["candidato_rag"] = True
                    result["detalhes"] = f"Conexão ativa sem fala - RMS: {rms_val:.5f} - Dur: {duration:.1f}s"
                
                # Refinamento por duração
                if duration >= 30.0:
                    result["detalhes"] += " (Linha presa longa)"
                
                # EDGE CASE: Marca para auditoria se RMS está na zona limítrofe (borderline)
                if 0.002 <= rms_val <= 0.005:
                    result["requer_auditoria"] = True
                    result["motivo_auditoria"] = f"RMS limítrofe ({rms_val:.5f}) - verificar se é realmente cliente mudo ou ligação muda"
                    print(f"   ⚠️  Marcado para AUDITORIA: RMS limítrofe {rms_val:.5f}")
                
                return self.normalize_result(result)
            
            # Se NÃO há conexão estabelecida → continua para LIGAÇÃO MUDA
            # Se RMS muito baixo (< 0.05), sem texto confiável, é ligação muda (ruído mínimo)
            # RMS < 0.05 indica que não há áudio útil, apenas ruído de linha
            if rms_val < 0.05:
                result["classificacao"] = "LIGAÇÃO MUDA"
                result["metodo"] = "Regra"
                result["origem_conhecida"] = False
                result["candidato_rag"] = True
                result["detalhes"] = f"Áudio mínimo/ruído sem fala útil - RMS: {rms_val:.5f} - Dur: {duration:.1f}s"
                
                # MELHORIA v3.1: Flag para auditoria humana
                # Casos com RMS muito baixo que tiveram transcrição (mesmo filtrada) são suspeitos
                # Tripla confirmação: marca para revisão manual
                if rms_val < 0.02 and duration > 2.0:
                    result["requer_auditoria"] = True
                    result["motivo_auditoria"] = f"RMS baixo ({rms_val:.4f}) + duração ({duration:.1f}s) - possível transcrição perdida"
                    print(f"   🔍 Marcado para AUDITORIA HUMANA: RMS baixo + duração significativa")
                
                return self.normalize_result(result)
            
            if is_beep:
                # Vai ser tratado no bloco 4.2 abaixo
                pass
            else:
                # Sem beep e sem fala -> CLIENTE MUDO Clássico (ou Ruído)
                # RMS >= 0.05 indica que há mídia ativa (ar na linha), mas sem fala
                if duration <= 2.5:
                    result["classificacao"] = "FALHA DE SINAL / REJEIÇÃO"
                    result["metodo"] = "Heurística"
                    result["origem_conhecida"] = False
                    result["candidato_rag"] = True
                elif 2.5 < duration < 8.0:
                    result["classificacao"] = "CLIENTE MUDO / DELAY"
                    result["metodo"] = "Heurística"
                    result["origem_conhecida"] = False
                    result["candidato_rag"] = True
                elif duration >= 9.5:
                    result["classificacao"] = "LINHA PRESA / PROBLEMA TÉCNICO"
                    result["metodo"] = "Heurística"
                    result["origem_conhecida"] = False
                    result["candidato_rag"] = True
                else:
                    result["classificacao"] = "CLIENTE MUDO"
                    result["metodo"] = "Regra"
                    result["origem_conhecida"] = False
                    result["candidato_rag"] = True
                 
                result["detalhes"] = f"Mídia ativa sem fala detectada - Dur: {duration:.1f}s"
                return self.normalize_result(result)

        # 4. Analisar conteúdo textual
        
        # 4.0 Validação Rápida de Padrões de Operadora (String Match) - v3.2
        # Mais rápido que RAG e mais preciso que heurísticas simples
        tipo_padrao_op, class_padrao_op = detectar_padrao_operadora(text)
        if tipo_padrao_op:
             print(f"   ☎️  Padrão Operadora Detectado: {tipo_padrao_op}")
             result["classificacao"] = class_padrao_op
             result["metodo"] = f"Padrão Operadora ({tipo_padrao_op})"
             result["origem_conhecida"] = True
             result["candidato_rag"] = False
             result["detalhes"] = f"Padrão Operadora: {tipo_padrao_op}"
             return self.normalize_result(result)

        # 4.1 Verificar Padrões Conhecidos (Prioridade MÁXIMA)
        
        # BUSCA SEMÂNTICA (RAG - COM VALIDAÇÃO MULTI-FATOR v4.2)
        # Threshold: 0.62 (62%) — equilibra precisão e recall
        # Multi-Fator: Conf, Beep, Blacklist Operadora, Auto-Correção URA, Perfil Curto
        if len(text) > 5:
            normalized_for_rag = self.normalize_text_for_rag(text_normalized)

            rag_match, rag_score = None, 0.0
            try:
                rag_match, rag_score = self.rag.search(normalized_for_rag, threshold=0.50)
            except Exception as e:
                import logging
                logging.error(f"Erro na busca RAG: {e}")

            if rag_match and rag_score >= 0.62:
                pattern_name = rag_match['padrao']
                pattern_text = rag_match.get('texto', '').lower()
                transcription_lower = text_normalized.lower()

                # Extrai classificação e confiança do padrão
                classificacao_especifica, conf_tipo = self.extract_classification_from_rag_match(rag_match, text_normalized)
                is_humano_pattern = 'humano' in classificacao_especifica.lower() or 'humano' in pattern_name.lower()

                # ── FATOR F3: Blacklist de Frases de Anúncio de Operadora ────────────────
                # Fonte única: TRIGGERS_ANUNCIO_OPERADORA (padroes_operadoras.py)
                # Veto ABSOLUTO: anula qualquer padrão RAG (humano OU voicemail) pois estas
                # frases indicam rejeição ANTES do atendimento, nunca dentro de um voicemail.
                has_machine_phrase = any(f in transcription_lower for f in TRIGGERS_ANUNCIO_OPERADORA)

                # F3a: Veto sobre padrão HUMANO (comportamento original)
                if has_machine_phrase and is_humano_pattern:
                    frase_detectada = next(f for f in TRIGGERS_ANUNCIO_OPERADORA if f in transcription_lower)
                    print(f"   🚫 VETO F3a (Frase de Operadora): '{frase_detectada}' anula RAG HUMANO ({pattern_name})")
                    result["detalhes"] += f" [VETO: Frase de operadora detectada — RAG HUMANO rejeitado]"
                    result["force_llm"] = True
                    # Não retorna: deixa o LLM decidir

                # F3b: Veto sobre padrão de VOICEMAIL/CAIXA POSTAL
                # "não foi possível completar" é anúncio de operadora, nunca mensagem de voicemail.
                # Impede que embeddings similares de "ligação/chamada" capturem padrões errados.
                elif has_machine_phrase and not is_humano_pattern:
                    is_voicemail_pattern_name = any(kw in pattern_name.lower() for kw in
                        ['voicemail', 'voice', 'correio', 'caixa', 'postal', 'recado', 'mensagem'])
                    is_voicemail_pattern_text = any(kw in pattern_text for kw in [
                        'encaminhada', 'caixa postal', 'correio de voz',
                        'após o sinal', 'após o bip', 'grave seu',
                        'deixe seu recado', 'deixe sua mensagem',
                    ])
                    if is_voicemail_pattern_name or is_voicemail_pattern_text:
                        frase_detectada = next(f for f in TRIGGERS_ANUNCIO_OPERADORA if f in transcription_lower)
                        print(f"   🚫 VETO F3b (Frase de Operadora vs RAG Voicemail): '{frase_detectada}' invalida padrão '{pattern_name}' → classificando como ANÚNCIO DE OPERADORA")
                        result["classificacao"] = "ANÚNCIO DE OPERADORA"
                        result["metodo"] = "Heurística (Veto F3b)"
                        result["origem_conhecida"] = False
                        result["candidato_rag"] = True
                        result["detalhes"] = f"Gatilho: '{frase_detectada}' [VETO F3b: Frase de operadora invalida RAG Voicemail ({pattern_name} score={rag_score:.2f})]"
                        return self.normalize_result(result)

                else:
                    # ── FATOR F4: Auto-Correção URA tem prioridade sobre HUMANO ──────────────
                    ura_ja_detectada = '[auto-correction: ura' in result.get('detalhes', '').lower()
                    if ura_ja_detectada and is_humano_pattern:
                        print(f"   🚫 VETO F4 (Auto-Correção URA): Padrão '{pattern_name}' ignorado — transcrição já identificada como URA")
                        result["detalhes"] += f" [VETO: URA detectada — RAG HUMANO ignorado]"
                        result["force_llm"] = True
                        # Não retorna: deixa o LLM decidir

                    else:
                        # ── FATOR F2: Beep de Voicemail veta HUMANO ──────────────────────────────
                        beep_voicemail_ativo = 'beep voicemail detectado' in result.get('detalhes', '').lower() or \
                                               result.get('is_beep', False)
                        if beep_voicemail_ativo and is_humano_pattern:
                            print(f"   🚫 VETO F2 (Beep Voicemail + RAG HUMANO): Contradição física — escalando para LLM")
                            result["detalhes"] += f" [VETO: Beep Voicemail contradiz RAG HUMANO]"
                            result["force_llm"] = True
                            # Não retorna: deixa o LLM decidir

                        else:
                            # ── FATOR F1+F6: Confiança RAG obrigatória ≥ 0.50 para veredito final ──
                            if is_humano_pattern and conf_tipo < 0.50:
                                print(f"   🟡 VETO F1 (Conf RAG baixa={conf_tipo:.2f} < 0.50): Escalando '{pattern_name}' para LLM")
                                result["detalhes"] += f" [RAG SEMANTIC MATCH: {pattern_name} (Score: {rag_score:.2f} - Conf: {conf_tipo:.2f}) - Conf insuficiente → LLM decidirá]"
                                result["force_llm"] = True
                                # Não retorna: deixa o LLM decidir

                            else:
                                # ── FATOR F5: Áudio curto + monólogo = perfil suspeito de máquina ──────
                                perfil_ura_curto = duration < 5.0 and is_humano_pattern and rag_score < 0.82
                                if perfil_ura_curto:
                                    print(f"   🟡 VETO F5 (Curto+Monólogo): {duration:.1f}s + padrão HUMANO score {rag_score:.2f} — LLM confirmará")
                                    result["detalhes"] += f" [RAG SEMANTIC MATCH: {pattern_name} (Score: {rag_score:.2f} - Conf: {conf_tipo:.2f}) - Áudio curto suspeito → LLM decidirá]"
                                    result["force_llm"] = True
                                    # Não retorna: deixa o LLM decidir

                                else:
                                    # ─── TODOS OS FATORES PASSARAM: Aceita veredito do RAG ──────────────
                                    print(f"   ✅ RAG HIT CONFIRMADO (Multi-Fator): {pattern_name} (Score: {rag_score:.3f} | Conf: {conf_tipo:.2f})")

                                    validation_passed = True
                                    if rag_score < 0.75:
                                        is_voicemail_pattern = any(kw in pattern_text for kw in [
                                            'encaminhada', 'voicemail', 'voice mail', 'correio', 'recado', 'mensagem'
                                        ])
                                        is_operator_pattern = any(kw in pattern_text for kw in [
                                            'operadora', 'inexistente', 'fora de área', 'tente mais tarde', 'número'
                                        ])
                                        if is_voicemail_pattern:
                                            has_kw = any(kw in transcription_lower for kw in [
                                                'encaminhada', 'voicemail', 'voice mail', 'correio', 'voz', 'recado'
                                            ])
                                            if not has_kw:
                                                print(f"   ⚠️  RAG REJEITADO: {pattern_name} ({rag_score:.3f}) - Sem keywords de voicemail")
                                                validation_passed = False
                                        elif is_operator_pattern:
                                            has_kw = any(kw in transcription_lower for kw in [
                                                'operadora', 'inexistente', 'fora', 'área', 'tente', 'tarde', 'número'
                                            ])
                                            if not has_kw:
                                                print(f"   ⚠️  RAG REJEITADO: {pattern_name} ({rag_score:.3f}) - Sem keywords de operadora")
                                                validation_passed = False

                                    if validation_passed:
                                        cat_rag = rag_match.get('classificacao', '').upper()
                                        if "HUMANO" in cat_rag or "HUMANO" in classificacao_especifica.upper():
                                            result["classificacao"] = "ATENDIMENTO HUMANO"
                                        elif "OPERADORA" in cat_rag or "OPERADORA" in classificacao_especifica.upper():
                                            result["classificacao"] = "ANÚNCIO DE OPERADORA"
                                        elif "CLIENTE MUDO" in cat_rag or "CLIENTE MUDO" in classificacao_especifica.upper():
                                            result["classificacao"] = "CLIENTE MUDO"
                                        elif "MUDA" in cat_rag or "MUDA" in classificacao_especifica.upper():
                                            result["classificacao"] = "LIGAÇÃO MUDA"
                                        else:
                                            result["classificacao"] = "ATENDIMENTO DE MÁQUINA"
                                            
                                        result["padrao_rag"] = pattern_name
                                        result["metodo"] = f"RAG ({pattern_name})"
                                        result["origem_conhecida"] = True
                                        result["candidato_rag"] = False
                                        result["detalhes"] = f"RAG SEMANTIC MATCH: {pattern_name} (Score: {rag_score:.2f} - Conf: {conf_tipo:.2f}) - Categoria Original: {cat_rag}"
                                        return self.normalize_result(result)

            # Near-Miss: score relevante mas abaixo do threshold — escala para LLM
            elif rag_match and rag_score > 0.45:
                pattern_name = rag_match['padrao']
                print(f"   ⚠️  RAG Near-Miss: Score {rag_score:.3f} (abaixo de 0.62) - ESCALANDO PARA LLM")
                result["detalhes"] += f" [RAG Near-Miss: {pattern_name} ({rag_score:.3f})]"



        # Se der match aqui, sobrescreve qualquer beep
        for pattern_text, pattern_name in self.known_patterns.items():
            if pattern_text in text:
                result["classificacao"] = "ATENDIMENTO DE MÁQUINA"
                result["padrao_rag"] = pattern_name
                result["metodo"] = "Heurística"
                result["origem_conhecida"] = False
                result["candidato_rag"] = True
                result["detalhes"] = f"Padrão identificado: {pattern_name}"
                # Passa pela normalização para garantir formato consistente
                return self.normalize_result(result)

        # 4.2 Se não for padrão conhecido, mas tinha beep
        if is_beep:
            # print(f"DEBUG: Entering Step 4.2 block. Clean text len: {len(clean_text) if clean_text else 0}")
            
            # Reutiliza clean_text calculado anteriormente
            clean_text_check = clean_text 
            
            if clean_text_check and len(clean_text_check) > 20:
                # Tem fala e tem beep -> Provável Secretária Eletrônica falando
                result["classificacao"] = "ATENDIMENTO DE MÁQUINA"
                result["metodo"] = "Heurística"
                result["origem_conhecida"] = False
                result["candidato_rag"] = True
                result["detalhes"] = f"{beep_details} + Texto: {text[:20]}..."
                return self.normalize_result(result)
            elif clean_text_check and 1 <= len(clean_text_check) <= 20:
                # EDGE CASE: Transcrição curta (ex: "alô", "oi", "abertura", "boa noite")
                # Pode ser humano OU máquina - ESCALAR PARA LLM
                result["classificacao"] = "ATENDIMENTO DE MÁQUINA"  # Classificação padrão (será refinada pelo LLM)
                result["metodo"] = "Heurística"
                result["origem_conhecida"] = False
                result["candidato_rag"] = True
                result["detalhes"] = f"{beep_details} + Texto curto ambíguo: '{clean_text_check}'"
                
                # Marca para auditoria + FORÇA análise LLM
                result["requer_auditoria"] = True
                result["motivo_auditoria"] = f"Transcrição ambígua ('{clean_text_check}') - pode ser humano ou máquina. Requer análise LLM."
                result["force_llm"] = True  # ✅ NOVO: Flag para forçar LLM mesmo com classificação final
                print(f"   ⚠️  EDGE CASE: Transcrição curta '{clean_text_check}' - Marcado para LLM/Auditoria")
                
                # NÃO retorna aqui - deixa continuar para SmartCallClassifier processar
                # return self.normalize_result(result)  # ❌ REMOVIDO

            else:
                # Tem Beep mas não tem fala relevante.
                # Assumimos que é sinalização de rede ou ruído tonal.
                
                # Garante que temos max_rms calculado
                local_rms = librosa.feature.rms(y=y)[0]
                local_max_rms = np.max(local_rms)
                
                # CÁLCULO DE DURAÇÃO DO ÁUDIO
                duration = len(y) / sr
                
                # LÓGICA DE CLASSIFICAÇÃO POR DURAÇÃO (Pedido do Usuário)
                # 0 - 2 seg -> FALHA DE SINAL / REJEIÇÃO
                # 3 - 7 seg -> CLIENTE MUDO / DELAY
                # +10 seg -> LINHA PRESA / PROBLEMA TÉCNICO
                
                # Default Logic (Silêncio / Low RMS)
                final_classification = "LIGAÇÃO MUDA"
                base_detail = "Beep Isolado (Sinalização)"
                
                # Se tiver volume considerável, pode ser Cliente Mudo
                # MELHORIA v3.2: MAS se transcrição vazia (alucinação), é ligação muda
                if local_max_rms >= 0.05 and (clean_text or text):
                     final_classification = "CLIENTE MUDO"
                     base_detail = "Mídia ativa com tom continuo"
                elif not clean_text and not text:
                     # Beep sozinho sem fala = ligação muda
                     base_detail = "Beep Isolado (Sem fala) - Alucinação filtrada"

                # Refinamento por Duração (Sobrescreve a classificação base)
                # MAS: Se é beep isolado sem fala, mantém como LIGAÇÃO MUDA
                if "Beep Isolado (Sem fala)" not in base_detail:
                    # Adicionando tolerâncias para evitar buracos (2.1s, 8.5s...)
                    if duration <= 2.9: 
                        final_classification = "FALHA DE SINAL / REJEIÇÃO"
                    elif 2.9 < duration < 9.0: 
                        final_classification = "CLIENTE MUDO / DELAY"
                    elif duration >= 9.0: 
                        final_classification = "LINHA PRESA / PROBLEMA TÉCNICO"
                    
                result["classificacao"] = final_classification
                result["metodo"] = "Heurística"
                result["origem_conhecida"] = False
                result["candidato_rag"] = True
                result["detalhes"] = f"{base_detail} - Sem fala útil - Dur: {duration:.1f}s"
                return self.normalize_result(result)

        # 4.3 Verificar Gatilhos de Máquina e Operadora
        for category, triggers in self.triggers.items():
            for trigger in triggers:
                if trigger in text:
                    result["classificacao"] = category
                    result["metodo"] = "Heurística"
                    result["origem_conhecida"] = False
                    result["candidato_rag"] = True
                    result["detalhes"] = f"Gatilho: '{trigger}'"
                    return self.normalize_result(result)

        # 4.4 Heurísticas Simples para Humanos Óbvios (Antes do LLM)
        # Detecta casos óbvios de humanos para evitar chamadas desnecessárias ao LLM
        text_lower = text.lower()
        saudoes_comuns = ["alô", "oi", "olá", "bom dia", "boa tarde", "boa noite", "olá bom dia"]
        perguntas_comuns = ["como posso ajudar", "em que posso ajudar", "preciso de", "gostaria de"]
        
        tem_saudacao = any(saudacao in text_lower for saudacao in saudoes_comuns)
        tem_pergunta = any(pergunta in text_lower for pergunta in perguntas_comuns)
        texto_substantivo = len(text.split()) > 5
        
        # MELHORIA v3.1: Expandido filtro de keywords de máquina para evitar falsos positivos
        # Isso NÃO afeta RAG (que roda antes), só pega casos que falharam no RAG
        keywords_maquina = [
            # Voicemail/Caixa postal
            "recado", "caixa postal", "após o sinal", "grave seu",
            "voicemail", "voice mail", "correio de voz",
            "encaminhada", "encaminhado", "foi encaminhada",
            "deixe sua mensagem", "após o bip", "após o beep",
            # URA
            "pressione", "digite", "para falar com",
            # Mensagens automáticas
            "sua chamada", "sua ligação"
        ]
        nao_e_maquina = not any(word in text_lower for word in keywords_maquina)
        
        if tem_saudacao and texto_substantivo and nao_e_maquina:
            result["classificacao"] = "HUMANO"
            result["metodo"] = "Heurística"
            result["origem_conhecida"] = False
            result["candidato_rag"] = True
            result["detalhes"] = f"Detecção heurística: Saudação + texto substantivo ({len(text.split())} palavras)"
            return self.normalize_result(result)
        
        if tem_pergunta and texto_substantivo and nao_e_maquina:
            result["classificacao"] = "HUMANO"
            result["metodo"] = "Heurística"
            result["origem_conhecida"] = False
            result["candidato_rag"] = True
            result["detalhes"] = f"Detecção heurística: Pergunta + texto substantivo ({len(text.split())} palavras)"
            return self.normalize_result(result)

        if len(text.split()) > 10 and not tem_saudacao:
             # Se texto longo sem saudação e não caiu em padrões acima, não presuma máquina diretamente
             # Marca para forçar a análise profunda do LLM + Forense
             result["classificacao"] = "DESCONHECIDO"
             result["metodo"] = "Heurística (Encaminhado p/ LLM)"
             result["origem_conhecida"] = False
             result["candidato_rag"] = True
             result["force_llm"] = True
             result["detalhes"] = "Texto longo sem saudação (Genérico) - Requer LLM"
             
        # ---------------------------------------------------------
        # PÓS-PROCESSAMENTO / NORMALIZAÇÃO
        # ---------------------------------------------------------
        return self.normalize_result(result)

    def normalize_result(self, result):
        """
        Mapeia as categorias técnicas detalhadas para as 5 categorias canônicas do sistema legado.
        IMPORTANTE: Preserva metadados do RAG (metodo, origem_conhecida, candidato_rag, padrao_rag).
        NOVO: Classifica padrões RAG de voicemail como "Atendimento de Padrão Conhecido"
        """
        cat = result.get("classificacao", "").upper()
        
        # 🔒 PRESERVA metadados se veio do RAG
        is_from_rag = result.get("metodo") == "RAG"
        
        # 🔒 PRESERVA metadados se veio da IA ou Veto Forense
        is_from_ia = ("INTELIGÊNCIA" in str(result.get("metodo", "")).upper() or 
                     str(result.get("classificacao", "")).startswith("IA:") or 
                     "VETO" in str(result.get("detalhes", "")).upper() or
                     "RESGATE LOW RMS" in str(result.get("metodo", "")).upper())
        # Trata transcrição vazia para o CSV não ficar com buracos
        transc_vazia = not result.get("transcricao", "").strip() or result.get("transcricao", "") == "Sem transcrição."

        if is_from_ia:
            if transc_vazia:
                if result.get("is_beep"):
                    result["transcricao"] = "[Beep detectado - Sem fala]"
                else:
                    result["transcricao"] = "[Sem fala capturada pelo VAD]"
            
            # Normalização rigorosa para categorias vindas da IA
            if "MAQUINA" in cat or "MÁQUINA" in cat:
                result["classificacao"] = "IA: ATENDIMENTO DE MÁQUINA" if str(result.get("classificacao", "")).startswith("IA:") else "ATENDIMENTO DE MÁQUINA"
            elif "HUMANO" in cat:
                result["classificacao"] = "IA: ATENDIMENTO HUMANO" if str(result.get("classificacao", "")).startswith("IA:") else "ATENDIMENTO HUMANO"
            elif "LIGAÇÃO MUDA" in cat or "LIGACAO MUDA" in cat or "FALHA" in cat or "REJEIÇÃO" in cat:
                result["classificacao"] = "IA: LIGAÇÃO MUDA" if str(result.get("classificacao", "")).startswith("IA:") else "LIGAÇÃO MUDA"
            elif "CLIENTE MUDO" in cat:
                result["classificacao"] = "IA: CLIENTE MUDO" if str(result.get("classificacao", "")).startswith("IA:") else "CLIENTE MUDO"
                
            return result
        # Detectar tipo de beep (toque vs caixa‑postal)
        if result.get("is_beep"):
            # Duração > 2 s indica beep de caixa‑postal, caso contrário toque
            result["beep_type"] = "CAIXA" if result.get("duration", 0) > 2.0 else "TOQUE"
        else:
            result["beep_type"] = None
        
        # 🆕 NOVA REGRA: Se veio do RAG e é voicemail/máquina, classifica como "Padrão Conhecido"
        if is_from_rag and ("MAQUINA" in cat or "MÁQUINA" in cat or "VOICEMAIL" in cat or "CORREIO" in cat):
            result["classificacao"] = "ATENDIMENTO DE PADRÃO CONHECIDO"
            # Mantém metadados do RAG
            return result
        
        # ─────────────────────────────────────────────────────────────
        # 1️⃣ REGRAS DE SILENÇO/MUTE  (prioridade sobre qualquer beep)
        # ─────────────────────────────────────────────────────────────
        # Ligação Muda: RMS mínimo ou falha de sinal
        if "LIGAÇÃO MUDA" in cat or "FALHA DE SINAL" in cat or "REJEIÇÃO" in cat:
            result["classificacao"] = "LIGAÇÃO MUDA"
            if not is_from_rag:
                result["metodo"] = "Regra"
                result["origem_conhecida"] = False
                result["candidato_rag"] = True
            
            # Limpa flag de LLM que beeps enganosos poderiam ter ativado
            if "force_llm" in result:
                result["force_llm"] = False

            # campos de auditoria
            result["rms"] = result.get("rms")
            result["silence_duration"] = result.get("silence_duration")
            result["beep_type"] = result.get("beep_type")
            if transc_vazia:
                result["transcricao"] = "[Silêncio/Ruído sem fala capturada]"
            return result

        # Cliente Mudo: silêncio ativo com energia mínima e duração
        if "CLIENTE MUDO" in cat or "LINHA PRESA" in cat or "PROBLEMA TÉCNICO" in cat or "DELAY" in cat:
            rms_val = result.get("rms", 0) or 0
            sil_val = result.get("silence_duration", 0) or 0
            dur_val = result.get("duration", result.get("duracao", 0)) or 0
            
            if rms_val > 0.005 and (sil_val > 3 or dur_val >= 2.5):
                result["classificacao"] = "CLIENTE MUDO"
                if not is_from_rag:
                    result["metodo"] = "Regra"
                    result["origem_conhecida"] = False
                    result["candidato_rag"] = True
                
                # Reseta LLM para Cliente Mudo confirmado não cair em Desconhecido
                if "force_llm" in result:
                    result["force_llm"] = False

                # campos de auditoria
                result["rms"] = rms_val
                result["silence_duration"] = sil_val
                result["beep_type"] = result.get("beep_type")
                if transc_vazia:
                    result["transcricao"] = "[Mudo/Espera sem fala humana]"
                return result

        # ─────────────────────────────────────────────────────────────
        # 2️⃣ REGRA DE BEEP  (após mute)
        # ─────────────────────────────────────────────────────────────
        if result.get("is_beep"):
            # Beep de caixa-postal com texto → máquina
            if result.get("beep_type") == "CAIXA" and not transc_vazia:
                result["classificacao"] = "ATENDIMENTO DE MÁQUINA"
                if not is_from_rag:
                    result["metodo"] = "Heurística (Beep Caixa)"
                    result["detalhes"] += " [Beep Caixa-postal Detectado]"
                    result["origem_conhecida"] = False
                    result["candidato_rag"] = True
                return result
            
            # 🛡️ PROTEÇÃO: Se a heurística forte já detectou uma URA (Auto-Correction), não sobrescreva.
            if "[Auto-Correction:" in result.get("detalhes", "") and result.get("classificacao", "") == "ATENDIMENTO DE MÁQUINA":
                # Preserva a nossa detecção definitiva sem empurrar para o LLM.
                return result

            # Beep sem transcrição → Se já determinamos que é máquina (Beep + Silêncio Longo), preservamos!
            if transc_vazia:
                if result.get("classificacao") == "ATENDIMENTO DE MÁQUINA" and not result.get("force_llm"):
                    # Preserva a nossa detecção definitiva
                    return result
                    
                result["classificacao"] = "DESCONHECIDO"
                if not is_from_rag:
                    result["metodo"] = "Heurística (Beep Ambíguo p/ LLM)"
                    result["detalhes"] += " [Beep Isolado sem fala - Requer IA]"
                    result["origem_conhecida"] = False
                    result["candidato_rag"] = True
                    result["force_llm"] = True
                return result
            # Beep com transcrição → NÃO decide aqui. Delega ao forense/LLM.
            # A regra 'beep+fala = máquina' é falsa para beeps de gravação PABX.
            # Mantém classificação otimista (HUMANO); LLM confirma ou corrige.
            result["classificacao"] = "ATENDIMENTO HUMANO"
            if not is_from_rag:
                result["metodo"] = "Heurística (Beep → LLM)"
                result["detalhes"] = result.get("detalhes", "") + " [Beep Detectado]"
                result["origem_conhecida"] = False
                result["candidato_rag"] = True
                result["force_llm"] = True
            return result

        

        # ─────────────────────────────────────────────────────────────
        # 3️⃣ FALLBACK GENÉRICO  (categorias de máquina)
        # ─────────────────────────────────────────────────────────────
        if "MAQUINA" in cat or "MÁQUINA" in cat or "SECRETÁRIA" in cat or "VOICEMAIL" in cat or "CORREIO" in cat:
            result["classificacao"] = "ATENDIMENTO DE MÁQUINA"
            if not is_from_rag:
                result["metodo"] = "Heurística"
                result["origem_conhecida"] = False
                result["candidato_rag"] = True
            return result
        
        elif "OPERADORA" in cat or "ANÚNCIO" in cat or "EXISTE" in cat or "FORA DE ÁREA" in cat:
            result["classificacao"] = "ANÚNCIO DE OPERADORA"
            if not is_from_rag:
                result["metodo"] = "Heurística"
                result["origem_conhecida"] = False
                result["candidato_rag"] = True
            
        elif "PADRÃO CONHECIDO" in cat:
             # Fallback num caso legado
             result["classificacao"] = "ATENDIMENTO DE MÁQUINA"
             if not is_from_rag:
                 result["metodo"] = "Heurística"
                 result["origem_conhecida"] = False
                 result["candidato_rag"] = True
             
        elif "CLIENTE MUDO" in cat or "LINHA_PRESA" in cat or "LINHA PRESA" in cat or "DELAY" in cat:
            # Mapeia tudo que é silêncio de espera ou linha presa para 'cliente mudo'
            result["classificacao"] = "CLIENTE MUDO"
            if not is_from_rag:
                result["metodo"] = "Regra"
                result["origem_conhecida"] = False
                result["candidato_rag"] = True
            
        elif "LIGAÇÃO MUDA" in cat or "FALHA_SINAL" in cat or "FALHA DE SINAL" in cat or "REJEIÇÃO" in cat:
            # Mapeia falhas e silêncio absoluto para 'ligação muda'
             result["classificacao"] = "LIGAÇÃO MUDA"
             if not is_from_rag:
                 result["metodo"] = "Regra"
                 result["origem_conhecida"] = False
                 result["candidato_rag"] = True

        elif "HUMANO" in cat:
             result["classificacao"] = "ATENDIMENTO HUMANO" # Padronizado
             if not is_from_rag:
                 result["metodo"] = "Heurística"
                 result["origem_conhecida"] = False
                 result["candidato_rag"] = True
        
        elif "OUTRO" in cat:
            # Se a IA não soube, tentamos salvar pela duração ou texto
            desc = result.get("detalhes", "").lower() + result.get("transcricao", "").lower()
            if "correio" in desc or "recado" in desc or "encaminhada" in desc:
                 result["classificacao"] = "ATENDIMENTO DE MÁQUINA"
                 if not is_from_rag:
                     result["metodo"] = "Heurística"
                     result["origem_conhecida"] = False
                     result["candidato_rag"] = True
            elif len(result.get("transcricao", "")) < 5:
                 result["classificacao"] = "LIGAÇÃO MUDA" # Vazio -> Muda
                 if not is_from_rag:
                     result["metodo"] = "Regra"
                     result["origem_conhecida"] = False
                     result["candidato_rag"] = True
            else:
                 result["classificacao"] = "ATENDIMENTO DE MÁQUINA" # Default seguro para auditoria: Máquina (contém áudio estranho)
                 if not is_from_rag:
                     result["metodo"] = "Heurística"
                     result["origem_conhecida"] = False
                     result["candidato_rag"] = True

        if transc_vazia and "MAQUINA" in result.get("classificacao", ""):
            result["transcricao"] = "[Atendimento de máquina sem fala detectada/Beep]"

        return result



    def organize_files(self, results, base_output_dir):
        """
        Organiza os arquivos processados em pastas baseadas na classificação.
        Cria uma pasta mãe e, dentro dela, uma subpasta por classificação
        normalizada.
        """
        organized_count = 0
        print(f"\n📂 Organizando arquivos em: {base_output_dir}")

        for row in results:
            file_path = row.get("caminho_completo")
            category = row.get("classificacao", "") or "ERRO"

            # Normaliza nome da pasta (Mantém Maiúsculas e Acentos, remove apenas caracteres perigosos)
            folder_name = category.strip()
            # Remove caracteres proibidos em sistemas de arquivos
            for char in ["/", "\\", ":", "*", "?", "\"", "<", ">", "|"]:
                folder_name = folder_name.replace(char, "_")

            target_dir = os.path.join(base_output_dir, folder_name or "erro")
            if not os.path.exists(target_dir):
                os.makedirs(target_dir)

            if file_path and os.path.exists(file_path):
                file_name = os.path.basename(file_path)
                target_path = os.path.join(target_dir, file_name)
                try:
                    shutil.copy2(file_path, target_path)
                    organized_count += 1
                except Exception as e:
                    print(f"Erro ao copiar {file_name}: {e}")

        print(f"✅ {organized_count} arquivos organizados com sucesso.")

    def process_batch(self, input_path, output_csv="relatorios/relatorio_chamadas.csv", organize=False):
        results = []
        files = []
        
        if os.path.isdir(input_path):
            files = [os.path.join(input_path, f) for f in os.listdir(input_path) if f.lower().endswith(('.wav', '.mp3', '.ogg'))]
        else:
            files = [input_path]

        print(f"Iniciando processamento de {len(files)} arquivos...")
        
        # Loop de processamento removido (era redundante)


        # Garante que o diretório de saída existe
        output_dir = os.path.dirname(output_csv)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)

        # Gerar CSV (Incremental)
        # Adicionado 'caminho_completo' ao CSV e campos técnicos
        fieldnames = ['arquivo', 'classificacao', 'detalhes', 'transcricao', 'transcricao_original', 'caminho_completo', 'duracao', 'rms', 'is_beep', 'num_speakers', 'trocas_turno']
        
        with open(output_csv, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames, extrasaction='ignore')
            writer.writeheader()
            
        for f in files:
            res = self.classify(f)
            results.append(res)
            
            with open(output_csv, 'a', newline='', encoding='utf-8') as csvfile:
                 writer = csv.DictWriter(csvfile, fieldnames=fieldnames, extrasaction='ignore')
                 writer.writerow(res)
        
        print(f"\nProcessamento concluído! Relatório salvo em: {output_csv}")
        
        # Resumo no terminal
        print("\n--- RESUMO ---")
        counts = {}
        for r in results:
            cat = r['classificacao']
            counts[cat] = counts.get(cat, 0) + 1
        
        for cat, count in counts.items():
            print(f"{cat}: {count}")
        
        # Gera Dashboard Excel automaticamente
        try:
            from generate_report import generate_report
            print("\n📊 Gerando dashboard Excel...")
            generate_report(output_csv)
        except Exception as e:
            print(f"⚠️  Aviso: Não foi possível gerar dashboard Excel: {e}")
            print("   (O CSV foi salvo normalmente)")

        # Chama AI Reviewer (Automático)
        try:
            print("\n🧠 Iniciando revisão automática via IA...")
            import subprocess
            # Tenta encontrar o script
            reviewer_script = "scripts/ai_reviewer.py"
            if not os.path.exists(reviewer_script):
                # Tenta caminho relativo se rodando de src/
                reviewer_script = "../scripts/ai_reviewer.py"
            
            if os.path.exists(reviewer_script):
                subprocess.run([sys.executable, reviewer_script, output_csv], check=False)
            else:
                 print(f"⚠️ Script ai_reviewer.py não encontrado.")
        except Exception as e:
            print(f"⚠️ Erro ao executar AI Reviewer: {e}")

        # Organização opcional dos arquivos por classificação
        if organize:
            # NOVO: Cria uma pasta única para todo o lote (CSV + Excel + Review + Gravações)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            batch_folder = os.path.join(output_dir or "relatorios", f"lote_{timestamp}")
            os.makedirs(batch_folder, exist_ok=True)
            
            # Move/copia CSV para a pasta do lote
            csv_basename = os.path.basename(output_csv)
            new_csv_path = os.path.join(batch_folder, csv_basename)
            shutil.copy2(output_csv, new_csv_path)
            print(f"📁 Pasta do lote criada: {batch_folder}")
            
            # Gera Excel na pasta do lote
            try:
                from generate_report import generate_report
                print("📊 Gerando dashboard Excel na pasta do lote...")
                generate_report(new_csv_path)
            except Exception as e:
                print(f"⚠️ Aviso: Não foi possível gerar dashboard Excel: {e}")
            
            # Chama AI Reviewer salvando na pasta do lote
            try:
                print("\n🧠 Iniciando revisão automática via IA...")
                reviewer_script = "scripts/ai_reviewer.py"
                if not os.path.exists(reviewer_script):
                    reviewer_script = "../scripts/ai_reviewer.py"
                
                if os.path.exists(reviewer_script):
                    subprocess.run([sys.executable, reviewer_script, new_csv_path], check=False)
                else:
                    print(f"⚠️ Script ai_reviewer.py não encontrado.")
            except Exception as e:
                print(f"⚠️ Erro ao executar AI Reviewer: {e}")
            
            # Organiza gravações em subpastas por classificação
            arquivos_dir = os.path.join(batch_folder, "arquivos_organizados")
            self.organize_files(results, arquivos_dir)
            
            print(f"\n✅ Lote completo salvo em: {batch_folder}")
            print(f"   📄 CSV: {csv_basename}")
            print(f"   📊 Excel: Relatorio_Auditoria_*.xlsx")
            print(f"   📝 Review IA: REVIEW_IA_*.md")
            print(f"   📂 Gravações: arquivos_organizados/")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Classificador de Chamadas")
    parser.add_argument("input_path", help="Arquivo de áudio ou PASTA com áudios para analisar")
    parser.add_argument("--output", default="relatorios/relatorio_chamadas.csv", help="Nome do arquivo CSV de saída")
    parser.add_argument("--organize", action="store_true", help="Organizar arquivos em pastas por classificação")
    args = parser.parse_args()

    if not os.path.exists(args.input_path):
        print("Entrada não encontrada.")
        exit(1)

    classifier = CallClassifier()
    classifier.process_batch(args.input_path, args.output, organize=args.organize)
