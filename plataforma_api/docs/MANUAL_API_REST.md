# 🔌 Manual de Integração da API REST (v4.2)

Este manual descreve como utilizar a API do **Classificador de Chamadas** em outros sistemas (CRM, Discadores, ERPs, etc).
A API foi construída em FastAPI, é totalmente assíncrona e foi desenhada para processamento individual ou em lote.

---

## 🏗️ Arquitetura do Sistema — Como Tudo se Conecta

Antes de integrar, é fundamental entender que a API **não classifica sozinha**. Ela é o **portão de entrada** de uma arquitetura em 3 camadas:

```
┌──────────────────────────────────────────────────────────────┐
│  SEU CRM / DISCADOR / FRONTEND                               │
│  (Envia o áudio via POST /v1/classify)                       │
└────────────────────────┬─────────────────────────────────────┘
                         │  ① Recebe arquivo, cria job_id,
                         ▼     salva na fila
┌──────────────────────────────────────────────────────────────┐
│  API GATEWAY  (FastAPI na porta 8000)                        │
│  • Autenticação (X-API-Key)                                  │
│  • Enfileiramento e gestão de jobs                           │
│  • Endpoints de consulta e administração                     │
└────────────────────────┬─────────────────────────────────────┘
                         │  ② Salva job na fila
                         ▼
┌──────────────────────────────────────────────────────────────┐
│  REDIS  (Fila de Mensagens)                                  │
│  • Armazena os jobs pendentes                                │
│  • Persiste resultados até consulta                          │
└────────────────────────┬─────────────────────────────────────┘
                         │  ③ Worker pega o job
                         ▼
┌──────────────────────────────────────────────────────────────┐
│  💓 WORKER  (O Coração da Aplicação)                         │
│  • Transcrição com Whisper Large v3                          │
│  • Análise espectral (RMS, Spectral Rolloff, ZCR)            │
│  • Diarização (quantos falantes?)                            │
│  • RAG: compara com padrões conhecidos                       │
│  • LLM (Groq/Gemini): verifa e classifica                    │
│  • Salva resultado de volta no Redis                         │
└────────────────────────┬─────────────────────────────────────┘
                         │  ④ Resultado disponível
                         ▼
┌──────────────────────────────────────────────────────────────┐
│  SEU CRM  faz polling GET /v1/jobs/{job_id}                  │
│  e recebe: classificacao, transcricao, confiança, etc.       │
└──────────────────────────────────────────────────────────────┘
```

### Lógica Interna do Worker (Pipeline de Classificação v4.2)

O Gateway da API enfileira o áudio, e a classificação real que o Worker executa segue essa árvore de decisão baseada na transcrição e na física do arquivo acústico:

```mermaid
flowchart TD
    Start([Início: Arquivo de Áudio]) --> Whisper[Transcrição com VAD Leniente]
    Whisper --> HasText{Tem Texto?}
    
    %% Tratamento de áudios sem transcrição (Ruído/Silêncio/Beep isolado)
    Start -. "Duração Mínima & Beeps" .-> HeuristicasCurtas[Validação Curta]
    HeuristicasCurtas -- "Beep -> Máquina | Silêncio -> Muda" --> Silent[Tratar Silêncio/Ruído]
    
    %% CAMADA 1: ANÁLISE SEMÂNTICA (Texto) - Rápida
    HasText -- Sim --> CheckPadrao[Verificar Padrões de Texto]
    subgraph "Camada 1: Texto (Rápida)"
        CheckPadrao -->|src/padroes_operadoras.py| IsOperator{É Operadora?}
        IsOperator -- Sim --> ClassOperator([FIM: ANÚNCIO DE OPERADORA])
        
        IsOperator -- Não --> CheckRAG[Busca Semântica RAG]
        CheckRAG -- Sim --> ClassMachine([FIM: ATENDIMENTO DE MÁQUINA])
    end
    
    %% CAMADA 2: ANÁLISE FORENSE (Áudio) - Profunda
    HasText -- Não (Mudo?) --> Forensic
    Silent --> Forensic
    IsOperator -- Não --> Forensic
    CheckRAG -- Não --> Forensic
    
    subgraph "Camada 2: Forense (src/forensic_analyzer.py)"
        Forensic[Análise Forense] --> Spectral[Física: Espectrograma]
        Forensic --> Diarization[Comportamento: Diarização]
        
        Spectral -->|Centroid/Rolloff| Score
        Diarization -->|Overlap/Turnos| Score
        
        Score{Score Sintético}
        Score -- "Score >= 0.0" --> RobotDefinite([FIM: ROBÔ/URA])
        Score -- "Score <= -0.7" --> HumanDefinite([FIM: HUMANO])
        
        Score -- "Zona Cinza (-0.7 a 0.0)" --> LLM[Juiz Final: LLM]
    end
    
    LLM --> Decision{Veredicto LLM}
    Decision -- Humano --> ClassHuman([FIM: HUMANO])
    Decision -- Robô --> ClassRobot([FIM: ROBÔ])
```

