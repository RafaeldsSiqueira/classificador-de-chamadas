import sys
import json
import os
sys.path.append(os.path.dirname(__file__))
from classifier_llm import SmartCallClassifier

def test():
    file_path = "/home/rafael/gravações_para_analise/gravacoes_stoccopbx2/tmp/stoco02/1774021280.1385179.WAV"
    print(f"Testando o arquivo: {file_path}")
    
    # Inicia e roda
    classifier = SmartCallClassifier()
    result = classifier.classify(file_path)
    
    print("\n--- RESULTADO DA CLASSIFICACAO ---")
    print(json.dumps(result, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    test()
