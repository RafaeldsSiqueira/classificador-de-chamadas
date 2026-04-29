import os
import logging
import json
import librosa
import numpy as np
import tempfile
import subprocess
import traceback
from datetime import datetime

def recover_audio_if_needed(file_path):
    """
    Tenta abrir o arquivo com librosa. Se falhar (provável ADPCM), converte para PCM temporário.
    Retorna (path_to_use, is_temp)
    """
    try:
        # Tenta carregar os primeiros 100ms para validar formato
        librosa.load(file_path, duration=0.1)
        return file_path, False
    except Exception:
        try:
            tmp_fd, tmp_path = tempfile.mkstemp(suffix=".wav")
            os.close(tmp_fd)
            
            subprocess.run([
                "ffmpeg", "-y", "-i", file_path,
                "-ar", "16000", "-ac", "1", "-acodec", "pcm_s16le",
                tmp_path
            ], capture_output=True, check=True)
            
            logging.info(f"✅ Áudio recuperado (PCM) para análise completa: {os.path.basename(file_path)}")
            return tmp_path, True
        except Exception as e:
            logging.error(f"Falha crítica ao recuperar áudio {file_path}: {e}")
            return file_path, False

def analyze_file(file_path, classifier, diarizer):
    """
    Analisa um arquivo usando Lógica Forense Modular (6 Camadas).
    """
    result = {
        "arquivo": os.path.basename(file_path),
        "caminho_completo": file_path,
        "classificacao_original": "ROBÔ/URA",
        "nova_classificacao": None,
        "motivo": "",
        "transcricao": "",
        "score_sintetico": 0.0,
        "num_speakers": 0,
        "overlap_ratio": 0.0,
        "spectral_rolloff": 0.0,
        "spectral_flatness": 0.0,
        "spectral_centroid_std": 0.0
    }

    # RECUPERAÇÃO UNIVERSAL: Se o arquivo for ADPCM, todas as camadas usam o PCM convertido
    path_to_analyze, is_temp = recover_audio_if_needed(file_path)
    details = []

    try:
        # 1. Análise Espectral (Física)
        spectral = analyze_spectral_features(path_to_analyze)
        if spectral:
            result["spectral_rolloff"] = spectral["rolloff_mean"]
            result["spectral_flatness"] = spectral["flatness_mean"]
            result["spectral_centroid_std"] = spectral.get("centroid_std", 0)
        
        # 1.5 Detecção de Beep Inicial
        has_early_beep, beep_type, early_beep_freq = detect_early_beep(path_to_analyze)
        if has_early_beep:
            result["has_early_beep"] = True
            result["beep_type"] = beep_type

        # 2. Diarização (Comportamental)
        num_speakers = 0
        turns = 0
        overlap_ratio = 0.0
        is_likely_human_dialogue = False
        
        try:
            diar_result = diarizer.process_file(path_to_analyze)
            if diar_result.get("error", "").startswith("CORRUPTED_FILE"):
                result["nova_classificacao"] = "ERRO"
                result["motivo"] = diar_result["error"]
                return result
            
            num_speakers = diar_result.get("num_speakers", 0)
            turns = diar_result.get("turns", 0)
            overlap_ratio = diar_result.get("overlap_ratio", 0.0)
            is_likely_human_dialogue = diar_result.get("is_likely_human_dialogue", False)
        except Exception as e:
            logging.error(f"Erro diarização em {file_path}: {e}")

        result["num_speakers"] = num_speakers
        result["overlap_ratio"] = overlap_ratio

        # 3. Transcrição (Semântica)
        transcricao = ""
        if classifier is not None:
            try:
                transcricao = classifier.transcribe(path_to_analyze)
            except Exception as e:
                logging.error(f"Erro na transcrição Whisper em {file_path}: {e}")
        result["transcricao"] = transcricao

        # 4. Cálculo do Score Forense
        score, details = compute_forensic_score(
            overlap_ratio, turns, spectral, num_speakers, transcricao, is_likely_human_dialogue, has_early_beep
        )
        result["score_sintetico"] = score

        # 5. Decisão Final (com Tira-Teima LLM)
        # RAG tem prioridade. Só resgata Automático se tiver certeza absoluta (Score <= -0.7)
        if score <= -0.7:
            result["nova_classificacao"] = "HUMANO"
            details.append("Score Muito Baixo (Evidência Humana Esmagadora)")
        
        elif score >= 0.0:
            result["nova_classificacao"] = "ROBÔ/URA"
            details.append("Score Alto (Evidência Robô Forte)")
            # SEM TIRA-TEIMA: Se RAG diz que é Padrão e Física diz que é Robô, ENTÃO É ROBÔ.
            # (Removido Safety Net para evitar Falsos Positivos)
        else:
            # Zona Cinza: LLM como Juiz
            if classifier is not None:
                logging.info(f"⚖️ Score incerto ({score:.2f}) em {result['arquivo']}, acionando LLM...")
                veredicto, justificativa = forensic_llm_check(
                    classifier, transcricao, score, details, spectral, num_speakers, overlap_ratio
                )
                
                if veredicto == "HUMANO":
                    result["nova_classificacao"] = "HUMANO (LLM)"
                    details.append(f"LLM: Humano ({justificativa})")
                elif veredicto == "ROBO":
                    result["nova_classificacao"] = "ROBÔ/URA (LLM)"
                    details.append(f"LLM: Robô ({justificativa})")
                else:
                    result["nova_classificacao"] = "INCERTO (LLM)"
                    details.append(f"LLM: Indeciso ({justificativa})")
            else:
                result["nova_classificacao"] = "INCERTO (SEM LLM)"
                details.append("Score Incerto e LLM indisponível")

        result["motivo"] = ", ".join(details)

    except Exception as e:
        logging.error(f"Erro ao analisar arquivo {file_path}: {e}")
        traceback.print_exc()
        result["motivo"] = f"Erro: {str(e)}"
        result["nova_classificacao"] = "ERRO"
    finally:
        # Limpeza do arquivo temporário se houver
        if is_temp and os.path.exists(path_to_analyze):
            try:
                os.unlink(path_to_analyze)
            except Exception as e:
                logging.warning(f"Erro ao remover temp: {e}")

    return result

