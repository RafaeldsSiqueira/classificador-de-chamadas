import sys
import os
import logging

# Adiciona diretório raiz e src ao path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

from src.classifier import CallClassifier

def test_vad_optional():
    print("🚀 Teste: Dependência VAD Opcional")
    
    # 1. Verifica se webrtcvad carrega
    try:
        import webrtcvad
        print("✅ webrtcvad (ou webrtcvad-wheels) está INSTALADO.")
    except ImportError:
        print("⚠️ webrtcvad NÃO está instalado (Isso é esperado se não foi instalado, mas o código deve aceitar).")

    # 2. Instancia Classifier
    print("⏳ Instanciando CallClassifier...")
    try:
        # Usa modelo small para ser rápido no teste
        classifier = CallClassifier(model_size="small", device="cpu")
        print("✅ Classifier instanciado com sucesso.")
    except Exception as e:
        print(f"❌ Falha ao instanciar Classifier: {e}")
        return

    # 3. Testa método transcribe (mock file)
    # Cria arquivo dummy
    import shutil
    dummy_wav = "test_vad.wav"
    
    # Gera um wav de silêncio rápido via ffmpeg se não existir
    if not os.path.exists(dummy_wav):
        os.system(f"ffmpeg -f lavfi -i anullsrc=r=16000:cl=mono -t 3 -q:a 9 -acodec pcm_s16le {dummy_wav} -y -nostdin -loglevel error")

    print(f"Testing transcription on {dummy_wav}...")
    try:
        # Tenta com VAD ativado (deve funcionar mesmo se VAD não existir, pois tratamos)
        text = classifier.transcribe(dummy_wav, use_vad=True)
        print(f"✅ Transcrição (use_vad=True) concluiu sem erro. Resultado: '{text}'")
        
        # Tenta com VAD desativado
        text2 = classifier.transcribe(dummy_wav, use_vad=False)
        print(f"✅ Transcrição (use_vad=False) concluiu sem erro. Resultado: '{text2}'")
        
    except Exception as e:
        print(f"❌ Erro durante transcrição: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if os.path.exists(dummy_wav):
            os.remove(dummy_wav)

if __name__ == "__main__":
    test_vad_optional()