### O que o CRM/Discador precisaria implementar?

Para integrar um **sistema externo** (CRM, Discador, ERP) com este classificador, o fluxo mínimo necessário é:

| Passo | Ação | Endpoint |
|---|---|---|
| 1 | Enviar o áudio logo após a ligação terminar | `POST /v1/classify` |
| 2 | Guardar o `job_id` retornado | — |
| 3 | Consultar a cada 3-5s até status `completed` | `GET /v1/jobs/{job_id}` |
| 4 | Ler o campo `classificacao` do resultado | — |
| 5 | *(Opcional)* Para lotes rápidos, usar modo síncrono | `POST /v1/audio/triage` |

> **⚡ Modo Síncrono vs Assíncrono:**
> - **Assíncrono** (`/v1/classify` + polling): ideal para lotes grandes, não trava o CRM.
> - **Síncrono** (`/v1/audio/triage`): retorna direto em 1-6s, mas só recomendado para URA em tempo real — não escala para centenas de arquivos simultâneos.

---

## 🔒 Autenticação (Chave da API)

Todas as requisições para a API exigem o envio de um **Header obrigatório** de segurança:
`X-API-Key: sua_chave_secreta`

**Onde eu encontro a minha chave?**
A chave secreta é definida pelo administrador do sistema no arquivo `.env` (variável `API_SECRET_KEY`) localizado na raiz do servidor.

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

> **🆕 Persistência Híbrida:** A partir da v4.2, este endpoint agrega dados de **duas fontes**: a memória Redis (jobs recentes) e os arquivos CSV físicos gravados em `/app/relatorios` (histórico permanente). Isso garante que as métricas sobrevivam a reinicializações do servidor.

**Exemplo de Resposta (JSON):**
```json
{
  "total_processed": 1050,
  "categories": {
    "HUMANO (Atendimento)": 350,
    "MÁQUINA (Voicemail/URA)": 500,
    "LIGAÇÃO MUDA": 150
  },
  "rag_patterns": { "vivo_caixa_postal": 200 },
  "top_rag_patterns": { "vivo_caixa_postal": 200 }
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
  }
]
```

---

### 5. Stream de Áudio para o Player (Auditoria)
**`GET /v1/audio/play/{filename}`**

> **🆕 Endpoint novo** — Serve como backend de streaming para o Player de Áudio da aba "Auditoria & Player". Recebe apenas o **nome do arquivo** (sem o caminho completo) e localiza o áudio procurando automaticamente em múltiplos diretórios configurados no servidor.

*   **Parâmetro de rota:** `filename` — nome do arquivo (ex: `ligacao_001.wav`)
*   **Resposta:** Stream de bytes (`audio/wav` ou `audio/mp3`) para reprodução inline no browser.
*   **Fallback:** Se o arquivo for `.WAV` ADPCM (formato de discador que o browser rejeita), a API converte automaticamente para PCM antes de servir.

**Exemplo de Requisição:**
```bash
curl -X GET "http://localhost:8000/v1/audio/play/ligacao_001.wav" \
     -H "X-API-Key: sua_chave_secreta_aqui" \
     --output saida.wav
```

---

### 6. Classificação Síncrona (Tempo Real)
**`POST /v1/audio/triage`**

Diferente do `/classify` que entra em fila (Assíncrono), este endpoint **trava a requisição** até o áudio ser processado e devolve o resultado imediato (Síncrono). Útil para URA em tempo real que precisa da resposta para decidir o fluxo da ligação.

*   **Parâmetros (Form-Data):** `file` (obrigatório) - O arquivo de áudio para triagem rápida.
*   *Nota: O tempo de resposta dependerá do tempo da gravação (Varia de 1 a 6 segundos).*

---

## ⚙️ Endpoints de Administração e Governança (Painel Web)

As rotas sob a namespace `/v1/admin/...` são exclusivas para gerir a memória do sistema (RAG) e os relatórios em lote corporativos.

### 7. Injetar Conhecimento no RAG (Incremental)
**`POST /v1/admin/rag/add`**
Adiciona novos arquivos `.wav` diretamente nas pastas de matriz humana e avisa o sistema.
*   **Parâmetros (Form-Data):**
    *   `nome_padrao`: Nome do padrão (Ex: `ura_santander_nova_3`)
    *   `categoria`: Ex: `ATENDIMENTO DE MÁQUINA` ou `CLIENTE MUDO`
    *   `files`: Lista de arquivos `UploadFile` (.wav ou .mp3).

