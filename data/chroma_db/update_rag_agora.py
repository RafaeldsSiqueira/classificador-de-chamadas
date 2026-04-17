import sys
import os
import shutil

sys.path.insert(0, '/home/classificadorchamadas/Documentos/classificador-de-chamadas/src')
from rag_search import RAGSearch

audio_dir = '/home/classificadorchamadas/Documentos/classificador-de-chamadas/gravacoes_humanas_confirmadas'
rag = RAGSearch()

print("1. Cadastrando os audios no RAG (local)")
for f in os.listdir(audio_dir):
    if f.lower().endswith('.wav'):
        path = os.path.join(audio_dir, f)
        print(f"Indexando: {f}")
        try:
            rag.add_pattern(
                pattern_name="HumanoDialogo",
                audio_path=path,
                expected_class="ATENDIMENTO HUMANO"
            )
        except Exception as e:
            print(f"Erro em {f}: {e}")

print("2. Forçando Reload do ChromaDB para rodar no cluster minikube")
os.system('kubectl scale deployment/classificador-worker --replicas=0 -n classificador')
os.system('kubectl scale deployment/classificador-api --replicas=0 -n classificador')
os.system('sleep 5')
os.system('kubectl scale deployment/classificador-api --replicas=1 -n classificador')
os.system('kubectl scale deployment/classificador-worker --replicas=3 -n classificador')

print("Processo finalizado!")
