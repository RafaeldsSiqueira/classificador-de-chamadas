import sys
import os
import numpy as np

# Adiciona diretório raiz e src ao path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

from src import forensic_analyzer

def test_ffmpeg_pipe():
    print("🚀 Teste Unitário: Conversão FFmpeg via Pipe")
    
    # Cria arquivo dummy WAV que librosa consegue ler (só para testar o fallback)
    # Na prática, analyze_spectral_features só usa o pipe se o librosa falhar.
    # Vamos forçar o uso do pipe simulando uma falha ou chamando o pipe manualmente se fosse exposto,
    # mas como não é, vamos criar um arquivo que o librosa "falhe" ou apenas testar o fluxo normal com um arquivo problemático simulado
    # OU, melhor: Testar se a função roda sem erro em um arquivo normal (librosa lê direto) e 
    # se conseguimos mockar o librosa.load para falhar e ativar o fallback.
    
    dummy_wav = "test_pipe.wav"
    # Gera wav via ffmpeg
    os.system(f"ffmpeg -f lavfi -i anullsrc=r=16000:cl=mono -t 1 -q:a 9 -acodec pcm_s16le {dummy_wav} -y -nostdin -loglevel error")
    
    # Mockando librosa.load para forçar erro na primeira tentativa
    original_load = forensic_analyzer.librosa.load
    
    def mock_load_fail_first(path, duration=None):
        if hasattr(mock_load_fail_first, "called"):
            # Segunda chamada (dentro do except, lendo do pipe/temp) - DEVE FUNCIONAR
            # Mas espera... o código chama librosa.load(BytesIO)
            # Então se passarmos um BytesIO, chamamos o original
            import io
            if isinstance(path, io.BytesIO):
                return original_load(path, duration=duration)
            else:
                return original_load(path, duration=duration)
        
        # Primeira chamada (arquivo direto) - FALHA
        mock_load_fail_first.called = True
        raise Exception("Simulando falha do librosa para testar Auto-Healing via Pipe")

    forensic_analyzer.librosa.load = mock_load_fail_first
    
    try:
        print("⏳ Executando analyze_spectral_features (com falha simulada)...")
        features = forensic_analyzer.analyze_spectral_features(dummy_wav)
        
        if features:
            print("✅ Sucesso! Features extraídas via Pipe Fallback:")
            print(features)
        else:
            print("❌ Falha: Retornou None")
            
    except Exception as e:
        print(f"❌ Erro não tratado: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Restaura e limpa
        forensic_analyzer.librosa.load = original_load
        if os.path.exists(dummy_wav):
            os.remove(dummy_wav)

if __name__ == "__main__":
    test_ffmpeg_pipe()
