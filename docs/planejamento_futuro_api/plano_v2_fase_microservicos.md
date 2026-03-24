# Plano de Modernização v2.0: API, Microserviços e Kubernetes 🚀

**Status:** Planejamento
**Data:** 16-02-2026
**Objetivo:** Transformar o classificador monolítico em uma plataforma escalável, baseada em API, Containers e Orquestração.

---

## 1. Arquitetura: Quem chama quem? 🤔

Para acabar com a confusão: **A API é o "Cérebro".**

*   **O Discador (Robô)** chama a API para classificar chamadas em tempo real.
*   **O Painel Admin (Você)** chama a API para pedir limpeza ou ver relatórios.

### Fluxo Visual

```mermaid
graph TD
    subgraph CLIENTES ["Quem Consome (Clientes)"]
        CRM[Discador / CRM] -->|POST /classify| API
        DASH[Painel Admin / Dashboard] -->|GET /stats| API
        DASH -->|POST /admin/cleanup| API
    end

    subgraph BACKEND ["Sua Nova Plataforma (API)"]
        API[API Gateway (FastAPI)]
        API -->|1. Enfileira| REDIS[Redis Queue]
        
        REDIS -->|2. Consome| WORKER[Workers (GPU)]
        WORKER -->|3. Salva| DB[(PostgreSQL)]
    end

    subgraph LOGICA ["Seu Código Atual"]
        WORKER --> LIB_FORENSE[src/forensic_analyzer.py]
        WORKER --> LIB_WHISPER[Whisper AI]
    end
```

---

## 2. Nova Arquitetura de Microserviços

A aplicação será dividida em serviços especializados para permitir escalabilidade independente (ex: escalar workers de GPU sem escalar a API).

### Componentes Principais:
1.  **API Gateway (FastAPI)**:
    *   Recebe requisições HTTP (`POST /classify`).
    *   Autenticação (OAuth2 / API Key).
    *   Validação de Input.
    *   Enfileira tarefas no Redis.
    *   Retorna `job_id` para polling ou status.

2.  **Message Broker (Redis)**:
    *   Fila de tarefas (Queue).
    *   Armazena estado volátil do job (Processing, Done, Failed).

3.  **Workers de Processamento (Celery/RQ)**:
    *   Consomem tarefas da fila.
    *   Executam a lógica pesada: Whisper, Pyannote, RAG.
    *   Escaláveis horizontalmente (1 a N nós).
    *   Podem rodar em nós com GPU (Nvidia) ou CPU.

4.  **Banco de Dados (PostgreSQL)**:
    *   Armazenamento persistente de resultados, logs e auditoria.
    *   Tabelas: `calls`, `classifications`, `audits`.

5.  **Storage (S3 / MinIO / Volume K8s)**:
    *   Armazenamento dos arquivos de áudio brutos.
    *   A API recebe o upload -> Salva no Storage -> Worker baixa do Storage.

### 2.1 Concorrência: Script Local vs Escalabilidade K8s (Como funciona o Paralelismo?)

Uma das principais dúvidas na transição é: *"Como o processamento paralelo funciona agora comparado ao `processamento_lote.py` antigo?"*

**Arquitetura Antiga (Script Local - `processamento_lote.py`)**:
*   **Paralelismo Interno (Threads):** O script Python identificava a quantidade de núcleos da máquina local e instanciava múltiplas *threads* internamente (ex: usando 70% da CPU/RAM) para processar N áudios simultaneamente dentro do mesmo processo.
*   **Limitação:** Preso à capacidade de uma única máquina física (Scale Up).

