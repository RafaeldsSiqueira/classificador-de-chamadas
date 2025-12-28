
import os
from classifier import CallClassifier

def teste_base():
    # Lista dos 10 arquivos problemáticos (Falsos Positivos)
    files_to_test = [
        "1761926708.47573719.WAV",
        "1761943275.47666813.WAV",
        "1761825919.47175883.WAV",
        "1761909793.47494721.WAV",
        "1761825561.47170861.WAV",
        "1761859748.47438630.WAV",
        "1761853274.47396949.WAV",
        "1761827350.47195075.WAV",
        "1761849649.47355821.WAV",
        "1761944977.47676103.WAV"
    ]
    
    base_path = "/home/rafael/meu_classificador/amostras/gravações"
    
    paths = [os.path.join(base_path, f) for f in files_to_test]
    valid_paths = [p for p in paths if os.path.exists(p)]
    
    print(f"Testando {len(valid_paths)} arquivos com BASE CLASSIFIER (Sem LLM)...")
    
    classifier = CallClassifier()
    
    print(f"{'Arquivo'.ljust(40)} | {'Nova Classificação (Base)'.ljust(35)} | {'Detalhes'}")
    print("-" * 120)
    
    for p in valid_paths:
        res = classifier.classify(p)
        fname = os.path.basename(p)
        print(f"{fname.ljust(40)} | {res['classificacao'].ljust(35)} | {res['detalhes']}")

if __name__ == "__main__":
    teste_base()
