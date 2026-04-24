from fastapi import FastAPI, UploadFile, File, Form, Request, Security, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from fastapi.middleware.cors import CORSMiddleware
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
    version="4.2.0",
    description="""
## API de Classificação de Chamadas (v4.2)

Classifica automaticamente gravações telefônicas em categorias principais:
- **HUMANO (Atendimento)** - Pessoa real atendeu
- **MÁQUINA (Voicemail/URA)** - Caixa postal ou URA
- **LIGAÇÃO MUDA** - Sem áudio detectado

### 🧠 Gestão Inteligente RAG (ChromaDB)
O sistema conta com um banco vetorial ativo suportado pelo ChromaDB. A API fornece endpoints gerenciais (`/v1/admin/rag/*`) para administrar o aprendizado da IA, pesquisar padrões em tempo real (Sandbox) e monitorar a saúde do LRU Cache de embeddings para economia de GPU/CPU.

### ⚡ Triagem Rápida para PABX (Endpoint Síncrono)
Para integrações que exigem decisão em **tempo real** (como um PABX transferindo uma ligação), utilize a rota `/v1/audio/triage`. Ela roda as análises físicas, acústicas e LLM na hora e devolve se a linha é `HUMANO` ou `ROBÔ` no ato da requisição.

---

## Autenticação
Clique no botão **Authorize 🔓** acima e insira sua chave API para testar os endpoints.
Em código, envie o header `X-API-Key` em todas as requisições:

```bash
curl -H "X-API-Key: sua-chave-aqui" http://servidor:8000/v1/audio/triage
```
    """,
    docs_url="/docs",
    redoc_url="/redoc"
)

# Configuração do CORS para permitir o Frontend de acessar arquivos e roteamentos
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Em produção, restringir para os domínios do painel
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"]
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

ROTAS_PUBLICAS = ["/", "/docs", "/redoc", "/openapi.json", "/v1/importer/session"]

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

# Instâncias globais Lazy-loaded para a rota de triagem rápida
_triage_classifier = None
_triage_diarizer = None

def get_triage_models():
    """Inicializa os modelos sob demanda apenas quando a rota de triagem for chamada pela primeira vez."""
    global _triage_classifier, _triage_diarizer
    
    # Imports locais para não quebrar a API se o Worker não tiver dependências
    import sys
    sys.path.append("/app/src")
    from classifier_llm import SmartCallClassifier
    from diarization import SpeakerDiarizer
    import logging
    
    if _triage_classifier is None:
        logging.info("Carregando SmartCallClassifier na API para Triagem Rápida...")
        _triage_classifier = SmartCallClassifier(model_size="tiny", device="cpu", use_groq_first=False)
        
    if _triage_diarizer is None:
        logging.info("Carregando SpeakerDiarizer na API para Triagem Rápida...")
        _triage_diarizer = SpeakerDiarizer()
        
    return _triage_classifier, _triage_diarizer

@app.get("/", tags=["Sistema"])
def health_check():
    """✅ Verifica se a API está online. Rota pública, sem autenticação."""
    auth_mode = "autenticação habilitada" if API_SECRET_KEY else "⚠️ sem autenticação (dev mode)"
    return {
        "status": "online",
        "service": "CCT Call Classifier API & RAG Manager",
        "version": "4.2.0",
        "auth": auth_mode
    }

@app.post("/v1/audio/triage", tags=["Classificação em Tempo Real"],
          summary="Triagem Rápida: Robô vs Humano (Síncrono)",
          description="""
Analisa o áudio imediatamente usando a esteira forense completa (Espectral + Diarização + Whisper + LLM Zone Cinza).
Ideal para discadores PABX. **Bloqueia a requisição até terminar (2s a 15s)**.

**Retorno:**
- `id`: Identificador único da análise
- `arquivo`: Nome original do arquivo enviado
- `resultado`: HUMANO, ROBÔ/URA ou INCERTO
- `transcricao`: Texto limpo
- `score`: Número de evidência (- para Humano, + para Robô)
- `motivo`: Justificativa baseada no espectro ou LLM
""")
async def audio_triage(file: UploadFile = File(...)):
    import sys
    import shutil
    import logging
    import traceback
    sys.path.append("/app/src")
    from forensic_analyzer import analyze_file
    
    try:
        classifier, diarizer = get_triage_models()
        
        # Salva o arquivo temporariamente
        temp_dir = "/tmp/uploads"
        os.makedirs(temp_dir, exist_ok=True)
        triage_id = uuid.uuid4().hex
        filename = f"triage_{triage_id[:8]}_{file.filename}"
        filepath = os.path.join(temp_dir, filename)
        
        with open(filepath, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        logging.info(f"Iniciando Triagem Síncrona Forense para {filename}")
        
        # Roda a mesma esteira pesada usada na limpeza do RAG
        ans = analyze_file(filepath, classifier, diarizer)
        
        # Se ocorreu tudo bem, podemos remover o arquivo para não lotar o disco da API
        if os.path.exists(filepath):
            os.remove(filepath)
            
        # Filtra a saída para ficar simples e enxuta para um discador PABX
        return {
            "status": "success",
            "id": triage_id,
            "arquivo": file.filename,
            "resultado": ans.get("nova_classificacao", "ERRO (Ver logs)"),
            "score": ans.get("score_sintetico", 0.0),
            "transcricao": ans.get("transcricao", ""),
            "motivo": ans.get("motivo", "")
        }
        
    except Exception as e:
        error_msg = str(e)
        logging.error(f"Erro na triagem rápida: {error_msg}")
        traceback.print_exc()
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": f"Falha na inferência local: {error_msg}"}
        )

