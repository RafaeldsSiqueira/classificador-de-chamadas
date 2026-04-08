import sys
import os
import json
import warnings
warnings.filterwarnings("ignore")

# Para achar os imports da aplicação
sys.path.append('/home/rafael/meu_classificador/src')

from classifier_llm import SmartCallClassifier

files_to_test = [
    # Arquivos Problema:
    "/home/rafael/gravações_para_analise/gravacoes_stoccopbx2/tmp/thd_-_atendimento_de_máquina/1774013114.1312457.WAV",
    "/home/rafael/gravações_para_analise/gravacoes_stoccopbx2/tmp/thd_-_atendimento_de_máquina/1774016577.1343337.WAV",
    # Arquivos Humano (Ipaquitos Positivos para testar Negativos da Forense):
    "/home/rafael/gravações_para_analise/quarentena_humanos/teste_humano/60002_019997880343_2025_10_29_10_36_56_245466381.WAV",
    "/home/rafael/gravações_para_analise/quarentena_humanos/teste_humano/60014_011932102706_2025_11_6_17_5_18_246419532.WAV"
]

def main():
    print("🚀 Iniciando Teste do Filtro de Dupla Checagem Forense de Frequência...")
    # Ligando LLM para ter a simulação real do sistema
    classifier = SmartCallClassifier()
    
    print("="*60)
    for audio in files_to_test:
        if not os.path.exists(audio):
            print(f"❌ Arquivo não encontrado: {audio}")
            continue
            
        print(f"\n🎧 Analisando Áudio: {os.path.basename(audio)}")
        try:
             result = classifier.classify(audio)
             
             print(f"\n--- RESULTADO FINAL ---")
             print(f"Classificação : {result.get('classificacao')}")
             print(f"Foi Forense?  : {'Sim' if 'VETO' in result.get('detalhes', '') or result.get('force_llm') or 'BEEP INICIAL DETECTADO' in result.get('detalhes', '') else 'Não'}")
             print(f"Detalhes      : {result.get('detalhes')}")
             print("="*60)
        except Exception as e:
             print(f"Erro analisando {audio}: {e}")

if __name__ == "__main__":
    main()
