from fastapi import FastAPI, UploadFile, File, Form, Request, Security, HTTPException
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
    version="4.1.0",
    description="""
## API de Classificação de Chamadas (v4.1)

Classifica automaticamente gravações telefônicas em categorias principais:
- **HUMANO (Atendimento)** - Pessoa real atendeu
- **MÁQUINA (Voicemail/URA)** - Caixa postal ou URA
- **LIGAÇÃO MUDA** - Sem áudio detectado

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
        "service": "CCT Call Classifier API",
        "version": "4.1.0",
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
    import subprocess
    import tempfile
    from fastapi.responses import StreamingResponse, FileResponse
    from fastapi import HTTPException
    
    # Lista de pastas de onde a API e o worker podem ter acesso ao áudio
    pastas_busca = [
        "/tmp/uploads",
        "/app/data",
        "/app/gravações_para_analise",
        "/home/rafael/gravações_para_analise",
        "/app/relatorios" 
    ]
    
    filepath = None
    for base in pastas_busca:
        if os.path.exists(base):
            for root, dirs, files in os.walk(base):
                # Busca exata primeiro
                if filename in files:
                    filepath = os.path.join(root, filename)
                    break
                # Busca por sufixo: arquivos gravados pelo worker têm prefixo UUID_{nome_original}
                matching = [f for f in files if f.endswith(f"_{filename}") or f == filename]
                if matching:
                    filepath = os.path.join(root, matching[0])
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
                # confiança e timestamp
                confidence = result.get("confianca", 0.0)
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

    # 2. Limpa os arquivos físicos (CSVs, Excel e IA Reports) para zerar de fato o motor
    try:
        # Busca recursivamente por CSV, XLSX e MD
        patterns = ["**/*.csv", "*.csv", "**/*.xlsx", "*.xlsx", "**/*.md", "*.md"]
        all_files = []
        for p in patterns:
            all_files.extend(glob.glob(os.path.join(RELATORIOS_DIR, p), recursive=True))
        
        # Remove duplicatas (glob com ** e sem ** pode repetir)
        unique_files = list(set(all_files))
        
        for f in unique_files:
            try:
                os.remove(f)
                deleted_csvs += 1
            except Exception:
                pass
    except Exception as e:
        print(f"Erro ao limpar arquivos: {e}")

    return {"status": "success", "message": f"Base zerada: {deleted_redis} registros Redis e {deleted_csvs} arquivos de relatório apagados."}


@app.post("/v1/admin/rag/rebuild", tags=["Admin"],
         summary="Reconstruir Base de Conhecimento RAG",
         description="Aciona o script de reconstrução do banco vetorial RAG a partir dos áudios organizados da pasta padroes.")
def rebuild_rag():
    import subprocess
    try:
        result = subprocess.run(
            ["python3", "/app/scripts/reconstruir_rag.py", "--modo", "auto"],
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

@app.post("/v1/admin/rag/add", tags=["Admin"],
         summary="Adicionar Padrão RAG Dinamicamente",
         description="Cria a pasta correspondente e injeta os arquivos WAV como amostra do Novo Padrão.")
async def add_rag_pattern(
    nome_padrao: str = Form(..., description="Nome único para este Padrão de IA"),
    categoria: str = Form(..., description="Tipo de Pessoalidade (Desuso prático mas ideal de tracking)"), 
    files: list[UploadFile] = File(...)
):
    import os
    import shutil
    try:
        # Formata o nome para virar um diretorio seguro
        safe_folder_name = nome_padrao.strip().replace(" ", "_")
        dest_dir = f"/app/Audio de atendimento de padrão conhecido/{safe_folder_name}"
        os.makedirs(dest_dir, exist_ok=True)
        
        for upload_file in files:
            file_path = os.path.join(dest_dir, upload_file.filename)
            with open(file_path, "wb") as buffer:
                shutil.copyfileobj(upload_file.file, buffer)
                
        return {"status": "success", "message": f"{len(files)} áudios registrados no padrão '{safe_folder_name}' com sucesso! Não esqueça de Reconstruir a Base."}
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
