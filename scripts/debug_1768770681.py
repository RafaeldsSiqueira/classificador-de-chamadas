import os
import sys
# Add src to path to import classifier
sys.path.append(os.path.join(os.path.dirname(__file__), '../src'))
from classifier import CallClassifier

# Path to problematic file
FILE_PATH = "/home/rafael/meu_classificador/relatorios/arquivos_classificados_20260207_132627/LIGAÇÃO MUDA/1768743105.139993.WAV"

def test_config(name, vad_filter, no_speech_thresh, beam_size):
    print(f"\n--- Testing Config: {name} ---")
    print(f"Params: vad_filter={vad_filter}, no_speech={no_speech_thresh}, beam={beam_size}")
    
    classifier = CallClassifier(device="cpu")
    
    segments, _ = classifier.model.transcribe(
        FILE_PATH, 
        language="pt",
        task="transcribe",
        beam_size=beam_size,
        temperature=0.0,
        condition_on_previous_text=False,
        no_speech_threshold=no_speech_thresh,
        compression_ratio_threshold=2.4,
        log_prob_threshold=-1.0,
        vad_filter=vad_filter,
        vad_parameters=dict(min_silence_duration_ms=500) if vad_filter else None
    )
    
    full_text = " ".join([seg.text for seg in segments]).strip()
    print(f"RESULT: '{full_text}'")
    
    is_hallucination = classifier.is_hallucination(full_text)
    print(f"Is Hallucination? {is_hallucination}")

if __name__ == "__main__":
    if not os.path.exists(FILE_PATH):
        print(f"File not found: {FILE_PATH}")
        sys.exit(1)

    # Config 1: Current (VAD=True, Thresh=0.95, Beam=10)
    test_config("Current", True, 0.95, 10)
    
    # Config 2: No VAD (VAD=False, Thresh=0.95, Beam=10)
    test_config("No VAD", False, 0.95, 10)
    
    # Config 3: Old/Strict (VAD=True, Thresh=0.6, Beam=10)
    test_config("Strict Thresh", True, 0.6, 10)
    
    # Config 4: Low Beam (VAD=True, Thresh=0.95, Beam=5)
    test_config("Beam 5", True, 0.95, 5)

    # Config 5: No VAD + Strict (VAD=False, Thresh=0.6, Beam=10)
    test_config("No VAD + Strict", False, 0.6, 10)
