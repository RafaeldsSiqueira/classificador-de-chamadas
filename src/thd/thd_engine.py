import time
import os
import numpy as np
import scipy.signal
import librosa
from pydantic import BaseModel, Field
from typing import Literal, Tuple, Dict, Any

# Inicialização global da Sessão ONNX para o SileroVAD (Camada 3)
try:
    import onnxruntime as ort
    # Verifica caminhos possíveis (se via fastAPI/src ou raiz scripts/)
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    onnx_path_1 = os.path.join(base_dir, "model", "silero_vad.onnx")
    onnx_path_2 = "/app/model/silero_vad.onnx"
    
    sess_options = ort.SessionOptions()
    sess_options.intra_op_num_threads = 1
    sess_options.inter_op_num_threads = 1
    
    if os.path.exists(onnx_path_2):
        VAD_SESSION = ort.InferenceSession(onnx_path_2, sess_options=sess_options, providers=["CPUExecutionProvider"])
    elif os.path.exists(onnx_path_1):
        VAD_SESSION = ort.InferenceSession(onnx_path_1, sess_options=sess_options, providers=["CPUExecutionProvider"])
    else:
        print(f"❌ MODEL NOT FOUND! Checked {onnx_path_2} and {onnx_path_1}")
        # Permite iniciar na ausência do modelo com fallback silencioso para STUB de 500ms
        VAD_SESSION = None
except Exception as e:
    print(f"⚠️ [WARNING] Falha ao injetar SileroVAD ONNX Lite: {e}")
    VAD_SESSION = None

# --- Validation Framework (Pydantic V2) --- 
class THDMetrics(BaseModel):
    rms: float
    goertzel_snr: float
    onset_ms: float
    flatness_mean: float  # Renomeado devido à Telemetria Empírica
    centroid_std: float
    zcr_std: float

class THDResult(BaseModel):
    classification: Literal['HUMANO', 'MAQUINA', 'MUDA']
    score: float = Field(le=4.0, ge=0.0)
    confidence: float = Field(le=1.0, ge=0.0)
    latency_ms: int
    metrics: THDMetrics

# --- Ultra-Low Latency Pure Acoustic Layers ---

def layer_1_detect_silence(audio_buffer: np.ndarray) -> Tuple[bool, float]:
    """
    Silence detection. Execution < 8ms.
    RMS < 0.005 triggers Early Exit -> 'MUDA'.
    """
    if audio_buffer.size == 0:
        return True, 0.0
    
    # O(N) fully vectorized square and mean
    rms = np.sqrt(np.mean(np.square(audio_buffer)))
    is_silence = rms < 0.005
    return bool(is_silence), float(rms)


def layer_2_detect_beep(audio_buffer: np.ndarray, sr: int) -> Tuple[bool, float]:
    """
    Beep detection using Goertzel Algorithm (O(K*N)).

    Target frequencies atualizadas para Totalip AMD (2026-04-29):
      - 720 Hz  : Freq. principal Totalip
      - 1320 Hz : Freq. secundária Totalip
      - 1400 Hz : Freq. secundária Totalip
      - 880 Hz  : Frequência genérica de fallback (outros discadores)
      - 1000 Hz : Frequência genérica de fallback (outros discadores)

    REMOVIDAS: 440 Hz (causa falso positivo — toque PABX/Lá musical)
               1270 Hz (não documentada)
    """
    if audio_buffer.size < 2:
        return False, 0.0

    # Frequências Totalip AMD (720, 1320, 1400 Hz) + fallback genérico (880, 1000 Hz)
    target_freqs = [720.0, 880.0, 1000.0, 1320.0, 1400.0]
    n = len(audio_buffer)
    
    noise_floor = np.mean(np.abs(audio_buffer)) + 1e-6
    max_snr = 0.0
    
    for freq in target_freqs:
        k = int(0.5 + (n * freq / sr))
        omega = (2.0 * np.pi * k) / n
        cosine = np.cos(omega)
        
        b = [1.0]
        a = [1.0, -2.0 * cosine, 1.0]
        
        q = scipy.signal.lfilter(b, a, audio_buffer)
        
        q1 = q[-1]
        q2 = q[-2]
        
        mag = np.sqrt(q1**2 + q2**2 - q1 * q2 * 2.0 * cosine)
        
        avg_amp = mag / n
        snr = avg_amp / noise_floor
        
        if snr > max_snr:
            max_snr = snr

    is_beep = max_snr > 15.0
    return bool(is_beep), float(max_snr)