@app.get("/v1/audio/play/{filename}", tags=["Media"], summary="Stream de Áudio para o Player do Front-End")
async def play_audio(filename: str):
    import os
    import glob
    import subprocess
    import tempfile
    from fastapi.responses import StreamingResponse, FileResponse
    from fastapi import HTTPException

    # ── Busca rápida: sempre começa em /tmp/uploads (PVC compartilhado API+Worker) ──
    uploads_dir = "/tmp/uploads"
    filepath = None

    if os.path.isdir(uploads_dir):
        # 1. Exato
        exato = os.path.join(uploads_dir, filename)
        if os.path.exists(exato):
            filepath = exato
        else:
            # 2. Worker grava como UUID_{filename} — busca por sufixo
            matches = glob.glob(os.path.join(uploads_dir, f"*_{filename}"))
            if matches:
                filepath = matches[0]
            else:
                # 3. Qualquer arquivo com o mesmo nome raiz
                matches = glob.glob(os.path.join(uploads_dir, f"*{filename}*"))
                if matches:
                    filepath = matches[0]

    # ── Fallback: demais pastas legacy (raramente usadas) ─────────────────────────
    if not filepath:
        for base in ["/app/data", "/app/relatorios"]:
            if not os.path.isdir(base):
                continue
            for root, _, files in os.walk(base):
                for f in files:
                    if f == filename or f.endswith(f"_{filename}"):
                        filepath = os.path.join(root, f)
                        break
                if filepath:
                    break
            if filepath:
                break

    if not filepath:
        raise HTTPException(status_code=404, detail=f"Arquivo de áudio '{filename}' não encontrado.")


    # Converte para PCM WAV (suportado por todos os browsers) via ffmpeg
    # Arquivos telefônicos geralmente são ADPCM, GSM ou G711 — não suportados nativamente pelo Chrome
    try:
        # Cria arquivo temporário para a versão PCM
        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp_path = tmp.name
        tmp.close()
        
        result = subprocess.run(
            ["ffmpeg", "-y", "-i", filepath,
             "-ar", "8000", "-ac", "1", "-acodec", "pcm_s16le",
             tmp_path],
            capture_output=True, timeout=15
        )
        
        if result.returncode == 0 and os.path.exists(tmp_path):
            def iterfile():
                with open(tmp_path, "rb") as f:
                    yield from f
                # Cleanup
                try:
                    os.unlink(tmp_path)
                except:
                    pass
            
            return StreamingResponse(
                iterfile(),
                media_type="audio/wav",
                headers={"Content-Disposition": f"inline; filename={filename}"}
            )
    except Exception:
        pass  # Se ffmpeg falhar, serve o arquivo original
    
    # Fallback: serve o arquivo original sem conversão
    return FileResponse(filepath, media_type="audio/wav")


