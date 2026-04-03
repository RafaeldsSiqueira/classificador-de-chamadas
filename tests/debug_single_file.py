
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))
from classifier_llm import SmartCallClassifier

def test_single_file(file_path):
    print(f"Testing file: {file_path}")
    if not os.path.exists(file_path):
        print("Erro: File not found! Verifique se o caminho do arquivo está correto.")
        print("Uso: python tests/debug_single_file.py <caminho_do_audio>")
        return

    try:
        classifier = SmartCallClassifier()
        result = classifier.classify(file_path)
        print("Result:", result)
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    # Pega o caminho via argumento do terminal ou usa um fallback
    if len(sys.argv) > 1:
        target_file = sys.argv[1]
    else:
        target_file = "/home/rafael/gravações para analise/126916_gravacoes_edp-pbx/tmp/gravações_edp/1768726844.134479.WAV"
        
    test_single_file(target_file)
