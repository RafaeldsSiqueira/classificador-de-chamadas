
from classifier_llm import SmartCallClassifier
import time

def test_specific_file():
    target_file = "/home/rafael/meu_classificador/amostras/gravações/1761830329.47233334.WAV"
    
    print(f"🎬 Teste de Resgate de Contexto (Few-Shot RAG)")
    print(f"Arquivo: {target_file}")
    print("="*60)
    
    classifier = SmartCallClassifier(model_size="small")
    
    try:
        start = time.time()
        res = classifier.classify(target_file)
        elapsed = time.time() - start
        
        print("\n✅ RESULTADO FINAL:")
        print(f"   Classificação: {res['classificacao']}")
        print(f"   Detalhes: {res['detalhes']}")
        print(f"   Transcrição: '{res['transcricao']}'")
        print(f"   Tempo: {elapsed:.2f}s")
        
    except Exception as e:
        print(f"❌ Erro: {e}")

if __name__ == "__main__":
    test_specific_file()
