import os
import sys
import librosa
import torch
import torchaudio
import numpy as np

def diagnose(file_path):
    print(f"🔍 Diagnosticando: {file_path}")
    print("-" * 50)

    if not os.path.exists(file_path):
        print("❌ Arquivo não encontrado!")
        return

    # 1. Tamanho do Arquivo
    size = os.path.getsize(file_path)
    print(f"📁 Tamanho em disco: {size} bytes ({size/1024:.2f} KB)")

    # 2. Librosa (Backend: audioread/ffmpeg)
    print("\n[Librosa Analysis]")
    try:
        y, sr = librosa.load(file_path, sr=None)
        duration = librosa.get_duration(y=y, sr=sr)
        print(f"✅ Carregou com sucesso!")
        print(f"   Sample Rate: {sr}")
        print(f"   Samples: {len(y)}")
        print(f"   Duração Real (decodificada): {duration:.4f}s")
    except Exception as e:
        print(f"❌ Erro no Librosa payload: {e}")
        # Tenta pegar só duração do header
        try:
            dur_header = librosa.get_duration(path=file_path)
            print(f"   ⚠️ Duração (Header apenas): {dur_header:.4f}s")
        except:
            pass

    # 3. Torchaudio (Backend: sox_io ou soundfile)
    print("\n[Torchaudio Analysis]")
    try:
        # Info (Header)
        metadata = torchaudio.info(file_path)
        print(f"ℹ️ Metadata do Header:")
        print(f"   Sample Rate: {metadata.sample_rate}")
        print(f"   Num Frames: {metadata.num_frames}")
        print(f"   Channels: {metadata.num_channels}")
        print(f"   Encoding: {metadata.encoding}")
        print(f"   Bits per sample: {metadata.bits_per_sample}")
        
        calc_duration = metadata.num_frames / metadata.sample_rate
        print(f"   Duração Calculada (Header): {calc_duration:.4f}s")
        
        # Load (Decodificação)
        print("   Tentando decodificar completo...")
        waveform, sample_rate = torchaudio.load(file_path)
        real_frames = waveform.shape[1]
        real_duration = real_frames / sample_rate
        print(f"✅ Carregamento OK!")
        print(f"   Frames Decodificados: {real_frames}")
        print(f"   Duração Real: {real_duration:.4f}s")
        
        if abs(calc_duration - real_duration) > 0.1:
            print("   ⚠️ DISCREPÂNCIA GRAVE: Header diz uma coisa, dados dizem outra!")
    except Exception as e:
        print(f"❌ Erro no Torchaudio: {e}")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        target = sys.argv[1]
        diagnose(target)
    else:
        # Hardcoded logic for specifically finding the file if no arg provided
        # Based on previous context
        base_dir = "/home/rafael/gravações para analise/teste_humano"
        filename = "21305_082988333237_2026_2_2_15_35_42_145480885.WAV"
        target = os.path.join(base_dir, filename)
        diagnose(target)
