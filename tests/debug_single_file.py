
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))
from classifier_llm import SmartCallClassifier

def test_single_file():
    # Caminho de 1 arquivo real
    file_path = "/home/rafael/gravações para analise/126916_gravacoes_edp-pbx/tmp/gravações_edp/1768726844.134479.WAV"
    
    print(f"Testing file: {file_path}")
    if not os.path.exists(file_path):
        print("File not found!")
        return

    try:
        classifier = SmartCallClassifier()
        result = classifier.classify(file_path)
        print("Result:", result)
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_single_file()