def detect_early_beep(audio_path, duration_limit=2.5):
    """
    Detecta e CLASSIFICA o tipo de beep inicial do áudio.

    Distingue fisicamente dois tipos:

    1. BEEP DE CAIXA POSTAL / URA (máquina):
       - Tom puro ACIMA de 480 Hz com duração sustentada >= 0.3s
       - Seguido de silêncio ou nova mensagem gravada
       - Indica que a linha foi atendida por sistema automatizado

    2. BEEP DE GRAVAÇÃO PABX (falso positivo):
       - Frequência na faixa 380–470 Hz (toque de discagem ou Lá musical 440 Hz)
       - Tom curto (< 0.2s) seguido imediatamente de fala
       - Indica apenas o sinal de início de gravação do ramal

    CORREÇÃO v4.5 (2026-04-29): Frequências 380–470 Hz (425 Hz BR/Europa, 440 Hz Lá
    musical) são beeps de gravação PABX, não de caixa postal. Eram fonte de falso
    positivo de "ATENDIMENTO DE MÁQUINA" em ligações humanas.

    Retorna:
        (is_voicemail_beep: bool, beep_type: str, peak_freq: float)
        beep_type: "VOICEMAIL", "PABX_RECORDER", "NONE"
    """
    try:
        y, sr = librosa.load(audio_path, duration=duration_limit, sr=16000)
        if len(y) == 0:
            return False, "NONE", 0.0

        # ─── 1. Verifica energia mínima (ignora silêncio total) ────────────────
        rms_global = np.sqrt(np.mean(y**2))
        if rms_global < 0.01:
            return False, "NONE", 0.0

        # ─── 2. FFT global: detecta se existe tom puro dominante ──────────────
        fourier    = np.abs(np.fft.rfft(y))
        freqs      = np.fft.rfftfreq(len(y), d=1.0/sr)

        # Faixa de beep telefônico: 300-3400 Hz (banda passante PSTN)
        band_mask  = (freqs >= 300) & (freqs <= 3400)
        if not np.any(band_mask):
            return False, "NONE", 0.0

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
        if 380 <= peak_freq <= 470:
            logging.info(
                f"   ℹ️  Beep PABX GRAVADOR ignorado (forensic): {peak_freq:.0f}Hz na faixa "
                f"de toque/discagem (380–470Hz) — não é caixa postal"
            )
            return False, "PABX_RECORDER", peak_freq

        # Tom puro: pico deve ser pelo menos 60x acima da média da banda
        is_pure_tone = (peak_val > mean_val * 60) and (peak_val > 5.0)

        if not is_pure_tone:
            return False, "NONE", 0.0

        # ─── 3. Mede DURAÇÃO do tom puro via energia por janela ───────────────
        hop      = int(0.01 * sr)   # janelas de 10ms
        win_size = int(0.02 * sr)   # 20ms por janela

        # Filtra o sinal só na frequência do pico (±50 Hz) para isolar o tom
        from scipy.signal import butter, sosfilt
        low  = max(100, peak_freq - 80)
        high = min(sr / 2 - 1, peak_freq + 80)
        sos  = butter(4, [low, high], btype='band', fs=sr, output='sos')
        y_filtered = sosfilt(sos, y)

        tone_active_frames = []
        for i in range(0, len(y_filtered) - win_size, hop):
            frame   = y_filtered[i: i + win_size]
            frame_e = np.sqrt(np.mean(frame**2))
            is_tone_active = frame_e > (rms_global * 0.3)
            tone_active_frames.append(is_tone_active)

        # Encontra sequência contínua de frames com tom ativo
        tone_duration_s = 0.0
        max_run = 0
        current_run = 0
        for active in tone_active_frames:
            if active:
                current_run += 1
                max_run = max(max_run, current_run)
            else:
                current_run = 0
        tone_duration_s = max_run * 0.01  # cada frame = 10ms

        logging.info(
            f"🔔 Tom puro detectado: {peak_freq:.0f}Hz, "
            f"duração contínua: {tone_duration_s:.3f}s"
        )

        # ─── 4. Mede SILÊNCIO após o fim do beep ──────────────────────────────
        # Identifica quando o tom encerra e mede energia dos próximos 0.3s
        tone_end_frame = None
        in_tone = False
        for i, active in enumerate(tone_active_frames):
            if active and not in_tone:
                in_tone = True
            elif not active and in_tone:
                tone_end_frame = i
                break

        silence_after_beep = False
        if tone_end_frame is not None:
            start_sample = tone_end_frame * hop + win_size
            end_sample   = start_sample + int(0.35 * sr)
            if start_sample < len(y):
                end_sample_actual = min(end_sample, len(y))
                post_beep_segment = y[start_sample:end_sample_actual]
                post_beep_rms = np.sqrt(np.mean(post_beep_segment**2))
                # Silêncio após beep = energia cai para < 15% do global
                silence_after_beep = post_beep_rms < (rms_global * 0.15)
                logging.info(
                    f"   Energia pós-beep: {post_beep_rms:.4f} "
                    f"(global={rms_global:.4f}) → "
                    f"Silêncio={silence_after_beep}"
                )
            else:
                silence_after_beep = True
                logging.info("   Energia pós-beep: N/A (Fim do áudio) → Silêncio=True")

        # ─── 5. CLASSIFICAÇÃO: Usando duração + silêncio após ─────────────────
        #
        # BEEP DE CAIXA POSTAL / URA:
        #   Tom sustentado >= 0.28s (longo) OU
        #   Tom curto mas seguido de silêncio (URA aguardando DTMF)
        #
        # BEEP DE GRAVAÇÃO PABX:
        #   Tom muito curto (< 0.18s) seguido de fala imediata (sem silêncio)
        #
        is_voicemail_beep = False
        beep_type = "NONE"

        if tone_duration_s >= 0.28:
            # Tom longo → caixa postal ou URA aguardando mensagem
            is_voicemail_beep = True
            beep_type = "VOICEMAIL"
            logging.info(f"   ✅ Classificado como BEEP DE CAIXA POSTAL (tom longo: {tone_duration_s:.3f}s)")

        elif tone_duration_s >= 0.08 and silence_after_beep:
            # Tom médio-curto seguido de silêncio → URA aguardando entrada
            is_voicemail_beep = True
            beep_type = "VOICEMAIL"
            logging.info(f"   ✅ Classificado como BEEP DE URA/CAIXA POSTAL (tom curto + silêncio pós)")

        elif tone_duration_s > 0.0:
            if silence_after_beep:
                is_voicemail_beep = True
                beep_type = "VOICEMAIL"
                logging.info(f"   ✅ Classificado como BEEP DE URA/CAIXA (tom muito curto={tone_duration_s:.3f}s + silêncio pós)")
            else:
                # Tom detectado mas curto e seguido de fala → gravador PABX
                beep_type = "PABX_RECORDER"
                logging.info(f"   ℹ️  Classificado como BEEP DE GRAVAÇÃO PABX (curto={tone_duration_s:.3f}s, sem silêncio pós) → IGNORADO")

        return is_voicemail_beep, beep_type, peak_freq

    except Exception as e:
        logging.warning(f"Falha ao detectar beep inicial em {audio_path}: {e}")

    return False, "NONE", 0.0



