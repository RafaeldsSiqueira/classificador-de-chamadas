import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

from classifier import CallClassifier
import pprint

def test_integration():
    print("="*50)
    print("🧪 TESTE DE INTEGRAÇÃO: DIARIZAÇÃO NO CLASSIFIER")
    print("="*50)
    
    # Prepara um arquivo de teste (mock ou real). 
    # Idealmente usamos um dos arquivos de amostra se existirem.
    # Se não, usamos o classifier para processar um arquivo dummy se tivermos.
    
    # Vamos verificar se existe algum arquivo em 'amostras/' ou 'tests/assets'
    test_file = "/home/rafael/meu_classificador/amostras/gravações/audio.wav" # Caminho hipotético
    
    # Se não existir, lista arquivos para escolher um
    if not os.path.exists(test_file):
        files = []
        for root, _, filenames in os.walk("/home/rafael/meu_classificador"):
            for f in filenames:
                if f.endswith(".wav") or f.endswith(".mp3"):
                    files.append(os.path.join(root, f))
                    if len(files) > 0: break
            if len(files) > 0: break
        
        if files:
            test_file = files[0]
            print(f"Usando arquivo encontrado: {test_file}")
        else:
            print("❌ Nenhum arquivo de áudio encontrado para teste.")
            return

    classifier = CallClassifier(model_size="large-v3-turbo") # ou small para ser rápido
    
    print(f"Processando {test_file}...")
    result = classifier.classify(test_file)
    
    print("\n📊 RESULTADO:")
    pprint.pprint(result)
    
    if "num_speakers" in result:
        print(f"\n✅ SUCESSO: Campo 'num_speakers' presente: {result['num_speakers']}")
        print(f"✅ SUCESSO: Campo 'trocas_turno' presente: {result['trocas_turno']}")
    else:
        print("\n❌ FALHA: Campos de diarização ausentes.")

if __name__ == "__main__":
    test_integration()