@app.post("/v1/classify", response_model=JobResponse, tags=["Classificação em Lote"],
          summary="Enviar áudio para classificação Assíncrona via Fila (Redis)",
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
async def classify_audio(file: UploadFile = File(...), batch_name: str = Form("Lote_Unico")):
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
            "batch_name": batch_name,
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
    import csv
    import glob

    REDIS_HOST = os.getenv("REDIS_HOST", "redis-service")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
    RELATORIOS_DIR = "/app/relatorios"

    categories = {}
    rag_patterns = {}
    seen_files = set()

    # FONTE 1: Redis (jobs recentes em tempo real)
    try:
        r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0, decode_responses=True)
        keys = r.keys("job:*:result")
        for key in keys:
            try:
                result = json.loads(r.get(key))
                filename = result.get("arquivo") or result.get("original_filename", "")
                if filename:
                    seen_files.add(filename)
                cat = result.get("classificacao") or result.get("classificacao_final", "DESCONHECIDO")
                categories[cat] = categories.get(cat, 0) + 1
                padrao = result.get("padrao_rag") or result.get("rag_pattern_id")
                if padrao:
                    rag_patterns[padrao] = rag_patterns.get(padrao, 0) + 1
            except Exception:
                continue
    except Exception:
        pass

    # FONTE 2: CSVs físicos de relatórios (histórico permanente, sobrevive a restarts)
    try:
        csv_files = glob.glob(f"{RELATORIOS_DIR}/**/*.csv", recursive=True) + \
                    glob.glob(f"{RELATORIOS_DIR}/*.csv")
        for csv_path in csv_files:
            try:
                with open(csv_path, "r", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        # Normaliza o nome do arquivo (vários formatos de CSV)
                        filename = row.get("arquivo") or row.get("Arquivo") or ""
                        if filename and filename in seen_files:
                            continue  # Evita duplicatas com Redis
                        if filename:
                            seen_files.add(filename)

                        # Detecta a classificação em múltiplos formatos de CSV:
                        # 1. Formato Worker: coluna 'classificacao'
                        # 2. Formato Auditoria Humana: coluna 'nova_classificacao' ou 'classificacao_original'
                        # 3. Formato Auditoria RAG: coluna 'veredicto' (ROBÔ? / HUMANO)
                        cat = (row.get("classificacao") or
                               row.get("Classificação") or
                               row.get("nova_classificacao") or
                               row.get("classificacao_original") or
                               row.get("classificacao_final") or "")

                        # Normaliza o veredicto da auditoria RAG para categorias padrão
                        if not cat:
                            veredicto = row.get("veredicto", "")
                            if "ROBÔ" in str(veredicto).upper() or "ROBO" in str(veredicto).upper():
                                cat = "ATENDIMENTO DE MÁQUINA"
                            elif "HUMANO" in str(veredicto).upper():
                                cat = "ATENDIMENTO HUMANO"

                        if cat:
                            categories[cat] = categories.get(cat, 0) + 1

                        padrao = row.get("padrao_rag") or row.get("Padrão RAG") or row.get("rag_pattern_id") or row.get("padrao", "")
                        if padrao and str(padrao).strip() and str(padrao).strip() != "nan":
                            rag_patterns[padrao] = rag_patterns.get(padrao, 0) + 1
            except Exception:
                continue
    except Exception:
        pass


    total = sum(categories.values())
    sorted_rag = dict(sorted(rag_patterns.items(), key=lambda item: item[1], reverse=True)[:5])

    return {
        "total_processed": total,
        "categories": categories,
        "rag_patterns": rag_patterns,
        "top_rag_patterns": sorted_rag
    }


@app.post("/v1/reports/export_csv", tags=["Relatórios"],
         summary="Exportar Resultados de um Lote para CSV",
         description="Gera um CSV consolidado com base nos jobs do Redis filtrados por batch_name.")
def export_csv_report(batch_name: str):
    import json
    import redis
    import csv
    import os
    from datetime import datetime
    
    REDIS_HOST = os.getenv("REDIS_HOST", "redis-service")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
    
    try:
        r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0, decode_responses=True)
        keys = r.keys("job:*:result")
        
        results = []
        for key in keys:
            try:
                res = json.loads(r.get(key))
                if res.get("batch_name") == batch_name:
                    results.append(res)
            except Exception:
                continue

        if not results:
            return {"status": "error", "message": f"Nenhum resultado encontrado para o lote '{batch_name}' no banco em cache."}
            
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        sanitized_batch = "".join(c for c in batch_name if c.isalnum() or c in ('_', '-'))
        csv_name = f"relatorio_{sanitized_batch}_{timestamp}.csv"
        csv_path = os.path.join("/app/relatorios", csv_name)
        
        os.makedirs(os.path.dirname(csv_path), exist_ok=True)
        
        fieldnames = ['arquivo', 'classificacao', 'detalhes', 'transcricao', 'transcricao_original', 'caminho_completo', 'duracao', 'rms', 'is_beep', 'num_speakers', 'trocas_turno']
        
        with open(csv_path, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames, extrasaction='ignore')
            writer.writeheader()
            for row in results:
                writer.writerow(row)
                
        return {"status": "success", "message": f"Relatório do lote '{batch_name}' gerado com sucesso!", "csv_name": csv_name}
    except Exception as e:
        return {"status": "error", "message": str(e)}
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
                # job_id: pode estar no payload ou extraído da chave Redis
                job_id = result.get("job_id") or key.split(":")[1]
                # filename: worker salva como 'arquivo' ou 'original_filename'
                filename = result.get("arquivo") or result.get("original_filename", "N/A")
                # classificacao: worker salva como 'classificacao' ou 'classificacao_final'
                cat = result.get("classificacao") or result.get("classificacao_final", "DESCONHECIDO")
                # duracao: worker salva como 'duracao' ou 'duracao_segundos'
                duracao = result.get("duracao") or result.get("duracao_segundos", 0)
                # transcricao: worker salva como 'transcricao' ou 'transcricao_formatada'
                transcricao = result.get("transcricao") or result.get("transcricao_formatada", "Sem transcrição.")
                # confiança e timestamp — converte string ("ALTA"/"MEDIA"/"BAIXA") para float
                _confianca_raw = result.get("confianca", "")
                _confianca_map = {"ALTA": 1.0, "ALTA/FISICA": 1.0, "MAQUINA/FÍSICO": 1.0,
                                  "MEDIA": 0.5, "MÉDIA": 0.5,
                                  "BAIXA": 0.25}
                if isinstance(_confianca_raw, (int, float)):
                    confidence = float(_confianca_raw)
                else:
                    confidence = _confianca_map.get(str(_confianca_raw).strip().upper(), 0.0)
                ts = result.get("timestamp_fim", "")
                hora = ts.split("T")[1][:5] if ts and "T" in ts else ""

                calls.append({
                    "id": job_id,
                    "filename": filename,
                    "cat": cat,
                    "dur": f"{float(duracao):.1f}s",
                    "confidence": confidence,
                    "time": hora,
                    "transcript": transcricao,
                    "detalhes": result.get("detalhes", ""),
                    "metodo": result.get("metodo", ""),
                    "padrao_rag": result.get("padrao_rag", ""),
                    "caminho_completo": result.get("caminho_completo", ""),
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
         description="Remove resultados do Redis e apaga CSVs físicos de relatórios gravados para realmente zerar o Dashboard.")
def clear_records():
    import redis
    import glob
    import os
    REDIS_HOST = os.getenv("REDIS_HOST", "redis-service")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
    RELATORIOS_DIR = "/app/relatorios"
    
    deleted_redis = 0
    deleted_csvs = 0

    # 1. Limpa o Redis
    try:
        r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0, decode_responses=True)
        keys = r.keys("job:*:result")
        if keys:
            r.delete(*keys)
            deleted_redis = len(keys)
    except Exception as e:
        print(f"Erro ao limpar Redis: {e}")

    # 2. Limpa os CSVs físicos para zerar de fato o motor híbrido das métricas
    try:
        csv_files = glob.glob(f"{RELATORIOS_DIR}/**/*.csv", recursive=True) + glob.glob(f"{RELATORIOS_DIR}/*.csv")
        for f in csv_files:
            try:
                os.remove(f)
                deleted_csvs += 1
            except Exception:
                pass
    except Exception as e:
        print(f"Erro ao limpar CSVs: {e}")

    return {"status": "success", "message": f"Base zerada: {deleted_redis} registros Redis e {deleted_csvs} relatórios CSV apagados."}