def layer_3_onset_detection(audio_buffer: np.ndarray, sr: int) -> float:
    """
    Voice Onset Time (VOT) via SileroVAD Lite (ONNX CPU).
    Fatiamento estrito de 32ms (256 samples a 8kHz).
    """
    if VAD_SESSION is None:
        return 500.0 # Stub default
        
    # SileroVAD V5 ONNX behaves significantly better at 16000Hz natively
    if sr != 16000:
        import librosa
        audio_buffer = librosa.resample(y=audio_buffer, orig_sr=sr, target_sr=16000)
        sr = 16000
        
    chunk_size = int(sr * 0.032) # 512 para 16kHz
    
    # Tensores de estado (Suporta Silero V4 ou V5)
    state = np.zeros((2, 1, 128), dtype=np.float32)
    h = np.zeros((2, 1, 64), dtype=np.float32)
    c = np.zeros((2, 1, 64), dtype=np.float32)
    sr_tensor = np.array(sr, dtype=np.int64)
    
    # Obter os nomes exatos de inputs da rede instanciada
    inputs = {i.name: i for i in VAD_SESSION.get_inputs()}
    
    for i in range(0, len(audio_buffer), chunk_size):
        chunk = audio_buffer[i:i+chunk_size]
        if len(chunk) < chunk_size:
            break # Descarta último pedaço incompleto
            
        chunk_tensor = np.expand_dims(chunk, axis=0).astype(np.float32)
        
        # Mapeamento robusto de inputs Silero V4 ou V5
        ort_inputs = {}
        for name in inputs.keys():
            if name == 'input': ort_inputs[name] = chunk_tensor
            elif name == 'sr':  ort_inputs[name] = sr_tensor
            elif name == 'state': ort_inputs[name] = state
            elif name == 'h':   ort_inputs[name] = h
            elif name == 'c':   ort_inputs[name] = c

        try:
            ort_outs = VAD_SESSION.run(None, ort_inputs)
            out = ort_outs[0]
            
            # Atualizar estados (V5 usa single 'state', V4 usa 'h' e 'c')
            if 'state' in inputs and len(ort_outs) >= 2:
                state = ort_outs[1]
            elif 'h' in inputs and len(ort_outs) >= 3:
                h = ort_outs[1]
                c = ort_outs[2]

            # Extração robusta da probabilidade independente do shape do Output
            prob = float(np.array(out).flatten()[0])
            
            # Se a probabilidade for maior que 0.5, temos Onset! Record time e Return
            if prob > 0.5:
                return float(i * 1000 / sr)
        except Exception as e:
            print(f"VAD Error: {e}")
            # Fallback seguro que não falha o container
            return 500.0
            
    # Se VAD chegou ao fim e não achou probabilidade acima de 0.5
    return 2500.0 


