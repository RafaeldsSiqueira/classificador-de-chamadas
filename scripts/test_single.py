import requests
import librosa
import numpy as np

f = "amostras/maquinas/1761822728.47134039.WAV"
y, sr = librosa.load(f, sr=8000, mono=True, duration=2.5)
raw_pcm = (y * 32767).astype(np.int16).tobytes()
res = requests.post("http://localhost:8000/v1/thd", data=raw_pcm, headers={"Content-Type": "application/octet-stream"})
print("STATUS CODE:", res.status_code)
print("RESPONSE:", res.json())