def analyze_spectral_features(audio_path, duration_limit=10):
    """
    Extrai características espectrais (físicas) do áudio para detectar sinais de síntese.
    Analisa apenas os primeiros segundos para performance.
    Inclui auto-healing para arquivos ADPCM que librosa não consegue ler diretamente.
    """
    try:
        y, sr = librosa.load(audio_path, duration=duration_limit)
    except Exception as e_load:
        # Auto-healing: tenta converter ADPCM/GSM via ffmpeg usando PIPES (In-Memory)
        # Evita I/O de disco para alta performance
        logging.warning(f"⚠️ librosa falhou em {os.path.basename(audio_path)} ({e_load}). Tentando converter via ffmpeg (Pipe)...")
        try:
            import subprocess
            import io
            
            # Comanda FFmpeg para sair em WAV (s16le) no stdout
            cmd = [
                "ffmpeg", "-y", "-i", audio_path,
                "-ar", "16000", "-ac", "1", "-f", "wav", "-"
            ]
            
            # Executa e captura stdout (memória)
            # stderr=subprocess.PIPE para não poluir log, mas checar erro
            process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            stdout_data, stderr_data = process.communicate()
            
            if process.returncode != 0:
                raise Exception(f"FFmpeg exit code {process.returncode}")
                
            # Carrega do buffer de memória
            # librosa.load aceita file-like object
            y, sr = librosa.load(io.BytesIO(stdout_data), duration=duration_limit)
            
            logging.info(f"✅ Conversão de resgate (Pipe) bem sucedida")
        except Exception as e_conv:
            logging.warning(f"Erro na conversão de resgate espectral: {e_conv}")
            return None
    
    try:
        # 0. Checagem de áudio vazio
        if len(y) == 0:
            return None
        # 1. Spectral Rolloff (Corte de frequências)
        # Codecs telefônicos e audio sintético tendem a ter corte abrupto
        rolloff = librosa.feature.spectral_rolloff(y=y, sr=sr, roll_percent=0.85)
        rolloff_mean = np.mean(rolloff)
        rolloff_std = np.std(rolloff)
        
        # 2. Spectral Flatness (Ruído vs Tonalidade)
        # Ruído branco/rosa (comum em fundo de call center) tem flatness alto
        # Voz humana tem flatness baixo (harmônicos)
        flatness = librosa.feature.spectral_flatness(y=y)
        flatness_mean = np.mean(flatness)
        
        # 3. Spectral Centroid (Brilho/Timbre)
        # Voz robótica tende a ter menos variância no timbre que humana
        centroid = librosa.feature.spectral_centroid(y=y, sr=sr)
        centroid_mean = np.mean(centroid)
        centroid_std = np.std(centroid)
        
        # 4. Zero Crossing Rate (ZCR)
        # Fricativas/Sussurros tem ZCR alto/instável vs URA limpa com SNR alto
        zcr = librosa.feature.zero_crossing_rate(y=y)
        zcr_mean = np.mean(zcr)
        zcr_std = np.std(zcr)
        
        return {
            "rolloff_mean": float(rolloff_mean),
            "rolloff_std": float(rolloff_std),
            "flatness_mean": float(flatness_mean),
            "centroid_mean": float(centroid_mean),
            "centroid_std": float(centroid_std),
            "zcr_mean": float(zcr_mean),
            "zcr_std": float(zcr_std),
            "duration": float(len(y) / sr)
        }
        
    except Exception as e:
        logging.warning(f"Erro na análise espectral de {audio_path}: {e}")
        return None