**Nova Arquitetura (Microsserviços + Kubernetes)**:
*   **Worker Singleton:** O código do Worker (`call-classifier-worker`) foi desenhado para ser "burro" em termos de concorrência local. **Um container Docker = Um processo = Um áudio por vez.** Ele extrai o máximo da CPU/GPU para aquele arquivo único e não divide a memória com outras threads.
*   **Escalabilidade Horizontal (HPA - K8s):** O paralelismo não acontece mais dentro do código Python, mas sim **na infraestrutura**. 
    *   A API joga 1.000 chamadas na fila Redis (instantâneo).
    *   Se você quiser processar 10 áudios ao mesmo tempo, você simplesmente "escala" o orquestrador para subir 10 réplicas (pods) do seu Worker Docker, por exemplo: `docker compose up -d --scale worker=10` ou via regras automáticas do HPA do Kubernetes.
    *   As 10 réplicas competem pela fila do Redis simultaneamente, processando os dados 10x mais rápido de forma completamente distribuída.
    *   Quando a fila esvazia, o Kubernetes "mata" (termina) as instâncias não utilizadas, poupando custo de servidor (Scale Out / In).

---

## 2. Design da API (Contrato)

A API será assíncrona para não bloquear o cliente durante o processamento (que leva 10s-40s).

### Endpoints Principais:

#### `POST /v1/classify`
Envia um áudio para classificação.
- **Input:** Arquivo de áudio (Upload) OU URL pré-assinada.
- **Response (202 Accepted):**
  ```json
  {
    "job_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "queued",
    "estimated_time": 30
  }
  ```

#### `GET /v1/jobs/{job_id}`
Consulta o status do processamento.
- **Response (200 OK):**
  ```json
  {
    "job_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "completed",
    "result": {
      "classification": "HUMANO",
      "valid_classifications": [
        "ATENDIMENTO HUMANO", 
        "ATENDIMENTO DE MÁQUINA", 
        "LIGAÇÃO MUDA", 
        "CLIENTE MUDO",
        "ANÚNCIO DE OPERADORA", 
        "ATENDIMENTO DE PADRÃO CONHECIDO"
      ],
      "confidence": 0.98,
      "summary": "Cliente ligou para reclamar de fatura atrasada.",
      "metadata": {
        "transcription": "Alô, quem fala? Gostaria de saber sobre minha fatura...",
        "duration": 15.4,
        "is_beep": false,
        "rag_match": false
      },
      "forensic_analysis": {
         "score": -0.80,
         "verdict": "HUMANO",
         "details": ["Score Baixo", "Alta Variação Tonal", "Turnos > 2"],
         "spectral_data": {"rolloff": 3200, "centroid_std": 1200}
      },
      "timeline": [
        {"time": 0.0, "event": "start"},
        {"time": 2.1, "event": "voice_detected", "speaker": "SPEAKER_01"},
        {"time": 5.4, "event": "interruption", "speaker": "SPEAKER_02"}
      ]
    }
  }
  ```

---

## 3. API de Gestão e Manutenção (Admin API) 🛠️

Além da classificação, as ferramentas de manutenção (scripts) serão expostas como endpoints administrativos protegidos.

#### `POST /v1/admin/rag/rebuild`
Dispara a reconstrução do índice vetorial (RAG).
- **Uso:** Chamar após adicionar novos áudios de exemplo manualmente.
- **Processo:** Roda `scripts/reconstruir_rag.py` em background.

#### `POST /v1/admin/cleanup`
Dispara a limpeza de padrões humanos (Mass Cleanup).
- **Input:** `{"dry_run": false}`
- **Uso:** Executar periodicamente para garantir a saúde do dataset.
- **Processo:** Roda `scripts/mass_cleanup.py` em background (retorna `job_id`).

#### `GET /v1/admin/audit/stats`
Retorna estatísticas de saúde do sistema.
- **Response:**
  ```json
  {
    "total_patterns": 30,
    "rag_vector_count": 1542,
    "last_cleanup": "2026-02-16T10:00:00",
    "quarantine_count": 52
  }
  ```

---

## 4. Containerização (Docker) 🐳

Criaremos imagens Docker otimizadas para cada serviço.

### Estrutura de Dockerfiles:

**`Dockerfile.api`**:
- Base: `python:3.10-slim`
- Instala apenas FastAPI, Pydantic, Redis.
- Leve e rápido de subir.