@app.post("/v1/admin/rag/rebuild", tags=["Admin"],
         summary="Reconstruir Base de Conhecimento RAG",
         description="Aciona o script de reconstrução do banco vetorial RAG a partir dos áudios organizados da pasta padroes.")
def rebuild_rag():
    import subprocess
    try:
        cwd_path = "/app" if os.path.exists("/app") else "."
        script_path = "/app/scripts/reconstruir_rag.py" if os.path.exists("/app/scripts/reconstruir_rag.py") else "scripts/reconstruir_rag.py"
        pasta_padroes = "/app/Audio de atendimento de padrão conhecido" if os.path.exists("/app/Audio de atendimento de padrão conhecido") else "Audio de atendimento de padrão conhecido"
        
        result = subprocess.run(
            ["python3", script_path, "--modo", "auto", "--pasta", pasta_padroes],
            cwd=cwd_path,
            capture_output=True, text=True, check=True
        )
        return {"status": "success", "message": "Base de Conhecimento Reconstruída com Sucesso!", "logs": result.stdout}
    except subprocess.CalledProcessError as e:
        return {"status": "error", "message": f"Erro ao reconstruir RAG: {e}", "logs": e.stderr}
    except Exception as e:
         return {"status": "error", "message": f"Erro inesperado: {str(e)}"}

@app.post("/v1/admin/rag/rollback", tags=["Admin"],
         summary="Restaurar Backup do RAG",
         description="Restaura o último backup da base vetorial do RAG criado no momento da última reconstrução.")
def rollback_rag():
    import os
    import shutil
    try:
        # Caminhos dos arquivos dentro do Docker
        rag_file = "/app/data/vector_store.json"
        backup_file = rag_file + ".backup"
        
        if not os.path.exists(backup_file):
            return {"status": "error", "message": "Nenhum backup anterior foi encontrado no sistema."}
            
        # Move o arquivo atual caso queira como um backup temporário de segurança, 
        # mas a exigência básica é restaurar o original:
        shutil.copy2(backup_file, rag_file)
        
        return {"status": "success", "message": "Backup restaurado com sucesso! A base retornou ao estado anterior."}
    except Exception as e:
         return {"status": "error", "message": f"Erro inesperado durante a restauração: {str(e)}"}

# Estado Global para acompanhamento do build no frontend
rag_job_status = {
    "is_building": False,
    "last_message": "Aguardando",
    "last_return_code": None
}

@app.get("/v1/admin/rag/job_status", tags=["Admin"], summary="Consultar status da reconstrução")
def get_rag_job_status():
    return rag_job_status

@app.post("/v1/admin/rag/add", tags=["Admin"],
         summary="Adicionar Padrão RAG Dinamicamente",
         description="Cria a pasta correspondente e injeta automaticamente os arquivos WAV na base vetorial.")
async def add_rag_pattern(
    nome_padrao: str = Form(..., description="Nome único para este Padrão de IA"),
    categoria: str = Form(..., description="Tipo de Pessoalidade"), 
    files: list[UploadFile] = File(...),
    background_tasks: BackgroundTasks = None
):
    import os
    import shutil
    import subprocess
    try:
        # Formata o nome para virar um diretorio seguro
        safe_folder_name = nome_padrao.strip().replace(" ", "_")
        
        base_dir = "/app/Audio de atendimento de padrão conhecido" if os.path.exists("/app") else "Audio de atendimento de padrão conhecido"
        dest_dir = f"{base_dir}/{safe_folder_name}"
        os.makedirs(dest_dir, exist_ok=True)
        
        # Salva a categoria para que o RAG Builder possa absorver
        import json
        with open(os.path.join(dest_dir, "metadata.json"), "w") as f:
            json.dump({"categoria": categoria}, f)
        
        for upload_file in files:
            file_path = os.path.join(dest_dir, upload_file.filename)
            with open(file_path, "wb") as buffer:
                shutil.copyfileobj(upload_file.file, buffer)
                
        def run_rebuild():
            global rag_job_status
            rag_job_status["is_building"] = True
            rag_job_status["last_message"] = "Iniciada a extração de métricas acústicas..."
            
            cwd_path = "/app" if os.path.exists("/app") else "."
            script_path = "/app/scripts/reconstruir_rag.py" if os.path.exists("/app/scripts/reconstruir_rag.py") else "scripts/reconstruir_rag.py"
            print(f"🔄 Iniciando reconstrução do RAG em background para a pasta: {safe_folder_name}")
            result = subprocess.run(
                ["python3", script_path, "--modo", "auto", "--pasta", base_dir, "--force_padrao", safe_folder_name],
                cwd=cwd_path,
                capture_output=True, text=True, check=False
            )
            
            rag_job_status["is_building"] = False
            rag_job_status["last_return_code"] = result.returncode
            
            if result.stdout:
                print(result.stdout)
            if result.stderr:
                print(f"⚠️ Erros/Avisos na reconstrução RAG:\n{result.stderr}")
            print(f"✅ Reconstrução RAG em background finalizada (código: {result.returncode})")
            
        # Adiciona à fila do FastAPI
        if background_tasks:
            background_tasks.add_task(run_rebuild)
                
        return {"status": "success", "message": f"{len(files)} áudios registrados. A injeção na base vetorial '{safe_folder_name}' está ocorrendo em 2º plano!"}
    except Exception as e:
         return {"status": "error", "message": f"Erro inesperado: {str(e)}"}
         
