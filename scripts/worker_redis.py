import os
import sys
import json
import time
import signal
import redis
import logging
import warnings
from datetime import datetime

# Suprime warning inofensivo do PyTorch quando o áudio é muito curto
warnings.filterwarnings("ignore", message="std(): degrees of freedom is <= 0")


# Configuração de Path para importar módulos src
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

try:
    from src.classifier_llm import SmartCallClassifier
except ImportError:
    # Fallback caso a estrutura de pastas mude
    from classifier_llm import SmartCallClassifier

# Configuração de Logs
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] Worker: %(message)s',
    handlers=[logging.StreamHandler()]
)

# Configurações Redis
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
REDIS_DB = int(os.getenv("REDIS_DB", 0))
QUEUE_NAME = os.getenv("REDIS_QUEUE", "filas:processamento")

# Variável de controle para Shutdown Gracioso
running = True

def signal_handler(signum, frame):
    global running
    logging.info(f"🛑 Sinal de parada recebido ({signum}). Encerrando worker graciosamente...")
    running = False

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

def connect_redis():
    try:
        r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)
        r.ping()
        logging.info(f"✅ Conectado ao Redis em {REDIS_HOST}:{REDIS_PORT}")
        return r
    except Exception as e:
        logging.error(f"❌ Falha ao conectar no Redis: {e}")
        return None

def main():
    global running
    
    # 1. Inicializa Conexão Redis
    r = connect_redis()
    if not r:
        sys.exit(1)

    # 2. Inicializa Classificador (Carrega Modelo Whisper em Memória)
    logging.info("🧠 Carregando SmartCallClassifier (Isso pode demorar alguns segundos)...")
    try:
        # Usa variáveis de ambiente para configurar
        model_size = os.getenv("WHISPER_MODEL", "large-v3-turbo")
        classifier = SmartCallClassifier(model_size=model_size, use_groq_first=True)
        logging.info(f"✅ Classificador pronto (Modelo: {model_size})")
    except Exception as e:
        logging.critical(f"❌ Erro fatal ao carregar classificador: {e}")
        sys.exit(1)

    logging.info(f"🚀 Worker iniciado. Aguardando jobs na fila '{QUEUE_NAME}'...")

    # 3. Loop de Processamento
    while running:
        try:
            # BLPOP bloqueia até chegar algo (timeout 5s para checar running)
            item = r.blpop(QUEUE_NAME, timeout=5)
            
            if not item:
                continue # Timeout, volta pro loop checar 'running'

            # redis retorna (fila, valor)
            _, payload_json = item
            
            try:
                job = json.loads(payload_json)
                job_id = job.get("job_id")
                file_path = job.get("file_path")
                
                logging.info(f"🔄 Processando Job {job_id}: {file_path}")

                if not os.path.exists(file_path):
                    logging.error(f"⚠️ Arquivo não encontrado: {file_path}")
                    error_result = {
                        "job_id": job_id,
                        "arquivo": job.get("original_filename", os.path.basename(file_path)),
                        "classificacao": "ERRO",
                        "detalhes": f"Arquivo não encontrado no servidor: {file_path}",
                        "batch_name": job.get("batch_name", "Lote_Unico")
                    }
                    r.setex(f"job:{job_id}:result", 86400, json.dumps(error_result))
                    continue

                # --- EXECUTA A CLASSIFICAÇÃO ---
                start_time = datetime.now()
                
                # Chama o classifier
                result = classifier.classify(file_path)

                result["job_id"] = job_id
                result["batch_name"] = job.get("batch_name", "Lote_Unico")
                
                elapsed = (datetime.now() - start_time).total_seconds()
                
                # --- PÓS-PROCESSAMENTO ---
                # Solução para erro de serialização de numpy (float32)
                import numpy as np
                class NumpyEncoder(json.JSONEncoder):
                    def default(self, obj):
                        if isinstance(obj, np.integer):
                            return int(obj)
                        if isinstance(obj, np.floating):
                            return float(obj)
                        if isinstance(obj, np.ndarray):
                            return obj.tolist()
                        return super(NumpyEncoder, self).default(obj)

                # Salvar resultado em uma chave de resultado
                result_key = f"job:{job_id}:result"
                r.setex(result_key, 86400, json.dumps(result, cls=NumpyEncoder)) # Expira em 24h
                
                logging.info(f"✅ Job {job_id} concluído em {elapsed:.2f}s. Classificação: {result.get('classificacao')}")

            except json.JSONDecodeError:
                logging.error(f"❌ Erro ao decodificar JSON da fila: {payload_json}")
            except Exception as e:
                logging.error(f"❌ Erro ao processar job: {e}")
                # Salva resultado de erro para não perder o job silenciosamente
                try:
                    import traceback
                    error_result = {
                        "job_id": job_id if job_id else "unknown",
                        "arquivo": job.get("original_filename", "") if job else "",
                        "classificacao": "ERRO",
                        "detalhes": f"Erro inesperado: {str(e)}",
                        "batch_name": job.get("batch_name", "Lote_Unico") if job else ""
                    }
                    if job_id:
                        r.setex(f"job:{job_id}:result", 86400, json.dumps(error_result))
                except Exception:
                    pass

        except redis.ConnectionError:
            logging.error("❌ Conexão com Redis perdida. Tentando reconectar...")
            time.sleep(5)
            r = connect_redis()
        except Exception as e:
            logging.error(f"❌ Erro inesperado no loop: {e}")
            time.sleep(1)

    logging.info("👋 Worker encerrado.")

if __name__ == "__main__":
    main()
