# 🔌 Manual de Integração da API REST (v4.0)

Este manual descreve como utilizar a API do **Classificador de Chamadas** em outros sistemas (CRM, Discadores, ERPs, etc). 
A API foi construída em FastAPI, é totalmente assíncrona e foi desenhada para processamento em lote ou requisições individuais.

---

## 🚀 Endpoints Principais

A API principal roda na porta `8000` (ex: `http://localhost:8000`).

### 1. Enviar Áudio para Classificação
**`POST /v1/classify`**

Este endpoint recebe um arquivo de áudio (`.wav`, `.mp3`), enfileira para processamento via Redis e retorna um `job_id` para acompanhamento.

*   **Content-Type:** `multipart/form-data`
*   **Parâmetros:**
    *   `file` (obrigatório): O arquivo de áudio.

**Exemplo de Requisição (Submetendo no Terminal via cURL):**
```bash
curl -X POST "http://localhost:8000/v1/classify" \
     -H "accept: application/json" \
     -H "Content-Type: multipart/form-data" \
     -F "file=@/caminho/para/seu/audio/ligacao_cliente.wav"
```

**Exemplo de Resposta (JSON):**
```json
{
  "job_id": "job_1708453201_ligacao_cliente.wav",
  "status": "queued",
  "message": "Áudio adicionado à fila de processamento"
}
```

---

### 2. Consultar Status/Resultado da Classificação
**`GET /v1/jobs/{job_id}`**

Usa o `job_id` retornado do POST para verificar se o áudio já foi processado pelo Worker.

**Exemplo de Requisição:**
```bash
curl -X GET "http://localhost:8000/v1/jobs/job_1708453201_ligacao_cliente.wav"
```

**Exemplo de Resposta - Quando Concluído (JSON):**
```json
{
  "job_id": "job_1708453201_ligacao_cliente.wav",
  "status": "completed",
  "result": {
    "arquivo": "ligacao_cliente.wav",
    "classificacao": "ATENDIMENTO HUMANO",
    "detalhes": "🗣️ IA: Atendimento humano detectado na transcrição.",
    "transcricao": "Alô, bom dia. Com quem eu falo?"
  }
}
```

**Exemplo de Resposta - Enquanto Processa (JSON):**
```json
{
  "job_id": "job_1708453201_ligacao_cliente.wav",
  "status": "processing",
  "message": "Na fila ou em processamento"
}
```

---

### 3. Consultar Métricas Globais (Dashboard)
**`GET /v1/metrics`**

Retorna as estatísticas consolidadas de tudo que já foi processado pela API. Útil para montar dashboards externos (Metabase, Power BI, Grafana).

**Exemplo de Resposta (JSON):**
```json
{
  "total_processed": 1050,
  "categories": {
    "HUMANO (Atendimento)": 350,
    "MÁQUINA (Voicemail/URA)": 500,
    "LIGAÇÃO MUDA": 150,
    "CLIENTE MUDO": 40,
    "ANÚNCIO DE OPERADORA": 10
  },
  "rag_patterns": {
    "vivo_caixa_postal": 200,
    "claro_ura_cobranca": 150
  },
  "top_rag_patterns": {
    "vivo_caixa_postal": 200,
    "claro_ura_cobranca": 150,
    "tim_fora_de_area": 50
  }
}
```

---

### 4. Consultar Histórico Recente de Chamadas
**`GET /v1/calls`**

Retorna os áudios processados recentemente, com suporte a paginação `limit` e `skip`.

**Exemplo de Requisição:** `GET /v1/calls?limit=5`

**Exemplo de Resposta (JSON):**
```json
[
  {
    "arquivo": "audio_123.wav",
    "classificacao": "LIGAÇÃO MUDA",
    "transcricao": "[Silêncio]",
    "status": "completed"
  },
  {
    "arquivo": "audio_124.wav",
    "classificacao": "ATENDIMENTO HUMANO",
    "transcricao": "Alô, pois não?",
    "status": "completed"
  }
]
```

---

## 💻 Como integrar em outro sistema (Exemplo em Python)

Se você tem um discador ou CRM em Python, pode enviar os áudios assim que a chamada terminar:

```python
import requests
import time

API_URL = "http://localhost:8000" # Mude para o IP do servidor da API
AUDIO_PATH = "ligacao_finalizada.wav"

# 1. Enviar o arquivo
with open(AUDIO_PATH, "rb") as f:
    files = {"file": (AUDIO_PATH, f, "audio/wav")}
    resposta_post = requests.post(f"{API_URL}/v1/classify", files=files)
    
job_data = resposta_post.json()
job_id = job_data["job_id"]
print(f"Enviado! Job ID: {job_id}")

# 2. Fazer Polling (Aguardar o resultado)
while True:
    resposta_get = requests.get(f"{API_URL}/v1/jobs/{job_id}")
    resultado = resposta_get.json()
    
    if resultado["status"] == "completed":
        print("Classificação Final:", resultado["result"]["classificacao"])
        print("Transcrição:", resultado["result"]["transcricao"])
        break
    elif resultado["status"] == "error":
        print("Erro no processamento:", resultado["message"])
        break
        
    print("Aguardando processamento...")
    time.sleep(3) # Aguarda 3 segundos antes de testar de novo
```

---

## 🌐 Como apontar o Frontend para a API?

O *Frontend Dashboard (Streamlit)* se comunica diretamente com esses endpoints. 
A conexão é definida através da variável de ambiente `API_URL`.

**Cenário 1: Tudo na mesma máquina via Docker (Padrão)**
No arquivo `docker-compose.yml`, o Frontend usa a rede interna do Docker para achar a API:
```yaml
frontend:
  environment:
    - API_URL=http://api:8000  # "api" é o nome do container no Docker
```

**Cenário 2: API em um Servidor e Frontend em Outro**
Se a sua API roda no servidor `192.168.1.100` e você quer rodar o Frontend na sua máquina local:
1. Mude a variável no seu `.env` ou `docker-compose.yml` local do frontend:
   `API_URL=http://192.168.1.100:8000`
2. Garanta que o Firewall do servidor onde a API está permita tráfego na porta 8000.