@app.post("/v1/admin/relatorios/review", tags=["Admin"],
         summary="Gerar Relatórios de IA",
         description="Aciona o AI Reviewer para o lote especificado.")
def ai_reviewer(csv_name: str):
    import subprocess
    import os
    try:
        csv_path = os.path.join("/app/relatorios", csv_name)
        if not os.path.exists(csv_path):
            return {"status": "error", "message": "CSV não encontrado."}
        
        result = subprocess.run(
            ["python3", "/app/scripts/ai_reviewer.py", csv_path],
            capture_output=True, text=True, check=True
        )
        return {"status": "success", "message": "Análise Concluída! Relatórios gerados.", "logs": result.stdout}
    except subprocess.CalledProcessError as e:
        return {"status": "error", "message": f"Erro ao processar relatório IA: {e}", "logs": e.stderr}
    except Exception as e:
         return {"status": "error", "message": f"Erro inesperado: {str(e)}"}

@app.post("/v1/admin/rag/clean", tags=["Admin"],
         summary="Executar Limpeza Guiada RAG via WAVs",
         description="Localiza arquivos WAV submetidos na pasta de padrões RAG e os isola na quarentena vetorial.")
async def clean_rag(files: list[UploadFile] = File(...)):
    import os
    import shutil
    try:
        # Ponto central do repositório do RAG
        base_rag_dir = "/app/Audio de atendimento de padrão conhecido"
        quarentena_dir = "/app/quarentena_humanos/limpeza_manual"
        os.makedirs(quarentena_dir, exist_ok=True)
        
        exilados = []
        nao_encontrados = []
        
        for upload_file in files:
            file_name = upload_file.filename
            file_found = False
            
            # Varrer todas as pastas de padroes pra achar o arquivo culpado
            for root, dirs, subfiles in os.walk(base_rag_dir):
                if file_name in subfiles:
                    src_path = os.path.join(root, file_name)
                    dst_path = os.path.join(quarentena_dir, file_name)
                    shutil.move(src_path, dst_path)
                    
                    folder_name = os.path.basename(root)
                    exilados.append({"arquivo": file_name, "origem": folder_name})
                    
                    file_found = True
                    # Assumimos que o nome do arquivo é unico na base RAG
                    break
            
            if not file_found:
                nao_encontrados.append(file_name)
                
        # Construir o Dicionario de Log
        log_msg = f"Auditoria Vetorial Finalizada.\n-> Arquivos Banidos: {len(exilados)}\n"
        if nao_encontrados:
            log_msg += f"-> Não encontrados na Base RAG (verifique se já foram apagados ou o nome): {len(nao_encontrados)}\n"
            
        return {"status": "success", "message": f"{len(exilados)} arquivos banidos para a quarentena com sucesso!", "logs": log_msg, "exilados": exilados, "nao_encontrados": nao_encontrados}
    except Exception as e:
        return {"status": "error", "message": str(e)}


# ==============================================================================
# NOVOS ENDPOINTS RAG — v4.2 (Padrões, Sandbox, Reset, Cache)
# ==============================================================================

@app.get("/v1/admin/rag/patterns", tags=["Admin"],
         summary="Listar Padrões Ativos no ChromaDB",
         description="Retorna todos os padrões vetorizados, agrupados por nome de padrão com contagem de chunks.")
def list_rag_patterns():
    import sys
    sys.path.append("/app/src")
    try:
        from rag_search import RagSearchEngine, CHROMA_DB_PATH, COLLECTION_NAME

        rag = RagSearchEngine()

        if rag._use_fallback:
            # JSON legado
            patterns = [
                {
                    "padrao": item.get("padrao", "sem_nome"),
                    "categoria": item.get("classificacao", ""),
                    "origem": item.get("origem", "json_legado"),
                    "vetores": 1,
                }
                for item in rag._fallback_kb
            ]
            return {"patterns": patterns, "total": len(patterns), "backend": "json_legado"}

        # ChromaDB — agrupa chunks pelo nome do padrão
        results = rag.collection.get(include=["metadatas"])
        patterns_map: dict = {}
        for meta in results.get("metadatas", []):
            padrao = meta.get("padrao", "sem_nome")
            if padrao not in patterns_map:
                patterns_map[padrao] = {
                    "padrao": padrao,
                    "categoria": meta.get("classificacao", ""),
                    "origem": meta.get("origem", ""),
                    "vetores": 0,
                }
            patterns_map[padrao]["vetores"] += 1

        patterns = sorted(patterns_map.values(), key=lambda x: x["vetores"], reverse=True)
        return {"patterns": patterns, "total": len(patterns), "backend": "chromadb"}

    except Exception as e:
        return {"status": "error", "message": str(e), "patterns": [], "total": 0}


class TestSearchRequest(BaseModel):
    text: str
    threshold: float = 0.82
    n_results: int = 3


