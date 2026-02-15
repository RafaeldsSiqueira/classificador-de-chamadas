import os
import logging
import json
import librosa
import numpy as np

def analyze_spectral_features(audio_path, duration_limit=10):
    """
    Extrai características espectrais (físicas) do áudio para detectar sinais de síntese.
    Analisa apenas os primeiros segundos para performance.
    Inclui auto-healing para arquivos ADPCM que librosa não consegue ler diretamente.
    """
    try:
        y, sr = librosa.load(audio_path, duration=duration_limit)
    except Exception as e_load:
        # Auto-healing: tenta converter ADPCM/GSM via ffmpeg
        logging.warning(f"⚠️ librosa falhou em {os.path.basename(audio_path)} ({e_load}). Tentando converter via ffmpeg...")
        try:
            import subprocess
            import tempfile
            tmp_file = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
            tmp_path = tmp_file.name
            tmp_file.close()
            
            subprocess.run([
                "ffmpeg", "-y", "-i", audio_path,
                "-ar", "16000", "-ac", "1", "-acodec", "pcm_s16le",
                tmp_path
            ], capture_output=True, check=True)
            
            y, sr = librosa.load(tmp_path, duration=duration_limit)
            os.unlink(tmp_path)
            logging.info(f"✅ Conversão de resgate bem sucedida para análise espectral")
        except Exception as e_conv:
            logging.warning(f"Erro na conversão de resgate espectral: {e_conv}")
            return None
    
    try:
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
        
        return {
            "rolloff_mean": float(rolloff_mean),
            "rolloff_std": float(rolloff_std),
            "flatness_mean": float(flatness_mean),
            "centroid_mean": float(centroid_mean),
            "centroid_std": float(centroid_std),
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
        # Monta o dossiê forense para o LLM
        spectral_info = "Não disponível"
        if spectral:
            spectral_info = (
                f"Rolloff Médio: {spectral['rolloff_mean']:.0f}Hz | "
                f"Centroid STD: {spectral['centroid_std']:.0f} | "
                f"Flatness: {spectral['flatness_mean']:.4f}"
            )

        prompt = f"""Você é um perito forense em áudio de telecomunicações.

RECEBEU O SEGUINTE DOSSIÊ DE ANÁLISE AUTOMATIZADA:

📝 TRANSCRIÇÃO: "{transcricao[:500]}"

📊 EVIDÊNCIAS COLETADAS:
- Falantes detectados: {num_speakers}
- Taxa de sobreposição (overlap): {overlap_ratio:.2%}
- Score Sintético parcial: {score:.2f} (positivo = robô, negativo = humano)
- Análise Espectral: {spectral_info}
- Sinais detectados: {', '.join(details) if details else 'Nenhum sinal forte'}

⚖️ SUA TAREFA:
O sistema automatizado ficou INDECISO. Baseado em TODAS as evidências acima, determine:

1. HUMANO - Se há evidência suficiente de interação humana real
2. ROBO - Se há evidência suficiente de áudio sintético/URA/gravação
3. INCERTO - Se realmente não há como decidir

Responda APENAS em JSON válido:
{{ "veredicto": "HUMANO|ROBO|INCERTO", "confianca": "ALTA|MEDIA|BAIXA", "justificativa": "explicação curta" }}"""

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

def compute_forensic_score(overlap_ratio, turns, spectral, num_speakers, transcricao, is_likely_human_dialogue):
    """
    Calcula o Score Sintético baseando-se em:
    - Comportamento (Overlap/Turnos)
    - Física (Espectral)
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
    elif overlap_ratio > 0.03:
        score -= 0.4
        details.append(f"Overlap {overlap_ratio:.1%} (Interrupção Humana)")

    # B. Análise Espectral (Física)
    if spectral:
        if spectral["centroid_std"] < 500: 
            score += 0.2
            details.append("Baixa Variação Tonal (Sintético)")
        elif spectral["centroid_std"] > 1200:
            score -= 0.2
            details.append("Alta Variação Tonal (Humano)")
        
        if spectral["rolloff_mean"] < 1500:
            score += 0.15
            details.append("Rolloff Baixo (Codec/Sintético)")

        if spectral["flatness_mean"] > 0.3:
            score += 0.1
            details.append("Alta Planicidade Espectral")

    # C. Contagem de Falantes
    if num_speakers == 0:
        score += 0.2
        details.append("Nenhum Falante Detectado")
    elif num_speakers == 1:
        score += 0.1
        details.append("Monólogo (1 falante)")

    # D. Palavras-chave
    keywords_robo = ["atendimento", "menu", "tecla", "opção", "pressione", "disque"]
    keywords_humano = ["alô", "quem fala", "tá me ouvindo", "oi bom dia"]
    
    texto_lower = transcricao.lower()
    if any(kw in texto_lower for kw in keywords_robo):
        score += 0.25
        details.append("Keyword URA")
    if any(kw in texto_lower for kw in keywords_humano):
        score -= 0.2
        details.append("Keyword Humana")

    # E. Pyannote Fusion
    if is_likely_human_dialogue:
        score -= 0.3
        details.append("Pyannote: Diálogo Humano Provável")

    return round(score, 2), details
