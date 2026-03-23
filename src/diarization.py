import os
import torch
import torchaudio
import traceback
import logging
import subprocess
import tempfile
import shutil

# ==============================================================================
# 🩹 CAMADA DE COMPATIBILIDADE (PATCHES)
# ==============================================================================

# PATCH 1: Compatibilidade Torchaudio <-> SpeechBrain
# O SpeechBrain tenta chamar torchaudio.list_audio_backends() que foi removido na v2.x
if not hasattr(torchaudio, "list_audio_backends"):
    # logging.warning("Aplicando patch para torchaudio.list_audio_backends (Compatibilidade SpeechBrain)")
    torchaudio.list_audio_backends = lambda: ["ffmpeg", "soundfile"]

# PATCH 2: Segurança PyTorch 2.6+ (Pickle/Weights Only)
# Modelos Pyannote usam formato pickle antigo que é bloqueado por padrão no PyTorch 2.6+
try:
    from torch.torch_version import TorchVersion
    # Tenta importar classes Pyannote que podem ser serializadas (pickle)
    # Nota: Usamos strings ou imports dinâmicos se as classes não forem facilmente importáveis,
    # mas estritamente precisamos dos objetos de classe.
    # Tentamos ser abrangentes com base em descobertas de POC.
    
    globals_to_add = [TorchVersion]
    
    # Tenta adicionar classes específicas do Pyannote se disponíveis
    try:
        from pyannote.audio.core.task import Specifications, Problem, Resolution
        globals_to_add.extend([Specifications, Problem, Resolution])
    except ImportError:
        pass
        
    torch.serialization.add_safe_globals(globals_to_add)
    # logging.info("Patch de segurança (safe globals) do PyTorch 2.6+ aplicado")
except Exception:
    pass # Ignora se a funcionalidade não existir (Torch antigo)

# PATCH 3: AudioDecoder "NameError" (Torchaudio 2.4+)
# Algumas versões do Pyannote referenciam AudioDecoder que foi movido/removido.
try:
    import torchaudio
    if not hasattr(torchaudio, "AudioDecoder"):
        # Tenta injetar o AudioDecoder de volta para o namespace onde o pyannote procura
        try:
            from torchaudio.io import AudioReader as AudioDecoder
            torchaudio.AudioDecoder = AudioDecoder
        except ImportError:
            # Se nem o AudioReader existir, cria um dummy para evitar o crash de Nome
            class DummyAudioDecoder:
                def __init__(self, *args, **kwargs): pass
                @property
                def metadata(self): return None
            torchaudio.AudioDecoder = DummyAudioDecoder
    # Injeta também no builtins para garantir visibilidade global
    import builtins
    if not hasattr(builtins, "AudioDecoder"):
        builtins.AudioDecoder = torchaudio.AudioDecoder
except Exception:
    pass

# ==============================================================================

from pyannote.audio import Pipeline