@app.post("/v1/admin/rag/test_search", tags=["Admin"],
          summary="Testar Busca Semântica (Sandbox)",
          description="Cola uma transcrição e vê quais padrões são ativados com seus scores de similaridade.")
def test_rag_search(body: TestSearchRequest):
    import sys
    sys.path.append("/app/src")
    try:
        from rag_search import RagSearchEngine

        rag = RagSearchEngine()
        matches = []
        best_score = 0.0

        if not rag._use_fallback and rag.collection is not None and rag.collection.count() > 0:
            # Busca direta no ChromaDB para obter múltiplos resultados
            query_vec = rag.get_embedding(body.text)
            if query_vec:
                n = min(body.n_results, rag.collection.count())
                results = rag.collection.query(
                    query_embeddings=[query_vec],
                    n_results=n,
                    include=["documents", "metadatas", "distances"],
                )
                if results["ids"] and results["ids"][0]:
                    for i in range(len(results["ids"][0])):
                        distance = results["distances"][0][i]
                        score = float(1.0 - distance / 2.0)
                        if score > best_score:
                            best_score = score
                        meta = results["metadatas"][0][i]
                        matches.append({
                            "padrao": meta.get("padrao", ""),
                            "classificacao": meta.get("classificacao", ""),
                            "score": round(score, 4),
                            "texto_chunk": results["documents"][0][i][:300],
                        })
                    # Ordena do maior para o menor score
                    matches.sort(key=lambda x: x["score"], reverse=True)
        else:
            # Fallback JSON: retorna o melhor resultado único
            match, score = rag.search(body.text, threshold=body.threshold)
            best_score = score
            if match:
                matches.append({
                    "padrao": match.get("padrao", ""),
                    "classificacao": match.get("classificacao", ""),
                    "score": round(score, 4),
                    "texto_chunk": match.get("texto", "")[:300],
                })

        return {
            "matches": matches,
            "best_score": round(best_score, 4),
            "threshold": body.threshold,
            "acima_threshold": [m for m in matches if m["score"] >= body.threshold],
        }

    except Exception as e:
        return {"status": "error", "message": str(e), "matches": [], "best_score": 0.0}


@app.delete("/v1/admin/rag/reset", tags=["Admin"],
            summary="Zerar Base Vetorial (IRREVERSÍVEL)",
            description="Apaga TODOS os vetores do ChromaDB. Use somente quando a base estiver irrecuperável.")
