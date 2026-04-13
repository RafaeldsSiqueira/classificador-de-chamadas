import time
import requests
import numpy as np

# 1. Gerar 2.5 segundos de ruído PCM 16-bit 8000Hz (40.000 bytes)
sample_rate = 8000
duration = 2.5
samples = int(sample_rate * duration)
# Gera áudio aleatório simulando chiado de linha/URA
audio_data = np.random.randint(-32768, 32767, size=samples, dtype=np.int16)
raw_pcm_bytes = audio_data.tobytes()

print(f"📦 Tamanho do Payload Binário: {len(raw_pcm_bytes)} bytes")

# 2. Disparar contra o Contêiner
url = "http://localhost:8000/v1/thd"
headers = {"Content-Type": "application/octet-stream"}

print("🚀 Disparando requisição síncrona...")
start_time = time.perf_counter()

try:
    response = requests.post(url, data=raw_pcm_bytes, headers=headers)
    end_time = time.perf_counter()
    
    rtt_ms = (end_time - start_time) * 1000
    
    print(f"\n✅ Status HTTP: {response.status_code}")
    print(f"⏱️ Latência Real Total (Rede + API + Motor): {rtt_ms:.2f} ms")
    print(f"📄 Resposta Pydantic: {response.json()}")
    
except Exception as e:
    print(f"❌ Falha de conexão: {e}")