### 8. Remover Padrão Específico
**`DELETE /v1/admin/rag/pattern/{pattern}`**
Remove todos os vetores de um padrão específico diretamente do ChromaDB, sem precisar reconstruir toda a base.
*   **Parâmetro de rota:** `pattern`: Nome exato do padrão.

### 9. Higienização Cirúrgica do RAG (Remover Falsos)
**`POST /v1/admin/rag/clean`**
Purga áudios da base histórica se foram identificados como contaminações cruzadas (Humanos infiltrados ou vice-versa).
*   **Parâmetros (Form-Data):**
    *   `files`: Áudios suspeitos a serem limpos. A IA identifica pelo nome original e remove da vetorização, devolvendo no JSON quais foram exilados da máquina.
*   **Resposta:** Inclui a coluna `origem` indicando de qual pasta/padrão o arquivo foi removido.

### 10. Listar Padrões e Consulta Sandbox
**`GET /v1/admin/rag/patterns`**
Lista todos os padrões ativos no ChromaDB, retornando contagem de chunks, categoria e origem de cada um.
**`POST /v1/admin/rag/sandbox`**
Realiza uma busca semântica livre. Útil para testar limiares (thresholds) de similaridade.
*   **Corpo (JSON):** `{"text": "sua transcrição", "threshold": 0.82, "top_k": 3}`

### 11. Reconstrução Vetorial / Rollback
**`POST /v1/admin/rag/rebuild`**
Consolida todas as injeções e higienizações acima e cria uma nova memória matriz lendo os arquivos locais. *(Leva 1-2 minutos)*.
**`POST /v1/admin/rag/rollback`**
Restaura o backup exato do estado do dia anterior.

### 12. Monitoramento e Limpeza de Cache RAG
**`GET /v1/admin/rag/status`**
Retorna a taxa de acerto (Hit Ratio) e o tamanho em memória dos caches de Embeddings e Buscas.
**`POST /v1/admin/rag/clear_cache`**
Esvazia forçadamente os caches LRU de memória RAM.

### 13. Zerar Base Total (Wipe Database)
**`DELETE /v1/admin/rag/clear`**
Remove completa e definitivamente todos os vetores do ChromaDB em uma única operação. (Não possui rollback automático).


> #### ⚠️ RESET TOTAL (Wipe Database do Zero)
> Caso você deseje apagar a memória do RAG completamente e começar sem nenhum áudio treinado:
> 1. Apague todos os arquivos físicos do servidor rodando dentro do container da API:
>    `kubectl exec deployment/classificador-api -n classificador -- sh -c 'rm -rf "/app/Audio de atendimento de padrão conhecido"/*'`
> 2. Pelo Dashboard Web (Aba 3 de Gestão de Conhecimento), clique em **"Iniciar Reconstrução Completa"**.
> 3. O sistema varrerá a pasta (agora vazia) e criará um `vector_store.json` virginal, zerando a memória do sistema.

### 14. Download de Arquivos e Execução de Relatórios
**`POST /v1/admin/relatorios/review`**
Desperta a Inteligência Artificial (LLM Geral) para ler todos os metadados do lote atual e escrever uma tese/conclusão de qualidade (`.md`).
**`POST /v1/reports/export_csv`**
Obriga o sistema a compilar o banco de dados temporário numa Planilha Excel Física (`.xlsx`) preenchida e formatada com painéis.
**`GET /v1/admin/reports`**
Lista todos os Relatórios `Lotes_Unicos` (Markdown e Excel) finalizados gravados no disco Host.
**`GET /v1/admin/reports/download/{filename}`**
Permite ao CRM do cliente fazer o download binário remoto do arquivo especificado.

### 15. Governança de Cache (Manutenção de Fila)
**`DELETE /v1/admin/queue`**
Esvazia a fila de processamento atual do Redis. Cancela tudo que estava pendente.

**`DELETE /v1/admin/records`**
> **🆕 Atualizado v4.2 — Reset Total de Histórico:**
> Zera o Dashboard e a aba de Auditoria realizando limpeza em **dois níveis**:
> 1. **Redis:** Remove todos os registros `job:*:result` da memória.
> 2. **Disco Físico:** Apaga todos os arquivos `.csv` da pasta `/app/relatorios` (volume persistente).
> Isso garante que o motor de Métricas Híbrido (`/v1/metrics`) não recupere dados antigos, permitindo análise limpa de novos grupos de áudios.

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