def reset_rag_base():
    import sys
    sys.path.append("/app/src")
    try:
        import chromadb
        from rag_search import CHROMA_DB_PATH, COLLECTION_NAME

        if not os.path.isdir(CHROMA_DB_PATH):
            return {"status": "error", "message": "ChromaDB não encontrado no caminho configurado."}

        client = chromadb.PersistentClient(path=CHROMA_DB_PATH)

        # Conta quantos vetores existiam antes
        try:
            col = client.get_collection(name=COLLECTION_NAME)
            count_antes = col.count()
            client.delete_collection(name=COLLECTION_NAME)
        except Exception:
            count_antes = 0

        # Recria a coleção vazia com os mesmos parâmetros HNSW
        client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine", "hnsw:construction_ef": 200, "hnsw:M": 32},
        )

        # AGORA É PRECISO ZERAR TAMBÉM O JSON, senão o script Incremental ressuscita os dados!
        json_path = "/app/data/vector_store.json"
        if os.path.exists(json_path):
            try:
                # Faz um último backup manual antes de aniquilar
                import shutil
                import json
                shutil.copy(json_path, json_path + ".bkp_zerado")
                # Zera o arquivo JSON original
                with open(json_path, 'w', encoding='utf-8') as f:
                    # Inicializando com array vazio para garantir que o _carregar_base_existente comece do zero real
                    json.dump([], f)
            except Exception as e_json:
                print(f"Erro ao zerar o JSON: {e_json}")

        return {
            "status": "success",
            "message": f"Base COMPLETAMENTE zerada (Chroma e JSON). {count_antes} vetores removidos. Execute a Reconstrução Completa para recriar.",
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.get("/v1/admin/rag/cache_stats", tags=["Admin"],
         summary="Estatísticas do Cache LRU (Embeddings + Buscas)",
         description="Retorna hit rate, tamanho e TTL dos caches em memória do motor RAG.")
def get_rag_cache_stats():
    import sys
    sys.path.append("/app/src")
    try:
        from rag_search import _embedding_cache, _query_cache

        emb = _embedding_cache.stats()
        qry = _query_cache.stats()

        total_hits = emb["hits"] + qry["hits"]
        total_misses = emb["misses"] + qry["misses"]
        total = total_hits + total_misses
        taxa = round((total_hits / total * 100), 1) if total > 0 else 0.0

        return {
            "hits": total_hits,
            "misses": total_misses,
            "taxa_hit_%": taxa,
            "cache_embeddings": {
                "tamanho": emb["cached_items"],
                "capacidade": emb["max_size"],
                "ttl_s": emb["ttl_seconds"],
                "hits": emb["hits"],
                "misses": emb["misses"],
                "hit_rate_pct": emb["hit_rate_pct"],
            },
            "cache_buscas": {
                "tamanho": qry["cached_items"],
                "capacidade": qry["max_size"],
                "ttl_s": qry["ttl_seconds"],
                "hits": qry["hits"],
                "misses": qry["misses"],
                "hit_rate_pct": qry["hit_rate_pct"],
            },
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.delete("/v1/admin/rag/pattern/{nome_padrao}", tags=["Admin"],
            summary="Excluir Padrão Específico do ChromaDB",
            description="""
Remove **todos os vetores** de um padrão específico pelo nome, sem afetar os demais padrões.
Ideal para remover um padrão problemático sem precisar reconstruir a base inteira.

**Após excluir:** o padrão some imediatamente das buscas (sem necessidade de rebuild).
Para excluir também os arquivos físicos, use a **Higienização** em seguida.
""")
def delete_rag_pattern(nome_padrao: str):
    import sys
    import shutil
    sys.path.append("/app/src")
    try:
        from rag_search import RagSearchEngine, _query_cache

        rag = RagSearchEngine()

        vetores_removidos = 0
        if not rag._use_fallback and rag.collection is not None:
            # Busca todos os IDs de vetores que pertencem a este padrão no ChromaDB
            results = rag.collection.get(
                where={"padrao": nome_padrao},
                include=["metadatas"],
            )
            ids_para_remover = results.get("ids", [])
            if ids_para_remover:
                rag.collection.delete(ids=ids_para_remover)
                vetores_removidos = len(ids_para_remover)
                # Invalida o cache de queries
                _query_cache.clear()

        # ── EXCLUSÃO PERMANENTE: apaga a pasta física dos áudios ──────────────
        # Sem isso, o rebuild ressuscita o padrão varrendo o disco
        safe_folder_name = nome_padrao.replace(" ", "_")
        base_dir = "/app/Audio de atendimento de padrão conhecido" if os.path.exists("/app") else "Audio de atendimento de padrão conhecido"
        pasta_fisica = os.path.join(base_dir, safe_folder_name)

        pasta_removida = False
        if os.path.exists(pasta_fisica):
            shutil.rmtree(pasta_fisica)
            pasta_removida = True

        # ── Atualiza backup JSON removendo o padrão ────────────────────────────
        import json
        json_path = "/app/data/vector_store.json" if os.path.exists("/app") else "data/vector_store.json"
        if os.path.exists(json_path):
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    rag_data = json.load(f)
                rag_data = [item for item in rag_data if item.get("padrao") != nome_padrao]
                with open(json_path, "w", encoding="utf-8") as f:
                    json.dump(rag_data, f, ensure_ascii=False, indent=2)
            except Exception:
                pass

        if vetores_removidos == 0 and not pasta_removida:
            return {
                "status": "error",
                "message": f"Padrão '{nome_padrao}' não encontrado no ChromaDB nem no disco físico.",
            }

        return {
            "status": "success",
            "message": f"Padrão '{nome_padrao}' removido permanentemente. {vetores_removidos} vetores excluídos do ChromaDB e pasta física {'apagada' if pasta_removida else 'não encontrada'}.",
            "vetores_removidos": vetores_removidos,
            "pasta_fisica_removida": pasta_removida,
        }

    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.post("/v1/admin/rag/cache_clear", tags=["Admin"],
          summary="Limpar Cache LRU do RAG",
          description="Esvazia os caches de embeddings e buscas sem reiniciar o serviço.")
def clear_rag_cache():
    import sys
    sys.path.append("/app/src")
    try:
        from rag_search import _embedding_cache, _query_cache

        _embedding_cache.clear()
        _query_cache.clear()
        return {"status": "success", "message": "Cache LRU limpo. Próximas buscas irão diretamente ao ChromaDB."}
    except Exception as e:
        return {"status": "error", "message": str(e)}


# ==============================================================================
# MÓDULO IMPORTADOR — Integração com Plataforma de Monitoramento
# ==============================================================================

class GravacaoItem(BaseModel):
    id: str
    uniqueid: str

class ImportSessionPayload(BaseModel):
    base_url: str        # Ex: "https://172.28.19.202" — extraído automaticamente da URL do Chrome
    cookies: dict        # Cookies da sessão autenticada do analista
    gravacoes: list[GravacaoItem]

IMPORTER_REDIS_KEY = "importer:sessao_ativa"
IMPORTER_TTL_SECONDS = 1800  # 30 minutos

def _get_redis():
    """Retorna conexão Redis reutilizando as variáveis de ambiente padrão."""
    import redis
    host = os.getenv("REDIS_HOST", "redis")
    port = int(os.getenv("REDIS_PORT", 6379))
    return redis.Redis(host=host, port=port, db=0, decode_responses=True)


@app.post("/v1/importer/session", tags=["Importador"],
          summary="Receber sessão extraída pelo extrator_helper.py",
          description="""
Recebe os cookies da sessão autenticada do analista, a URL base da plataforma e a lista
de gravações detectadas na tabela. Armazena no Redis por 30 minutos.

Chamado pelo script `scripts/extrator_helper.py` que roda na máquina do analista.
""")
def importer_receive_session(payload: ImportSessionPayload):
    import json
    try:
        r = _get_redis()
        sessao = {
            "base_url":  payload.base_url,
            "cookies":   payload.cookies,
            "gravacoes": [g.dict() for g in payload.gravacoes],
            "total":     len(payload.gravacoes),
            "recebido_em": datetime.now().isoformat(),
            "status_jobs": {}   # uniqueid → job_id (preenchido ao iniciar downloads)
        }
        r.setex(IMPORTER_REDIS_KEY, IMPORTER_TTL_SECONDS, json.dumps(sessao))
        return {
            "status": "success",
            "message": f"{len(payload.gravacoes)} gravações recebidas e prontas para importar. Acesse a aba '📥 Importar da Plataforma' no CCT.",
            "total": len(payload.gravacoes),
            "expira_em_minutos": IMPORTER_TTL_SECONDS // 60
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})


@app.get("/v1/importer/status", tags=["Importador"],
         summary="Consultar gravações pendentes de importação",
         description="Retorna a sessão de importação ativa (se houver) com a lista de gravações e status dos jobs.")
def importer_get_status():
    import json
    try:
        r = _get_redis()
        raw = r.get(IMPORTER_REDIS_KEY)
        if not raw:
            return {"status": "empty", "message": "Nenhuma sessão de importação ativa. Rode o extrator_helper.py primeiro.", "total": 0}
        sessao = json.loads(raw)
        ttl = r.ttl(IMPORTER_REDIS_KEY)
        return {
            "status": "ready",
            "total": sessao.get("total", 0),
            "base_url": sessao.get("base_url", ""),
            "recebido_em": sessao.get("recebido_em", ""),
            "expira_em_segundos": ttl,
            "gravacoes": sessao.get("gravacoes", []),
            "status_jobs": sessao.get("status_jobs", {})
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})