def forensic_llm_check(classifier, transcricao, score, details, spectral, num_speakers, overlap_ratio):
    """
    DUPLA CHECAGEM LLM (Etapa F - Tira-Teima Forense)
    Envia TODAS as evidências coletadas para o LLM decidir nos casos INCERTOS.
    Só é chamada quando o Score Sintético fica na "zona cinza".
    """
    try:
        # Monta o dossiê forense para o LLM com BENCHMARKS explicados
        spectral_info = "Não disponível"
        if spectral:
            spectral_info = (
                f"Rolloff Médio: {spectral['rolloff_mean']:.0f}Hz (Benchmark Robô: < 2000Hz) | "
                f"Centroid STD: {spectral['centroid_std']:.0f} (Benchmark Robô: < 600) | "
                f"Flatness: {spectral['flatness_mean']:.4f}"
            )

        prompt = f"""Você é um perito forense em áudio de telecomunicações, especializado em distinguir Humanos de Máquinas.

RECEBEU O SEGUINTE DOSSIÊ DE ANÁLISE AUTOMATIZADA:

📝 TRANSCRIÇÃO: "{transcricao[:600] if transcricao else "(Sem transcrição/Áudio Mixado)"}"

📊 EVIDÊNCIAS TÉCNICAS:
- Falantes detectados: {num_speakers}
- Taxa de sobreposição (overlap): {overlap_ratio:.2%}
- Score Sintético parcial: {score:.2f} (positivo = robô, negativo = humano)
- Análise Espectral: {spectral_info}
- Sinais detectados: {', '.join(details) if details else 'Nenhum sinal forte'}

⚖️ SUA TAREFA:
O sistema automatizado está em dúvida. Use as seguintes HEURÍSTICAS PRIORITÁRIAS:

1. PADRÃO "COLISÃO DE MÁQUINAS / URA VS URA" (Robô):
   - Overlap ALTO (>25%) + Sinais Espectrais de Robô (Baixo Rolloff ou Baixo Centroid STD).
   - Humanos NÃO conseguem manter overlap constante e ignorar o outro lado por muito tempo. Se o áudio é mecanizado (baixo centroid) e as pessoas falam um em cima do outro, é ROBÔ falando com ROBÔ.

2. PADRÃO "INTERRUPÇÃO HUMANA" (Humano):
   - Overlap BAIXO A MÉDIO (5% a 25%) + Alta Variância Tonal (Centroid STD > 800 - característica de voz orgânica).

3. PRIORIDADE ABSOLUTA:
   - Se os sinais espectrais estão abaixo dos benchmarks de Robô, IGNORE o overlap e classifique como ROBO. O comportamento de overlap em URAs pode mimetizar conversas humanas, mas a FÍSICA do áudio (espectro) não mente.

Determine o veredicto final:
- HUMANO: Se há evidência CLARA de interação humana real com entonação variável.
- ROBO: Se há sinais físicos (espectrais) ou comportamentais de "colisão de sistemas".

Responda APENAS em JSON válido:
{{ "veredicto": "HUMANO|ROBO|INCERTO", "confianca": "ALTA|MEDIA|BAIXA", "justificativa": "explicação técnica focada em espectro x overlap" }}"""

        # Tenta Groq primeiro (mais rápido)
        if hasattr(classifier, 'groq_api_key') and classifier.groq_api_key:
            response = classifier.call_groq_fallback(prompt)
            if response:
                veredicto = response.get("veredicto", "INCERTO").upper()
                justificativa = response.get("justificativa", "")
                logging.info(f"🧠 LLM Forense (Groq): {veredicto} - {justificativa}")
                return veredicto, justificativa
        
        # Fallback para Gemini
        if hasattr(classifier, '_call_gemini_with_retry') and classifier.api_key:
            response = classifier._call_gemini_with_retry(prompt)
            text = response.text.replace('```json', '').replace('```', '').strip()
            parsed = json.loads(text)
            veredicto = parsed.get("veredicto", "INCERTO").upper()
            justificativa = parsed.get("justificativa", "")
            logging.info(f"🧠 LLM Forense (Gemini): {veredicto} - {justificativa}")
            return veredicto, justificativa

    except Exception as e:
        logging.warning(f"Erro na dupla checagem LLM: {e}")
    
    return "INCERTO", "LLM indisponível"

