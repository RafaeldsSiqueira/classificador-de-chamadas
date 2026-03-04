from fastapi import FastAPI, UploadFile, File, Request, Security, HTTPException
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel
import uuid
import os
from datetime import datetime

# ==============================================================================
# CONFIGURAÇÃO DA API
# ==============================================================================

API_SECRET_KEY = os.getenv("API_SECRET_KEY", "")  # Obrigatório em produção

# Define o esquema de segurança (aparece como botão Authorize no Swagger UI)
api_key_scheme = APIKeyHeader(name="X-API-Key", auto_error=False)

app = FastAPI(
    title="CCT Call Classifier API",
    version="4.1.0",
    description="""
## API de Classificação de Chamadas (v4.1)

Classifica automaticamente gravações telefônicas em categorias:
- **HUMANO (Atendimento)** - Pessoa real atendeu
- **MÁQUINA (Voicemail/URA)** - Caixa postal ou URA
- **LIGAÇÃO MUDA** - Sem áudio detectado
- **CLIENTE MUDO** - Áudio presente mas sem fala
- **ANÚNCIO DE OPERADORA** - Mensagem de erro da operadora

## Autenticação
Clique no botão **Authorize 🔓** acima e insira sua chave API para testar endpoints protegidos.  
Em código, envie o header `X-API-Key` em todas as requisições `/v1/`:

```bash
curl -H "X-API-Key: sua-chave-aqui" http://servidor:8000/v1/metrics
```
    """,
    docs_url="/docs",
    redoc_url="/redoc"
)

# Injeta o esquema de segurança no OpenAPI para aparecer o botão Authorize
from fastapi.openapi.utils import get_openapi

def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    schema["components"]["securitySchemes"] = {
        "ApiKeyAuth": {
            "type": "apiKey",
            "in": "header",
            "name": "X-API-Key"
        }
    }
    schema["security"] = [{"ApiKeyAuth": []}]
    app.openapi_schema = schema
    return schema

app.openapi = custom_openapi


# ==============================================================================
# MIDDLEWARE DE AUTENTICAÇÃO (API KEY)
# ==============================================================================

ROTAS_PUBLICAS = ["/", "/docs", "/redoc", "/openapi.json"]

@app.middleware("http")
async def api_key_middleware(request: Request, call_next):
    """
    Valida o header X-API-Key em todas as rotas /v1/.
    Rotas públicas (/ , /docs, /redoc) não exigem autenticação.
    Se API_SECRET_KEY não estiver configurada no .env, a autenticação é bypassada (modo dev).
    """
    path = request.url.path

    # Rotas públicas não precisam de chave
    if path in ROTAS_PUBLICAS or not path.startswith("/v1/"):
        return await call_next(request)

    # Se não há chave configurada no servidor, modo dev - avisa mas permite
    if not API_SECRET_KEY:
        return await call_next(request)

    # Valida a chave do header
    client_key = request.headers.get("X-API-Key", "")
    if client_key != API_SECRET_KEY:
        return JSONResponse(
            status_code=401,
            content={
                "error": "Unauthorized",
                "message": "X-API-Key inválida ou ausente. Verifique o header da requisição.",
                "hint": "Adicione o header: X-API-Key: <sua-chave>"
            }
        )

    return await call_next(request)


# ==============================================================================
# MODELOS
# ==============================================================================

class JobResponse(BaseModel):
    job_id: str
    status: str
    estimated_time: int = 0
    message: str = ""
    error: str = None


# ==============================================================================
# ENDPOINTS
# ==============================================================================

@app.get("/", tags=["Sistema"])
def health_check():
    """✅ Verifica se a API está online. Rota pública, sem autenticação."""
    auth_mode = "autenticação habilitada" if API_SECRET_KEY else "⚠️ sem autenticação (dev mode)"
    return {
        "status": "online",
        "service": "CCT Call Classifier API",
        "version": "4.1.0",
        "auth": auth_mode
    }


