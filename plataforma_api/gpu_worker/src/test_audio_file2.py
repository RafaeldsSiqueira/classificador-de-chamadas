import sys
import os
sys.path.append(os.path.dirname(__file__))
from classifier_llm import SmartCallClassifier

def test():
    file_path = "/home/rafael/gravações_para_analise/gravacoes_stoccopbx2/tmp/stoco02/1774021280.1385179.WAV"
    
    classifier = SmartCallClassifier()
    result = classifier.classify(file_path)
    
    print("\n--- RESULTADO FINAL ---\n")
    print(f"Classificacao: {result.get('classificacao')}")
    print(f"Transcricao: {result.get('transcricao')}")
    print(f"Detalhes: {result.get('detalhes')}")
    print(f"Metodo: {result.get('metodo')}")
    print(f"Score Forense: {result.get('forensic_score')}")
    print(f"Bipar: {result.get('is_beep')}")

if __name__ == "__main__":
    test()