@app.post("/v1/importer/start", tags=["Importador"],
          summary="Iniciar download e classificação das gravações importadas",
          description="""
Lê a sessão ativa no Redis, baixa cada gravação usando os cookies do analista
e enfileira cada arquivo para classificação (mesmo fluxo do upload manual).

**Processo:**
1. Baixa o .wav via requests com os cookies da sessão
2. Salva em /tmp/uploads/
3. Enfileira no Redis (filas:processamento) para o Worker classificar

Retorna imediatamente com a lista de job_ids criados.
""")
def importer_start_download(background_tasks: BackgroundTasks, batch_name: str = "Importacao_Plataforma"):
    import json
    try:
        r = _get_redis()
        raw = r.get(IMPORTER_REDIS_KEY)
        if not raw:
            return JSONResponse(
                status_code=404,
                content={"status": "error", "message": "Nenhuma sessão ativa. Rode o extrator_helper.py primeiro."}
            )
        sessao = json.loads(raw)
        gravacoes = sessao.get("gravacoes", [])
        base_url  = sessao.get("base_url", "")
        cookies   = sessao.get("cookies", {})

        if not gravacoes:
            return {"status": "error", "message": "Sessão não contém gravações."}

        # Agenda o download em background para não bloquear a resposta HTTP
        background_tasks.add_task(
            _executar_downloads_em_background,
            gravacoes=gravacoes,
            base_url=base_url,
            cookies=cookies,
            batch_name=batch_name,
            redis_key=IMPORTER_REDIS_KEY
        )

        return {
            "status": "started",
            "message": f"Download de {len(gravacoes)} gravação(ões) iniciado em background. Acompanhe na aba de Auditoria.",
            "total": len(gravacoes),
            "batch_name": batch_name
        }

    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})


def _executar_downloads_em_background(
    gravacoes: list,
    base_url: str,
    cookies: dict,
    batch_name: str,
    redis_key: str
):
    """
    Função executada em background pelo FastAPI.
    Faz o download de cada gravação e enfileira no Redis para o Worker classificar.
    Não usa Playwright — só requests com os cookies da sessão copiados pelo analista.
    """
    import json
    import shutil
    import requests as req
    req.packages.urllib3.disable_warnings()

    r = _get_redis()
    QUEUE_NAME = os.getenv("QUEUE_NAME", "filas:processamento")
    temp_dir   = "/tmp/uploads"
    os.makedirs(temp_dir, exist_ok=True)

    status_jobs = {}

    for grav in gravacoes:
        id_audio = grav.get("id", "")
        uniqueid = grav.get("uniqueid", "")

        download_url = f"{base_url}/application/audio_download?id={id_audio}&uniqueid={uniqueid}"
        filename     = f"{uniqueid}.wav"
        job_id       = str(uuid.uuid4())
        filepath     = os.path.join(temp_dir, f"{job_id}_{filename}")

        try:
            resp = req.get(download_url, cookies=cookies, verify=False, timeout=30, stream=True)

            if resp.status_code == 200:
                with open(filepath, "wb") as f:
                    shutil.copyfileobj(resp.raw, f)

                # Enfileira para o Worker (mesmo payload do upload manual)
                job_payload = {
                    "job_id":            job_id,
                    "file_path":         filepath,
                    "original_filename": filename,
                    "batch_name":        batch_name,
                    "created_at":        datetime.now().isoformat(),
                    "source":            "importador_plataforma",
                    "uniqueid":          uniqueid
                }
                r.rpush(QUEUE_NAME, json.dumps(job_payload))
                status_jobs[uniqueid] = {"job_id": job_id, "status": "queued"}
            else:
                status_jobs[uniqueid] = {"job_id": None, "status": f"erro_http_{resp.status_code}"}

        except Exception as e:
            status_jobs[uniqueid] = {"job_id": None, "status": f"erro: {str(e)[:80]}"}

    # Atualiza a sessão no Redis com o mapa de status dos jobs
    try:
        raw = r.get(redis_key)
        if raw:
            sessao = json.loads(raw)
            sessao["status_jobs"] = status_jobs
            ttl = r.ttl(redis_key)
            r.setex(redis_key, max(ttl, 300), json.dumps(sessao))
    except Exception:
        pass

