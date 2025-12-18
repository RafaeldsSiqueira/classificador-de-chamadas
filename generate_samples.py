import numpy as np
import soundfile as sf
import os

def create_silence(filename, duration=3.0, sr=16000):
    print(f"Gerando silêncio: {filename}")
    y = np.zeros(int(duration * sr))
    sf.write(filename, y, sr)

def create_beep(filename, duration=3.0, freq=425, sr=16000):
    print(f"Gerando beep ({freq}Hz): {filename}")
    t = np.linspace(0, duration, int(duration * sr), endpoint=False)
    y = 0.5 * np.sin(2 * np.pi * freq * t)
    sf.write(filename, y, sr)

def create_noise(filename, duration=3.0, sr=16000):
    print(f"Gerando ruído branco: {filename}")
    y = 0.1 * np.random.uniform(-1, 1, int(duration * sr))
    sf.write(filename, y, sr)

if __name__ == "__main__":
    output_dir = "amostras"
    os.makedirs(output_dir, exist_ok=True)
    
    create_silence(os.path.join(output_dir, "teste_muda.wav"))
    create_beep(os.path.join(output_dir, "teste_beep.wav"))
    create_noise(os.path.join(output_dir, "teste_ruido.wav"))
    
    print(f"\nSucesso! 3 arquivos de teste gerados na pasta '{output_dir}':")
    print("1. teste_muda.wav")
    print("2. teste_beep.wav")
    print("3. teste_ruido.wav")
