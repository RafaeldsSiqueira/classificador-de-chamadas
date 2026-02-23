import os
import sys
import librosa
import numpy as np

# Add src to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))
from src.classifier_llm import SmartCallClassifier

def auditar_arquivo(file_path):
    print(f"🎧 Auditando Arquivo: {file_path}")
    
    if not os.path.exists(file_path):
        print("❌ Arquivo não encontrado!")
        return

    # 1. Transcrição (O que a IA "Escutou")
    try:
        classifier = SmartCallClassifier(device="cpu", use_groq_first=False)
        print("📝 Transcrevendo (Whisper)...")
        texto = classifier.transcribe(file_path)
        print(f"\n💬 TRANSCRICÃO COMPLET:\n'{texto}'\n")
    except Exception as e:
        print(f"❌ Erro na transcrição: {e}")

    # 2. Física (O que a IA "Sentiu")
    try:
        y, sr = librosa.load(file_path, duration=10)
        
        centroid = librosa.feature.spectral_centroid(y=y, sr=sr)
        centroid_std = np.std(centroid)
        
        rolloff = librosa.feature.spectral_rolloff(y=y, sr=sr)
        rolloff_mean = np.mean(rolloff)
        
        print("📊 DADOS ESPECTRAIS (Física):")
        print(f"   - Variação Tonal (Centroid STD): {centroid_std:.2f} (Humano > 800 | Robô < 600)")
        print(f"   - Rolloff Médio: {rolloff_mean:.2f} Hz (Humano > 2000 | Robô < 1800)")
        
        # Veredicto da Física
        if centroid_std < 600 or rolloff_mean < 1800:
            print("   👉 CONCLUSÃO FÍSICA: Sinais Claros de MÁQUINA 🤖")
        else:
            print("   👉 CONCLUSÃO FÍSICA: Sinais Orgânicos (Humano) 👤")
            
    except Exception as e:
        print(f"❌ Erro na análise física: {e}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python auditar_arquivo.py <caminho_arquivo>")
    else:
        auditar_arquivo(sys.argv[1])
