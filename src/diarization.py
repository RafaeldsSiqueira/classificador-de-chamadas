import os
import torch
import torchaudio
import traceback
import logging

# ==============================================================================
# 🩹 COMPATIBILITY LAYER
# ==============================================================================

# PATCH 1: Torchaudio <-> SpeechBrain Compatibility
# SpeechBrain tries to call torchaudio.list_audio_backends() which was removed in 2.x
if not hasattr(torchaudio, "list_audio_backends"):
    # logging.warning("Applying patch for torchaudio.list_audio_backends (SpeechBrain compatibility)")
    torchaudio.list_audio_backends = lambda: ["ffmpeg", "soundfile"]

# PATCH 2: PyTorch 2.6+ Security (Pickle/Weights Only)
# Pyannote models use older pickle format which is blocked by default in PyTorch 2.6+
try:
    from torch.torch_version import TorchVersion
    # Attempt to import Pyannote classes that might be pickled
    # Note: Using strings or dynamic imports if classes aren't easily importable, 
    # but strictly we need the class objects.
    # We try to be comprehensive based on POC findings.
    
    globals_to_add = [TorchVersion]
    
    # Try to add Pyannote specific classes if available
    try:
        from pyannote.audio.core.task import Specifications, Problem, Resolution
        globals_to_add.extend([Specifications, Problem, Resolution])
    except ImportError:
        pass
        
    torch.serialization.add_safe_globals(globals_to_add)
    # logging.info("Applied PyTorch 2.6+ safe globals patch")
except Exception:
    pass # Ignore if feature doesn't exist (older Torch)

# ==============================================================================

from pyannote.audio import Pipeline

class SpeakerDiarizer:
    def __init__(self, token=None):
        """
        Initialize Diarization Pipeline.
        :param token: HuggingFace Token. If None, looks for HF_TOKEN env var.
        """
        self.pipeline = None
        self.token = token or os.environ.get("HF_TOKEN")
        
        if not self.token:
            logging.warning("HF_TOKEN not found. Diarization may fail for gated models.")

    def load_model(self):
        if self.pipeline is not None:
            return
            
        try:
            logging.info("Loading Pyannote Diarization Pipeline...")
            device = "cuda" if torch.cuda.is_available() else "cpu"
            self.pipeline = Pipeline.from_pretrained(
                "pyannote/speaker-diarization-3.1", 
                token=self.token
            ).to(torch.device(device))
            logging.info(f"Diarization Pipeline loaded on {device}")
        except Exception as e:
            logging.error(f"Failed to load Diarization Pipeline: {e}")
            raise e

    def process_file(self, audio_path):
        """
        Process an audio file and return speaker info.
        """
        if self.pipeline is None:
            self.load_model()
            
        try:
            # Run diarization
            diar_output = self.pipeline(audio_path)
            
            # Pyannote v4 returns a dataclass DiarizeOutput
            # The actual annotation is in .speaker_diarization
            if hasattr(diar_output, "speaker_diarization"):
                diarization = diar_output.speaker_diarization
            else:
                diarization = diar_output
            
            # Analysis
            speakers = set()
            turns = 0
            
            for turn, _, speaker in diarization.itertracks(yield_label=True):
                speakers.add(speaker)
                turns += 1
            
            return {
                "num_speakers": len(speakers),
                "turns": turns,
                "speakers": list(speakers),
                # "details": str(diarization) 
            }
        except Exception as e:
            logging.error(f"Error during diarization of {audio_path}: {e}")
            traceback.print_exc()
            return {"num_speakers": 0, "turns": 0, "error": str(e)}

if __name__ == "__main__":
    # Test block
    logging.basicConfig(level=logging.INFO)
    diar = SpeakerDiarizer()
    print("Diarizer initialized.")
