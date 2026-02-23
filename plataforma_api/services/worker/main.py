
import os
import sys
import time
import json
from celery import Celery

# Configuração do Celery
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
celery_app = Celery("audio_worker", broker=REDIS_URL, backend=REDIS_URL)

print(f"👷 Worker Iniciado! Conectado em {REDIS_URL}")

# Importa módulos de classificação (apenas quando necessário para economizar memória na inicialização)
classifier_instance = None

def get_classifier():
    global classifier_instance
    if classifier_instance is None:
        print("🚀 Carregando modelos de IA (Whisper + Forense)... Isso pode demorar.")
        # Adiciona src ao path para importar corretamente
        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))
        from src.classifier_llm import SmartCallClassifier
        
        # Inicializa com configurações de produção
        classifier_instance = SmartCallClassifier(
            model_size="large-v3-turbo",
            device="cuda" if os.getenv("USE_GPU") == "true" else "cpu",
            compute_type="float16" if os.getenv("USE_GPU") == "true" else "int8"
        )
        print("✅ Modelos carregados com sucesso!")
    return classifier_instance

@celery_app.task(name="tasks.classify_audio", bind=True)
def classify_audio_task(self, file_path, job_id):
    """
    Tarefa assíncrona que processa o áudio.
    """
    print(f"📥 Recebido Job {job_id}: {file_path}")
    
    try:
        classifier = get_classifier()
        
        # Processa o arquivo
        result = classifier.classify(file_path)
        
        # Retorna o resultado JSON serializável
        return {
            "status": "completed",
            "job_id": job_id,
            "result": result
        }
    except Exception as e:
        print(f"❌ Erro no Job {job_id}: {e}")
        return {
            "status": "failed",
            "job_id": job_id,
            "error": str(e)
        }
