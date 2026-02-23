from fastapi import FastAPI, UploadFile, File, BackgroundTasks
from pydantic import BaseModel
import uuid
import os
from datetime import datetime

# Configuração Global
# CELERY_BROKER removido (agora usa Redis direto)

app = FastAPI(
    title="Call Classifier API",
    version="4.0.0",
    description="API para classificação de chamadas e detector de caixa postal."
)

# Modelo de resposta
class JobResponse(BaseModel):
    job_id: str
    status: str
    estimated_time: int = 0
    message: str = ""
    error: str = None

@app.get("/")
def health_check():
    return {"status": "online", "service": "api-gateway", "version": "4.0.0"}

@app.post("/v1/classify", response_model=JobResponse)
async def classify_audio(file: UploadFile = File(...)):
    """
    Recebe um arquivo de áudio e enfileira para processamento.
    """
    job_id = str(uuid.uuid4())
    
    # 1. Salva o arquivo no volume compartilhado
    # O worker precisa acessar esse arquivo.
    temp_dir = "/tmp/uploads"
    os.makedirs(temp_dir, exist_ok=True)
    internal_file_path = f"{temp_dir}/{job_id}_{file.filename}"
    
    with open(internal_file_path, "wb+") as file_object:
        file_object.write(file.file.read())
    
    # 2. Enfileira Tarefa (Redis Raw)
    # Formato esperado pelo worker_redis.py
    import json
    import redis
    
    REDIS_HOST = os.getenv("REDIS_HOST", "redis-service")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
    QUEUE_NAME = "filas:processamento"

    try:
        r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0)
        
        job_payload = {
            "job_id": job_id,
            "file_path": internal_file_path, # O worker precisa ter acesso a este path (Volume Compartilhado)
            "original_filename": file.filename,
            "created_at": datetime.now().isoformat()
        }
        
        r.rpush(QUEUE_NAME, json.dumps(job_payload))
        
    except Exception as e:
        return {
            "job_id": job_id,
            "status": "error",
            "message": f"Erro ao conectar no Redis: {str(e)}"
        }
    
    return {
        "job_id": job_id,
        "status": "queued",
        "estimated_time": 30,
        "message": "Áudio enviado para fila de processamento."
    }

@app.get("/v1/jobs/{job_id}")
def get_job_status(job_id: str):
    """
    Consulta o status real do job no Redis.
    """
    import json
    import redis
    
    REDIS_HOST = os.getenv("REDIS_HOST", "redis-service")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
    
    try:
        r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0, decode_responses=True)
        
        # Tentativa 1: Verificar se existe resultado final
        result_key = f"job:{job_id}:result"
        result_json = r.get(result_key)
        
        if result_json:
            return {
                "job_id": job_id,
                "status": "completed",
                "result": json.loads(result_json)
            }
            
        # Tentativa 2: Se não tem resultado, assume que está queued ou processing (simplificação)
        # Idealmente teríamos uma chave de status
        return {
            "job_id": job_id,
            "status": "processing", # ou queued
            "result": None
        }
        
    except Exception as e:
        return {
            "job_id": job_id,
            "status": "failed",
            "error": str(e)
        }

@app.get("/v1/metrics")
def get_metrics():
    """
    Agrega métricas básicas dos jobs finalizados no Redis para o Dashboard.
    """
    import json
    import redis
    
    REDIS_HOST = os.getenv("REDIS_HOST", "redis-service")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
    
    try:
        r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0, decode_responses=True)
        # Pega todas as chaves de resultado
        keys = r.keys("job:*:result")
        
        metrics = {
            "total_processed": len(keys),
            "categories": {},
            "rag_patterns": {}
        }
        
        for key in keys:
            try:
                result = json.loads(r.get(key))
                cat = result.get("classificacao_final", "DESCONHECIDO")
                
                # Conta Categorias
                if cat not in metrics["categories"]:
                    metrics["categories"][cat] = 0
                metrics["categories"][cat] += 1
                
                # Conta Padrões RAG (se classificado por RAG)
                if result.get("rag_match") and result.get("rag_pattern_id"):
                    pattern = result.get("rag_pattern_id")
                    if pattern not in metrics["rag_patterns"]:
                        metrics["rag_patterns"][pattern] = 0
                    metrics["rag_patterns"][pattern] += 1
                    
            except Exception:
                continue
                
        # Pega os Top 5 Padrões RAG
        sorted_rag = dict(sorted(metrics["rag_patterns"].items(), key=lambda item: item[1], reverse=True)[:5])
        metrics["top_rag_patterns"] = sorted_rag
                
        return metrics
        
    except Exception as e:
        return {"error": str(e)}

@app.get("/v1/calls")
def get_calls(limit: int = 50):
    """
    Retorna a lista dos últimos requests processados para alimentar o Player de Auditoria.
    """
    import json
    import redis
    
    REDIS_HOST = os.getenv("REDIS_HOST", "redis-service")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
    
    try:
        r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0, decode_responses=True)
        keys = r.keys("job:*:result")
        
        calls = []
        for key in keys:
            try:
                result = json.loads(r.get(key))
                calls.append({
                    "id": result.get("job_id", key.split(":")[1]),
                    "filename": result.get("original_filename", "N/A"),
                    "cat": result.get("classificacao_final", "DESCONHECIDO"),
                    "dur": f"{result.get('duracao_segundos', 0):.1f}s",
                    "confidence": result.get("confianca", 0.0),
                    "time": result.get("timestamp_fim", "").split("T")[1][:5] if "T" in result.get("timestamp_fim", "") else "",
                    "transcript": result.get("transcricao_formatada", "Sem transcrição.")
                })
            except Exception:
                continue
                
        # Ordena pelos mais recentes (assumindo que foram processados por último)
        # Como o Redis keys() não garante ordem, o ideal seria usar ZSET, mas vamos fazer um reverse sort simples por len temporário
        calls.reverse()
        return calls[:limit]
        
    except Exception as e:
        return {"error": str(e)}

