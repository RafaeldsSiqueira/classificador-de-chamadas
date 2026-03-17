# 🔌 Manual de Integração da API REST (v4.0)

Este manual descreve como utilizar a API do **Classificador de Chamadas** em outros sistemas (CRM, Discadores, ERPs, etc). 
A API foi construída em FastAPI, é totalmente assíncrona e foi desenhada para processamento em lote ou requisições individuais.

---

## 🔒 Autenticação (Chave da API)

Todas as requisições para a API exigem o envio de um **Header obrigatório** de segurança:
`X-API-Key: sua_chave_secreta`

**Onde eu encontro a minha chave?**
A chave secreta é definida pelo administrador do sistema no arquivo `.env` (variável `API_KEY`) localizado na raiz do servidor (`plataforma_api/.env`). 

Se o arquivo não existir ou não possuir essa variável configurada, o sistema adotará por padrão uma chave rígida de segurança hardcoded interna para evitar acessos anônimos. Peça a chave ao mantenedor do servidor antes de integrar.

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
     -H "X-API-Key: sua_chave_secreta_aqui" \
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
curl -X GET "http://localhost:8000/v1/jobs/job_1708453201_ligacao_cliente.wav" \
     -H "X-API-Key: sua_chave_secreta_aqui"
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

### 5. Classificação Síncrona (Tempo Real)
**`POST /v1/audio/triage`**

Diferente do `/classify` que entra em fila (Assíncrono), este endpoint **trava a requisição** até o áudio ser processado e devolve o resultado imediato (Síncrono). Útil para URA em tempo real que precisa da resposta para decidir o fluxo da ligação.

*   **Parâmetros (Form-Data):** `file` (obrigatório) - O arquivo de áudio para triagem rápida.
*   *Nota: O tempo de resposta dependerá do tempo da gravação (Varia de 1 a 6 segundos).*

---

## ⚙️ Endpoints de Administração e Governança (Painel Web)

As rotas sob a namespace `/v1/admin/...` são exclusivas para gerir a memória do sistema (RAG) e os relatórios em lote corporativos.

### 6. Injetar Conhecimento no RAG (Incremental)
**`POST /v1/admin/rag/add`**
Adiciona novos arquivos `.wav` diretamente nas pastas de matriz humana e avisa o sistema.
*   **Parâmetros (Form-Data):**
    *   `nome_padrao`: Nome do padrão (Ex: `ura_santander_nova_3`)
    *   `categoria`: Ex: `ATENDIMENTO DE MÁQUINA` ou `CLIENTE MUDO`
    *   `files`: Lista de arquivos `UploadFile` (.wav ou .mp3).

### 7. Higienização Cirúrgica do RAG (Remover Falsos)
**`POST /v1/admin/rag/clean`**
Purga áudios da base histórica se foram identificados como contaminações cruzadas (Humanos infiltrados ou vice-versa).
*   **Parâmetros (Form-Data):**
    *   `files`: Áudios suspeitos a serem limpos. A IA identifica pelo nome original e remove da vetorização, devolvendo no JSON quais foram exilados da máquina.

### 8. Reconstrução Vetorial / Rollback
**`POST /v1/admin/rag/rebuild`**
Consolida todas as injeções e higienizações acima e cria uma nova memória matriz. *(Leva 1-2 minutos)*.
**`POST /v1/admin/rag/rollback`**
Restaura o backup exato do estado do dia anterior.

### 9. Download de Arquivos e Execução de Relatórios
**`POST /v1/admin/relatorios/review`**
Desperta a Inteligência Artificial (LLM Geral) para ler todos os metadados do lote atual e escrever uma tese/conclusão de qualidade (`.md`).
**`POST /v1/reports/export_csv`**
Obriga o sistema a compilar o banco de dados temporário numa Planilha Excel Física (`.xlsx`) preenchida e formatada com painéis.
**`GET /v1/admin/reports`**
Lista todos os Relatórios `Lotes_Unicos` (Markdown e Excel) finalizados gravados no disco Host.
**`GET /v1/admin/reports/download/{filename}`**
Permite ao CRM do cliente fazer o download binário remoto do arquivo especificado.

### 10. Governança de Cache (Manutenção de Fila)
**`DELETE /v1/admin/queue`**
Esvazia a fila de processamento atual do Redis. Cancela tudo que estava pendente.
**`DELETE /v1/admin/records`**
Limpa a tabela visual do frontend e zera o Redis de processos já concluídos no dia corrente.

---

## 💻 Como integrar em outro sistema (Exemplo em Python)

Se você tem um discador ou CRM em Python, pode enviar os áudios assim que a chamada terminar:

```python
import requests
import time

API_URL = "http://localhost:8000" # Mude para o IP do servidor da API
API_KEY = "sua_chave_secreta_aqui" # Pegue a chave real no arquivo .env do Servidor
AUDIO_PATH = "ligacao_finalizada.wav"

headers = {
    "X-API-Key": API_KEY
}

# 1. Enviar o arquivo
with open(AUDIO_PATH, "rb") as f:
    files = {"file": (AUDIO_PATH, f, "audio/wav")}
    resposta_post = requests.post(f"{API_URL}/v1/classify", headers=headers, files=files)
    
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
