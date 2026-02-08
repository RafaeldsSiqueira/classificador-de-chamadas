import torch
import torchaudio
import os
import traceback

# 🩹 PATCH 1: COMPATIBILIDADE TORCHAUDIO (SpeechBrain)
if not hasattr(torchaudio, "list_audio_backends"):
    print("⚠️ Patch 1: Mocking torchaudio.list_audio_backends")
    torchaudio.list_audio_backends = lambda: ["ffmpeg", "soundfile"]

# 🩹 PATCH 2: COMPATIBILIDADE PYTORCH 2.6+ (Pickle Security)
try:
    from torch.torch_version import TorchVersion
    from pyannote.audio.core.task import Specifications, Problem, Resolution
    
    globals_to_add = [TorchVersion, Specifications, Problem, Resolution]
    torch.serialization.add_safe_globals(globals_to_add)
    print("⚠️ Patch 2: Added Globals [TorchVersion, Specifications...] to safe globals")
except Exception as e:
    print(f"⚠️ Patch 2 Warning: Could not add globals: {e}")

from pyannote.audio import Pipeline

def test_load():
    print("="*50)
    print("🧪 TESTE PYANNOTE V4 (COM PATCHES 1 & 2 FIXED)")
    print("="*50)
    token = os.environ.get("HF_TOKEN")
    
    try:
        print("Tentando carregar 'pyannote/speaker-diarization-3.1'...")
        pipeline = Pipeline.from_pretrained("pyannote/speaker-diarization-3.1", token=token)
        print("✅ SUCESSO ABSOLUTO: Modelo carregado e pronto para uso!")
    except Exception as e:
        print(f"❌ FALHA: {e}")
        traceback.print_exc()

if __name__ == "__main__":
    test_load()
