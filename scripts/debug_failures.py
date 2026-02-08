import os
import sys
# Add src to path to import classifier
sys.path.append(os.path.join(os.path.dirname(__file__), '../src'))
from classifier import CallClassifier

FILES_TO_TEST = [
    "/home/rafael/meu_classificador/relatorios/arquivos_classificados_20260207_132627/LIGAÇÃO MUDA/1768813443.154760.WAV",
    "/home/rafael/meu_classificador/relatorios/arquivos_classificados_20260207_132627/LIGAÇÃO MUDA/1768782835.153923.WAV",
    "/home/rafael/meu_classificador/relatorios/arquivos_classificados_20260207_132627/LIGAÇÃO MUDA/1768769032.150071.WAV",
    "/home/rafael/meu_classificador/relatorios/arquivos_classificados_20260207_132627/LIGAÇÃO MUDA/1768753690.142936.WAV"
]

def test_file(classifier, file_path):
    print(f"\n📂 Testing: {os.path.basename(file_path)}")
    
    try:
        # Now we test the full classify logic which includes the Dual-Pass VAD
        result = classifier.classify(file_path)
        
        print(f"📝  CLASS: {result['classificacao']}")
        print(f"📝  TEXT: '{result['transcricao']}'")
        print(f"📝  DETAILS: {result['detalhes']}")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    classifier = CallClassifier(device="cpu")
    print("\n=== STARTING DEBUG (Full Classify) ===")
    
    for f in FILES_TO_TEST:
        if not os.path.exists(f):
            print(f"File not found: {f}")
            continue
            
        test_file(classifier, f)