class SpeakerDiarizer:
    def __init__(self, token=None):
        """
        Inicializa o Pipeline de Diarização.
        :param token: Token do HuggingFace. Se None, procura pela variável de ambiente HF_TOKEN.
        """
        self.pipeline = None
        self.token = token or os.environ.get("HF_TOKEN")
        
        if not self.token:
            logging.warning("HF_TOKEN não encontrado. A diarização pode falhar para modelos restritos (gated).")

    def load_model(self):
        """
        Carrega o modelo de diarização na memória (Lazy Loading).
        """
        if self.pipeline is not None:
            return
            
        try:
            logging.info("Carregando Pipeline de Diarização Pyannote...")
            device = "cuda" if torch.cuda.is_available() else "cpu"
            
            # Model Selection Logic
            # Padrão: Pyannote Community-1 (Melhor Overlap e Contagem - "Conferência Real")
            # Fallback: pyannote/speaker-diarization-3.1 (Oficial - "Walkie-Talkie")
            # Para usar o oficial, defina PYANNOTE_MODEL=official no .env
            
            if os.environ.get("PYANNOTE_MODEL") == "official":
                # Força Legacy
                model_name = "pyannote/speaker-diarization-3.1"
                logging.info(f"Usando modelo OFICIAL (Legacy): {model_name}")
                self.pipeline = Pipeline.from_pretrained(model_name, token=self.token).to(torch.device(device))
            
            else:
                # Tenta Community-1 (Default)
                model_name = "pyannote/speaker-diarization-community-1"
                try:
                    logging.info(f"Tentando carregar modelo COMMUNITY: {model_name}")
                    self.pipeline = Pipeline.from_pretrained(model_name, token=self.token).to(torch.device(device))
                    logging.info(f"✅ Modelo COMMUNITY carregado com sucesso!")
                except Exception as e_comm:
                    logging.warning(f"⚠️ Falha ao carregar Community-1 ({e_comm}).")
                    logging.warning(f"ℹ️ Verifique se você aceitou os termos em https://hf.co/{model_name} e configurou HF_TOKEN.")
                    logging.info(f"🔄 Caindo para fallback LEGACY (3.1)...")
                    
                    fallback_model = "pyannote/speaker-diarization-3.1"
                    self.pipeline = Pipeline.from_pretrained(fallback_model, token=self.token).to(torch.device(device))

            logging.info(f"Pipeline de Diarização carregado em: {device}")
        except Exception as e:
            logging.error(f"Falha ao carregar Pipeline de Diarização: {e}")
            raise e

    def process_file(self, audio_path):
        """
        Processa um arquivo de áudio e retorna informações sobre os falantes.
        Inclui lógica de auto-resgate para arquivos comprimidos (ADPCM).
        """
        if self.pipeline is None:
            self.load_model()
            
        try:
            # CHECK DE DURAÇÃO (Hardening)
            duration = 0.0
            try:
                import librosa
                duration = librosa.get_duration(path=audio_path)
                
                if duration < 10.0:
                    logging.warning(f"⏩ Pulando diarização: Áudio muito curto ({duration:.2f}s < 10s)")
                    return {
                        "num_speakers": 0, "turns": 0, "speakers": [], 
                        "overlap_duration": 0.0, "speaking_duration": 0.0,
                        "total_duration": duration, "overlap_ratio": 0.0,
                        "is_likely_human_dialogue": False,
                        "error": "Audio too short (<10s)"
                    }
            except Exception as e:
                logging.warning(f"⚠️ Erro ao verificar duração: {e}")

            diar_output = None
            
            # TENTATIVA 1: Processamento Direto
            try:
                diar_output = self.pipeline(audio_path)
            
            except ValueError as ve:
                err_msg = str(ve)
                # Detecta erro de seek em arquivos comprimidos (ADPCM)
                if "requested chunk" in err_msg and "resulted in" in err_msg:
                    logging.warning(f"⚠️ Erro de seek (provável ADPCM) em {os.path.basename(audio_path)}. Tentando converter via ffmpeg...")
                    
                    # TENTATIVA 2: Recuperação via Conversão Automática
                    fixed_path = self._convert_to_pcm(audio_path)
                    
                    if fixed_path:
                        try:
                            # Re-executa no arquivo limpo
                            diar_output = self.pipeline(fixed_path)
                            logging.info(f"♻️ Recuperação bem sucedida via conversão PCM!")
                        except Exception as e2:
                            logging.error(f"❌ Falha na diarização mesmo após conversão: {e2}")
                            return {
                                "num_speakers": 0, "turns": 0, "speakers": [], 
                                "overlap_duration": 0.0, "speaking_duration": 0.0,
                                "total_duration": duration, "overlap_ratio": 0.0,
                                "is_likely_human_dialogue": False,
                                "error": f"CORRUPTED_FILE: {err_msg} -> RECOVERY_FAILED: {e2}"
                            }
                        finally:
                            # Limpeza do arquivo temporário
                            if os.path.exists(fixed_path):
                                os.remove(fixed_path)
                    else:
                        # Falha na conversão
                        return {
                            "num_speakers": 0, "turns": 0, "speakers": [], 
                            "overlap_duration": 0.0, "speaking_duration": 0.0,
                            "total_duration": duration, "overlap_ratio": 0.0,
                            "is_likely_human_dialogue": False,
                            "error": f"CORRUPTED_FILE: {err_msg} (ffmpeg conversion failed)"
                        }
                else:
                    raise ve # Erro desconhecido, propaga

            # Se chegou aqui, temos diar_output (da tentativo 1 ou 2)
            # Usa a duração detectada se disponível, senão a timeline
            return self._process_diarization_output(diar_output, duration_override=duration if duration > 0 else None)

        except Exception as e:
            logging.error(f"Erro crítico durante a diarização de {audio_path}: {e}")
            return {"num_speakers": 0, "turns": 0, "error": f"DIARIZATION_ERROR: {e}"}

    def _convert_to_pcm(self, input_path):
        """Converte áudio para PCM 16kHz mono (compatível com Pyannote/Torchaudio)."""
        temp_path = None
        try:
            fd, temp_path = tempfile.mkstemp(suffix=".wav")
            os.close(fd)
            
            # Comando ffmpeg para converter para PCM S16LE
            cmd = [
                "ffmpeg", "-y", "-v", "error",
                "-i", input_path,
                "-ar", "16000",
                "-ac", "1",
                "-c:a", "pcm_s16le",
                temp_path
            ]
            subprocess.check_call(cmd)
            logging.info(f"✅ Conversão de resgate bem sucedida: {temp_path}")
            return temp_path
        except Exception as e:
            logging.error(f"❌ Falha na conversão de resgate: {e}")
            if temp_path and os.path.exists(temp_path):
                os.remove(temp_path)
            return None

    def _process_diarization_output(self, diar_output, duration_override=None):
        """Processa a saída bruta do pipeline e retorna as métricas."""
        # Extrai speaker_diarization
        if hasattr(diar_output, "speaker_diarization"):
            diarization = diar_output.speaker_diarization
        else:
            diarization = diar_output
        
        # Análise básica
        speakers = set()
        turns = 0
        total_duration = duration_override if duration_override else diarization.get_timeline().duration()
        
        for turn, _, speaker in diarization.itertracks(yield_label=True):
            speakers.add(speaker)
            turns += 1
        
        # Lógica de Overlap
        overlap_duration = 0.0
        speaking_duration = 0.0
        
        try:
            speech_timeline = diarization.get_timeline().support()
            speaking_duration = speech_timeline.duration()
            
            overlap_timeline = diarization.get_overlap()
            overlap_duration = overlap_timeline.duration()
        except Exception:
            pass

        overlap_ratio = 0.0
        if speaking_duration > 0:
            overlap_ratio = overlap_duration / speaking_duration
        
        is_likely_human = overlap_ratio > 0.01 and len(speakers) >= 2
        
        return {
            "num_speakers": len(speakers),
            "turns": turns,
            "speakers": list(speakers),
            "overlap_duration": overlap_duration,
            "speaking_duration": speaking_duration,
            "total_duration": total_duration,
            "overlap_ratio": overlap_ratio,
            "is_likely_human_dialogue": is_likely_human
        }

if __name__ == "__main__":
    # Bloco de teste
    logging.basicConfig(level=logging.INFO)
    diar = SpeakerDiarizer()
    print("Diarizador inicializado.")