def compute_forensic_score(overlap_ratio, turns, spectral, num_speakers, transcricao, is_likely_human_dialogue, has_early_beep=False):
    """
    Calcula o Score Sintético baseando-se em:
    - Comportamento (Overlap/Turnos)
    - Física (Espectral e Beep Auxiliar)
    - Semântica (Keywords)
    - Metadata (Falantes)
    
    Retorna: (score, details_list)
    """
    score = 0.0
    details = []

    # A. Análise de Overlap (Comportamental)
    if overlap_ratio < 0.005 and turns >= 2:
        score += 0.3
        details.append(f"Zero Overlap com {turns} turnos (Sequencial)")
    elif overlap_ratio > 0.30:
        # NOVO: Overlap extremo/caótico é sinal de COLISÃO DE MÁQUINAS (URAs não se ouvem)
        score += 0.7 # Aumentado (era 0.6)
        details.append(f"Caos de Overlap ({overlap_ratio:.1%}) - Suspeita de Colisão de URAs")
    elif overlap_ratio > 0.03:
        # Overlap moderado é sinal de INTERRUPÇÃO HUMANA (Peso reduzido para não confundir com ruído de URA)
        score -= 0.15
        details.append(f"Overlap {overlap_ratio:.1%} (Interrupção Humana)")

    # B.0 Beep Veto Adicional (Física Tonal Inicial)
    # ── DUPLA VERIFICAÇÃO FÍSICA ──────────────────────────────────────────────
    # O beep sozinho NÃO pode ser veto absoluto quando a diarização
    # confirma que havia diálogo humano real no áudio.
    # Física > Ton: 2 falantes com troca de turno é evidencia irrefutável de humano.
    # ────────────────────────────────────────────────────────────────────────────
    if has_early_beep:
        dialogo_confirmado = is_likely_human_dialogue or (num_speakers >= 2 and turns >= 2)
        if dialogo_confirmado:
            # Beep detectado MAS diarização confirma 2+ falantes com turnos
            # → beep provavelmente é do sistema de gravação PABX/Stoco, não caixa postal
            # → peso drasticamente reduzido; diarização tem autoridade
            score += 0.15
            details.append(f"Beep inicial + Diálogo Confirmado ({num_speakers} falantes, {turns} turnos) → peso reduzido (possível beep de gravação)")
        elif num_speakers == 1 and turns <= 1:
            # 1 falante, sem troca de turno + beep = monólogo pós-beep = caixa postal
            score += 1.0
            details.append("VETO SINTÉTICO ABSOLUTO (Beep + Monólogo = Caixa Postal/URA)")
        else:
            # Diarização inconclusiva → peso moderado, não veto absoluto
            score += 0.45
            details.append(f"Beep inicial + Diarização inconclusiva ({num_speakers} falantes) → peso moderado")

    # B. Análise Espectral (Física)
    if spectral:
        # VETO HARD: Se a variância tonal é extremamente baixa, é ROBÔ sem dúvida
        if spectral["centroid_std"] < 250:
            score += 1.0 # VETO ROBÔ
            details.append("VETO: Variância Tonal Extremamente Baixa (Padrão 100% Robótica)")
        elif spectral["centroid_std"] < 550: 
            score += 0.5 
            details.append("Baixa Variação Tonal (Sintético)")
        elif spectral["centroid_std"] > 1100:
            score -= 0.5 # Aumentado (era 0.4)
            details.append("Alta Variação Tonal (Humano)")
        
        # ROLLOFF: REMOVIDO (v4.4) — Falso positivo arquitetural confirmado.
        # Codecs G.711/G.729/GSM operam naturalmente com rolloff 1600-3000Hz.
        # A regra penalizava chamadas humanas reais e ignorava TTS moderno (rolloff > 3.8kHz).
        # Substituição futura: MFCC temporal variance + F0 jitter (Fase 3 do roadmap).

        if spectral["flatness_mean"] > 0.3:
            score += 0.15
            details.append("Alta Planicidade Espectral")

    # C. Contagem de Falantes
    if num_speakers == 0:
        score += 0.3 
        details.append("Nenhum Falante Detectado")
    elif num_speakers == 1:
        # Monólogo em chamada curta é MUITO suspeito de URA/TTS
        s_weight = 0.4 if spectral and spectral.get("duration", 10) < 8.0 else 0.1
        score += s_weight
        details.append(f"Monólogo (1 falante) - Suspeita Alta em áudio curto: +{s_weight}")

    # D. Palavras-chave (Calculado antes para influenciar Veto)
    # CORREÇÃO v4.5: "atendimento" foi removido da lista de URA para não punir operadores de cobrança.
    keywords_robo = ["menu", "tecla", "opção", "pressione", "disque", "exclusivos para você", "mutirão de ofertas"]
    keywords_humano = [
        "alô", "quem fala", "tá me ouvindo", "oi bom dia", "senhor", "querendo",
        "veículo", "quitar", "cpf", "pagar", "boleto",
        "gravado e monitorado", "atendimento é gravado", "ligação está sendo gravada",
        "eu sou a", "eu sou o", "meu nome é"
    ]
    
    texto_lower = transcricao.lower() if transcricao else ""
    has_human_keywords = False
    
    if any(kw in texto_lower for kw in keywords_robo):
        score += 0.5 
        details.append("Keyword URA")
    
    if any(kw in texto_lower for kw in keywords_humano):
        # Se também tiver Keyword URA, o peso humano é neutralizado
        h_weight = 0.1 if "Keyword URA" in details else 0.4
        score -= h_weight
        details.append("Keyword Humana")
        has_human_keywords = True

    # E. Pyannote Fusion
    if is_likely_human_dialogue:
        # Se houver VETO spectral, ignora Pyannote completamente
        # SMART VETO CANCELLATION: Se tiver keywords humanas claras, IGNORA o veto spectral suave ("Baixa Variação")
        # Mas mantém respeito ao VETO HARD (Extremamente Baixa)
        veto_active = any("VETO" in d for d in details)
        soft_veto_active = any("Baixa Variação Tonal" in d for d in details)
        
        if veto_active:
             score += 0.2
             details.append("Diarização neutralizada por VETO espectral robótico")
        elif soft_veto_active and not has_human_keywords:
             score += 0.2
             details.append("Diarização neutralizada por baixa variação tonal")
        elif overlap_ratio > 0.25:
             score -= 0.1 
             details.append("Pyannote: Diálogo Humano Provável (Debilitado por Overlap)")
        else:
            score -= 0.3
            details.append("Pyannote: Diálogo Humano Provável")

    return round(score, 2), details