**`Dockerfile.worker`**:
- Base: `python:3.10` (ou Base Nvidia CUDA se usar GPU).
- Instala ffmpeg, torch, whisper, pyannote.
- Imagem maior (3GB+).

### Docker Compose (Desenvolvimento Local):
```yaml
version: '3.8'
services:
  api:
    build: .
    file: Dockerfile.api
    ports: ["8000:8000"]
    environment:
      - REDIS_URL=redis://redis:6379
  
  worker:
    build: .
    file: Dockerfile.worker
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
  
  redis:
    image: redis:alpine
```

---

## 4. Orquestração com Kubernetes (K8s) ☸️

Para escalar em produção, usaremos K8s.

### Recursos:

1.  **Deployment `api-server`**:
    *   3 réplicas load balanced.
    *   Service ClusterIP + Ingress (Nginx/Traefik).

2.  **Deployment `worker-gpu`**:
    *   Autoscaling (HPA) baseado na métrica `redis_queue_length`.
    *   Se fila > 100, sobe mais pods. Se fila = 0, reduz para 1.
    *   NodeSelector: `accelerator: nvidia-tesla-t4` (para garantir que rode em nós com GPU).

3.  **Persistent Volume Claim (PVC)**:
    *   Para o cache de modelos do HuggingFace (evitar baixar 3GB a cada pod novo).
    *   Mount em `/root/.cache/huggingface`.

4.  **ConfigMap & Secrets**:
    *   Gerenciamento de API Keys (Groq, Gemini) e configurações de threshold.

---

## 5. Comparativo: Workflow Hoje vs Amanhã 🔄

Aqui explicamos como as operações manuais (scripts) se transformam em chamadas de API.

### A. O Relatório (Excel/CSV)
*   **Hoje (Script):** Você roda o script, ele gera um arquivo `.xlsx` na pasta `relatorios/`.
*   **Amanhã (API):** A API salva cada ligação no **Banco de Dados** (PostgreSQL).
    *   **Como ver o relatório?** Você acessa um **Dashboard (Grafana/Streamlit)** que lê do banco em tempo real.
    *   **Vantagem:** Não precisa gerar arquivos. O relatório está sempre pronto e atualizado.

### B. A Limpeza (Manutenção)
*   **Hoje (Script):** Você roda `python mass_cleanup.py` no terminal e vê o progresso.
*   **Amanhã (API):** Você clica num botão "Limpar Base" no seu Painel Admin.
    *   O painel chama `POST /v1/admin/cleanup`.
    *   A API devolve um `job_id`.
    *   Você vê uma barra de progresso no painel consultando o status desse job.

### C. O Retorno da Classificação
*   **Para o Discador (CRM):** Ele só quer saber: "Atendo ou desligo?".
    *   Usa o campo `classification`: Se for `ATENDIMENTO HUMANO`, transfere. Se for `MÁQUINA`, desliga.
*   **Para o Analista (Você):** Você quer saber "Por que decidi isso?".
    *   Usa os campos `metadata`, `timeline` e `forensic_analysis` guardados no banco para auditoria.

---

## 6. Sugestões de Melhoria e Observabilidade 📊

### 1. Monitoramento (Prometheus + Grafana)
- Expor métricas: `processed_calls_total`, `error_rate`, `latency_seconds`.
- Dashboard visual: "Quantas chamadas por minuto?", "Qual a taxa de erro?".

### 2. Tratamento de Fallback Automático
- Se o Worker GPU cair, o sistema deve rotear para Workers CPU automaticamente (mais lento, mas não para).

### 3. CI/CD (GitHub Actions)
- Push na `main` -> Build Docker Image -> Push para Registry (ECR/GCR) -> Update Deployment no K8s.

---

## 6. Próximos Passos (Roadmap da Task)

1.  Criar estrutura de pastas do projeto (separar `app/` e `worker/`).
2.  Implementar `Dockerfile.api` e `Dockerfile.worker`.
3.  Escrever `docker-compose.yml` para rodar localmente.
4.  Desenvolver a API FastAPI básica.
5.  Migrar a lógica de `SmartCallClassifier` para rodar dentro do Worker.
