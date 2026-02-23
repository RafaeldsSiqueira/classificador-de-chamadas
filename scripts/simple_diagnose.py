import os
import wave
import contextlib
import sys

# Caminho extraído do log
path = "/home/rafael/gravações para analise/teste_humano/21305_082988333237_2026_2_2_15_35_42_145480885.WAV"

print(f"Diagnosticando: {path}")

if not os.path.exists(path):
    print("❌ Arquivo NÃO encontrado no caminho esperado.")
    # Tenta listar o diretório pai para ver se o nome está errado
    parent = os.path.dirname(path)
    if os.path.exists(parent):
        print(f"Diretório pai existe: {parent}")
        print("Arquivos no diretório:")
        try:
            for f in os.listdir(parent):
                if "21305" in f:
                    print(f"  -> Encontrado similar: {f}")
        except Exception as e:
            print(f"Erro ao listar diretório: {e}")
    else:
        print(f"❌ Diretório pai também não existe: {parent}")
    sys.exit(1)

print(f"✅ Arquivo existe.")
print(f"📏 Tamanho: {os.path.getsize(path)} bytes")

try:
    with contextlib.closing(wave.open(path, 'r')) as f:
        frames = f.getnframes()
        rate = f.getframerate()
        duration = frames / float(rate)
        channels = f.getnchannels()
        sampwidth = f.getsampwidth()
        
        print(f"🎵 Header Info via 'wave':")
        print(f"   Channels: {channels}")
        print(f"   Sample Width: {sampwidth}")
        print(f"   Frame Rate: {rate}")
        print(f"   Frames: {frames}")
        print(f"   Duração (Header): {duration:.4f}s")
        
except Exception as e:
    print(f"❌ Erro ao ler header com 'wave': {e}")
