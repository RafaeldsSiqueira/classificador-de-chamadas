
import os
from classifier import CallClassifier

def debug_transcription():
    failed_files = [
        "gravações tratadas para comparativo/thd_-_ligação_muda/1761909793.47494721.WAV",
        "gravações tratadas para comparativo/thd_-_ligação_muda/1761944977.47676103.WAV",
        "gravações tratadas para comparativo/thd_-_ligação_muda/1761943603.47669083.WAV",
        "gravações tratadas para comparativo/thd_-_ligação_muda/1761863041.47475918.WAV",
        "gravações tratadas para comparativo/thd_-_ligação_muda/1761947662.47694036.WAV",
        "gravações tratadas para comparativo/thd_-_ligação_muda/1761947260.47691525.WAV",
        "gravações tratadas para comparativo/thd_-_ligação_muda/1761938129.47633051.WAV"
    ]
    
    classifier = CallClassifier()
    
    print(f"{'Arquivo'.ljust(40)} | {'Beep?'.ljust(6)} | {'Transcrição (Raw)'}")
    print("-" * 100)
    
    for relative_path in failed_files:
        full_path = os.path.abspath(relative_path)
        fname = os.path.basename(full_path)
        
        # Bypass classify() to check internal states
        y, sr = classifier.load_audio(full_path)
        if y is None: continue
        
        is_beep, beep_freq, beep_dur = classifier.detect_beep(y, sr)
        text = classifier.transcribe(full_path)
        
        print(f"{fname[:38].ljust(40)} | {str(is_beep).ljust(6)} | '{text}'")

if __name__ == "__main__":
    debug_transcription()