@app.post("/v1/classify", response_model=JobResponse, tags=["Classificação"],
          summary="Enviar áudio para classificação",
          description="""
Envia um arquivo de áudio para a fila de processamento.
Retorna um `job_id` para acompanhar via `GET /v1/jobs/{job_id}`.

**Autenticação:** Header `X-API-Key` obrigatório.

**Exemplo:**
```bash
curl -X POST http://servidor:8000/v1/classify \\
     -H "X-API-Key: sua-chave" \\
     -F "file=@ligacao.wav"
```
""")
async def classify_audio(file: UploadFile = File(...)):
    job_id = str(uuid.uuid4())

    temp_dir = "/tmp/uploads"
    os.makedirs(temp_dir, exist_ok=True)
    internal_file_path = f"{temp_dir}/{job_id}_{file.filename}"

    with open(internal_file_path, "wb+") as file_object:
        file_object.write(file.file.read())

    import json
    import redis

    REDIS_HOST = os.getenv("REDIS_HOST", "redis-service")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
    QUEUE_NAME = "filas:processamento"

    try:
        r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0)

        job_payload = {
            "job_id": job_id,
            "file_path": internal_file_path,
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

    return JSONResponse(status_code=202, content={
        "job_id": job_id,
        "status": "queued",
        "estimated_time": 30,
        "message": "Áudio enviado para fila de processamento.",
        "error": None
    })


@app.get("/v1/jobs/{job_id}", tags=["Classificação"],
         summary="Consultar resultado de uma classificação",
         description="""
Consulta o status e resultado de um job enviado anteriormente.

**Status possíveis:**
- `queued` / `processing`: ainda não terminou, aguarde e consulte novamente
- `completed`: processado com sucesso, resultado disponível no campo `result`
- `failed`: erro durante processamento

**Exemplo de retorno quando concluído:**
```json
{
  "job_id": "abc-123",
  "status": "completed",
  "result": {
    "classificacao_final": "HUMANO (Atendimento)",
    "transcricao_formatada": "Alô, bom dia!"
  }
}
```
""")
def get_job_status(job_id: str):
    import json
    import redis

    REDIS_HOST = os.getenv("REDIS_HOST", "redis-service")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))

    try:
        r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0, decode_responses=True)

        result_key = f"job:{job_id}:result"
        result_json = r.get(result_key)

        if result_json:
            return {
                "job_id": job_id,
                "status": "completed",
                "result": json.loads(result_json)
            }

        return {
            "job_id": job_id,
            "status": "processing",
            "result": None,
            "message": "Job ainda em processamento. Consulte novamente em alguns segundos."
        }

    except Exception as e:
        return {
            "job_id": job_id,
            "status": "failed",
            "error": str(e)
        }


@app.get("/v1/metrics", tags=["Dashboard"],
         summary="Métricas consolidadas de todos os jobs",
         description="""
Retorna estatísticas agregadas de tudo que já foi processado.
Ideal para alimentar dashboards externos (Power BI, Grafana, Metabase).

**Retorna:**
- `total_processed`: total de áudios classificados
- `categories`: contagem por categoria de classificação
- `top_rag_patterns`: Top 5 padrões RAG mais frequentes
""")
def get_metrics():
    import json
    import redis

    REDIS_HOST = os.getenv("REDIS_HOST", "redis-service")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))

    try:
        r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0, decode_responses=True)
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

                if cat not in metrics["categories"]:
                    metrics["categories"][cat] = 0
                metrics["categories"][cat] += 1

                if result.get("rag_match") and result.get("rag_pattern_id"):
                    pattern = result.get("rag_pattern_id")
                    if pattern not in metrics["rag_patterns"]:
                        metrics["rag_patterns"][pattern] = 0
                    metrics["rag_patterns"][pattern] += 1

            except Exception:
                continue

        sorted_rag = dict(sorted(metrics["rag_patterns"].items(), key=lambda item: item[1], reverse=True)[:5])
        metrics["top_rag_patterns"] = sorted_rag

        return metrics

    except Exception as e:
        return {"error": str(e)}


@app.get("/v1/calls", tags=["Auditoria"],
         summary="Histórico recente de chamadas classificadas",
         description="""
Retorna as últimas chamadas processadas com seus detalhes.
Usado pelo Player de Auditoria no Dashboard.

**Parâmetro:** `?limit=50` (padrão) — quantos registros retornar.
""")
def get_calls(limit: int = 50):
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

        calls.reverse()
        return calls[:limit]

    except Exception as e:
        return {"error": str(e)}

@app.delete("/v1/admin/queue", tags=["Admin"],
         summary="Limpar Fila de Processamento",
         description="Esvazia a fila do Redis, cancelando todos os áudios que ainda não começaram a ser processados.")
def clear_queue():
    import redis
    REDIS_HOST = os.getenv("REDIS_HOST", "redis-service")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
    QUEUE_NAME = os.getenv("QUEUE_NAME", "filas:processamento")
    
    try:
        r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0)
        tamanho = r.llen(QUEUE_NAME)
        r.delete(QUEUE_NAME)
        return {"status": "success", "message": f"Fila esvaziada. {tamanho} jobs cancelados."}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.delete("/v1/admin/records", tags=["Admin"],
         summary="Limpar Histórico de Classificações",
         description="Remove todos os resultados de `job:*:result` do Redis. Zera o Dashboard e a aba de Auditoria.")
def clear_records():
    import redis
    REDIS_HOST = os.getenv("REDIS_HOST", "redis-service")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
    
    try:
        r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0, decode_responses=True)
        keys = r.keys("job:*:result")
        if keys:
            r.delete(*keys)
        return {"status": "success", "message": f"{len(keys)} registros de auditoria apagados. Dashboard zerado."}
    except Exception as e:
        return {"status": "error", "message": str(e)}