def layer_4_spectral_features(audio_buffer: np.ndarray, sr: int) -> Tuple[float, float, float]:
    """
    Cached STFT logic using Librosa.
    Extrai: Flatness (Mean), Centroid (Std), ZCR (Std)
    """
    n_fft = 512
    if len(audio_buffer) < n_fft:
        pad_width = n_fft - len(audio_buffer)
        audio_buffer = np.pad(audio_buffer, (0, pad_width), mode='constant')

    # Centroid extraction
    centroids = librosa.feature.spectral_centroid(y=audio_buffer, sr=sr, n_fft=n_fft, hop_length=n_fft//2)[0]
    centroid_std = float(np.std(centroids))
    
    # Flatness (Achatamento - Wiener Entropy) -> Mean via Telemetria
    flatness = librosa.feature.spectral_flatness(y=audio_buffer, n_fft=n_fft, hop_length=n_fft//2)[0]
    flatness_mean = float(np.mean(flatness))
    
    # Zero Crossing Rate 
    zcr = librosa.feature.zero_crossing_rate(y=audio_buffer, frame_length=n_fft, hop_length=n_fft//2)[0]
    zcr_std = float(np.std(zcr))
    
    return flatness_mean, centroid_std, zcr_std


def layer_5_fast_score(is_beep: bool, goertzel_snr: float, onset_ms: float, 
                       flatness_mean: float, centroid_std: float, zcr_std: float) -> Tuple[float, str, float]:
    """
    Score limits [0.0 to 4.0]. Threshold >= 2.5 is MAQUINA. 
    Lógica Espectral Invertida via Telemetria Empírica.
    """
    score = 0.0
    
    # Layer 2 Impact (Preservado)
    if is_beep or goertzel_snr > 15.0:
        score += 3.0
        
    # Layer 3 Impact (SileroVAD Agressivo)
    if onset_ms < 400.0:
        score += 1.5      # Atendeu e já disparou o áudio -> Comportamento URA clássico
        
    # Layer 4 Impact (Hardcode Invertido Empírico - MAIOR deviação = MAQUINA)
    if centroid_std > 250.0:
        score += 0.5 
        
    if zcr_std > 0.065:
        score += 0.5 
        
    if flatness_mean > 0.035:
        score += 0.5 
        
    score = min(score, 4.0)
    
    if score >= 2.5:
        classification = "MAQUINA"
        confidence = score / 4.0
    else:
        # In Dubio Pro Humano
        classification = "HUMANO"
        confidence = 1.0 - (score / 4.0)
        
    return score, classification, confidence


def classify_realtime(raw_bytes: bytes) -> Dict[str, Any]:
    """
    Main Orchestrator. 
    MUST REMAIN SYNCHRONOUS (`def`) for ThreadPoolExecutor offloading in FastAPI.
    Input: Pure binary Linear PCM, 8000 Hz, Mono, 16-bit integer.
    """
    t0 = time.perf_counter()
    sr = 8000
    
    # O(1) Memory allocation scaling
    # Direct casting from buffer integer bytes to float32
    audio_int16 = np.frombuffer(raw_bytes, dtype=np.int16)
    audio_buffer = audio_int16.astype(np.float32) / 32768.0
    
    # Max Window Strict Limiter (2.5s)
    max_samples = int(2.5 * sr)
    if audio_buffer.size > max_samples:
        audio_buffer = audio_buffer[:max_samples]
        
    # Layer 1
    is_silence, rms_val = layer_1_detect_silence(audio_buffer)
    if is_silence:
        t1 = time.perf_counter()
        latency_ms = int((t1 - t0) * 1000)
        metrics = THDMetrics(
            rms=rms_val, goertzel_snr=0.0, onset_ms=0.0, 
            flatness_mean=0.0, centroid_std=0.0, zcr_std=0.0
        )
        del audio_int16
        del audio_buffer
        
        return THDResult(
            classification="MUDA", 
            score=0.0, confidence=1.0, 
            latency_ms=latency_ms, metrics=metrics
        ).model_dump()
        
    # Layer 2
    is_beep, goertzel_snr = layer_2_detect_beep(audio_buffer, sr)
    
    # Layer 3
    onset_ms = layer_3_onset_detection(audio_buffer, sr)
    
    # Layer 4
    flatness_mean, centroid_std, zcr_std = layer_4_spectral_features(audio_buffer, sr)
    
    # Layer 5
    score, classification, confidence = layer_5_fast_score(
        is_beep, goertzel_snr, onset_ms, flatness_mean, centroid_std, zcr_std
    )
    
    t1 = time.perf_counter()
    latency_ms = int((t1 - t0) * 1000)
    
    metrics = THDMetrics(
        rms=rms_val,
        goertzel_snr=goertzel_snr,
        onset_ms=onset_ms,
        flatness_mean=flatness_mean,
        centroid_std=centroid_std,
        zcr_std=zcr_std
    )
    
    result = THDResult(
        classification=classification,
        score=score,
        confidence=confidence,
        latency_ms=latency_ms,
        metrics=metrics
    )
    
    del audio_int16
    del audio_buffer
    
    return result.model_dump()
