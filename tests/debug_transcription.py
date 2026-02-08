import sys
import os
from faster_whisper import WhisperModel

def test_transcription():
    model = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")
    audio_path = "/home/rafael/meu_classificador/Audio de atendimento de padrão conhecido/padrao129/60002_016991029722_2025_11_6_10_39_33_246363894.WAV"
    
    print(f"checking file: {audio_path}")
    
    # 1. Standard (Portuguese)
    segments, _ = model.transcribe(audio_path, language="pt", beam_size=5)
    text_pt = " ".join([s.text for s in segments]).strip()
    print(f"\nRAW PT: '{text_pt}'")
    
    # 2. English (maybe it's detected as English?)
    segments_en, _ = model.transcribe(audio_path, language=None, beam_size=5) # Auto detect
    text_auto = " ".join([s.text for s in segments_en]).strip()
    print(f"RAW AUTO: '{text_auto}'")

if __name__ == "__main__":
    test_transcription()
