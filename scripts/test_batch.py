import os
import requests
import librosa
import numpy as np
from glob import glob

HUMAN_DIR = "amostras/humano"
MACHINE_DIR = "amostras/maquinas"

def send_file(fp):
    try:
        # Carrega no maximo 2.5s (Tempo de Borda) exato
        y, sr = librosa.load(fp, sr=8000, mono=True, duration=2.5)
        raw_pcm = (y * 32767).astype(np.int16).tobytes()
        
        res = requests.post("http://localhost:8000/v1/thd", data=raw_pcm, headers={"Content-Type": "application/octet-stream"})
        if res.status_code == 200:
            data = res.json()
            return data["classification"], data["score"], data["metrics"]
        return "ERRO", 0, {}
    except Exception as e:
        return "ERRO", 0, {}

human_files = glob(f"{HUMAN_DIR}/*.*")[:20]
machine_files = glob(f"{MACHINE_DIR}/*.*")[:20]

print("="*80)
print(" 🔬 BATCH TEST (IN-DUBIO-PRO-HUMANO) - LIMITES REAIS")
print("="*80)

h_acertos = 0
for f in human_files:
    c, score, metrics = send_file(f)
    print(f"👤 HUMANO | Result: {c:<8} | Score: {score:>4.1f} | RMS: {metrics.get('rms',0):.3f} | OS: {metrics.get('onset_ms',0):>5.0f}ms | File: {os.path.basename(f)}")
    if c == "HUMANO": h_acertos += 1

print("-" * 80)

m_acertos = 0
for f in machine_files:
    c, score, metrics = send_file(f)
    print(f"🤖 MAQUINA| Result: {c:<8} | Score: {score:>4.1f} | ZCR_std: {metrics.get('zcr_std',0):.3f} | OS: {metrics.get('onset_ms',0):>5.0f}ms | File: {os.path.basename(f)}")
    if c in ["MAQUINA", "MAQUINA_BEEP"]: m_acertos += 1

print("="*80)
print("📊 RESULTADOS FINAIS:")
p_hum = (h_acertos/len(human_files))*100 if len(human_files) > 0 else 0
p_maq = (m_acertos/len(machine_files))*100 if len(machine_files) > 0 else 0
print(f"Acertos Humanos : {h_acertos}/{len(human_files)} ({p_hum:.1f}%)")
print(f"Acertos Máquinas: {m_acertos}/{len(machine_files)} ({p_maq:.1f}%)")
print("="*80)
