# 🚀 Manual de Uso: API de Classificação (Fase 4 - Microserviços)

Este guia explica como rodar o sistema completo (API + Worker + Redis) e testar com seus áudios.

## 📋 Pré-requisitos

1.  **Redis** (Banco de dados de fila):
    *   Se não tiver instalado: `sudo apt install redis-server`
    *   Iniciar: `sudo service redis-server start`
    *   Testar: `redis-cli ping` (Deve responder `PONG`)

2.  **Ambiente Virtual (`venv`)**:
    *   Ative seu ambiente Python: `source venv/bin/activate`

3.  **Máquina do Cliente (Sua Máquina)**:
    *   Necessário apenas Python 3.x instalado.
    *   Instalar dependência leve: `pip install requests`
    *   O script `plataforma_api/clients/client_api.py` deve estar nesta máquina.

---

## 🏛️ Entendendo a Arquitetura (Quem faz o quê?)

*   **O Servidor (API + Worker):** É a "Cozinha". É lá que o trabalho pesado acontece (IA, GPU, Transcrição). Ele fica rodando esperando pedidos.
*   **O Cliente (Você):** É o "Garçom". Você usa o script `client_api.py` para levar o áudio até a cozinha e esperar o prato ficar pronto.
*   **O Relatório:** É a "Conta". O Cliente recebe os dados da cozinha e escreve o relatório (CSV) **na sua máquina local**.

---

## 🛠️ Passo 1: Iniciar os Serviços (No Servidor)

Você precisará de **3 terminais** abertos (ou abas).

### Terminal 1: A API (O Recepcionista)
Navegue até a pasta do projeto e inicie o servidor:
```bash
cd /home/rafael/meu_classificador
export PYTHONPATH=$PYTHONPATH:$(pwd)
uvicorn plataforma_api.services.api.main:app --host 0.0.0.0 --port 8000 --reload
```
*   *Aguarde aparecer: `Application startup complete`.*

### Terminal 2: O Worker (O Operário)
Este é quem realmente processa o áudio (VAD, Whisper, IA).
```bash
cd /home/rafael/meu_classificador
export PYTHONPATH=$PYTHONPATH:$(pwd)
export QUEUE_NAME="filas:processamento"
python3 scripts/worker_redis.py
```
*   *Aguarde aparecer: `🚀 Worker de Classificação (Redis) iniciado...`*

---

## 🧪 Passo 2: Executar o Teste (Na Sua Máquina)

### Terminal 3: Enviando os Áudios
Agora vamos pegar os áudios da pasta de teste e enviar para a API.

**Pasta de Teste:** `/home/rafael/gravações para analise/teste_humano`

Comando para enviar:
```bash
cd /home/rafael/meu_classificador
python3 plataforma_api/clients/client_api.py \
  --input "/home/rafael/gravações para analise/teste_humano" \
  --url "http://localhost:8000"
```

### O que vai acontecer?
1.  O script `client_api.py` vai ler os arquivos da pasta.
2.  Vai enviar um por um para `POST http://localhost:8000/v1/classify`.
3.  A API vai responder "Recebido" e colocar no Redis.
4.  O **Worker (Terminal 2)** vai pegar o trabalho, processar e salvar o resultado.

---

## 📊 Onde vejo os resultados?

Os arquivos processados serão salvos (por padrão) na pasta configurada no worker (ou na mesma pasta de origem, dependendo da configuração de saída).

No log do **Client (Terminal 3)**, você verá o `job_id` de cada envio.
Você pode consultar o status de um job específico:
```bash
curl http://localhost:8000/v1/jobs/{job_id}
```

---

## 6. Testes de Carga (Stress Test) 🏋️‍♂️

Para validar a robustez da API e o enfileiramento do Redis, utilize o script de stress test.
Este script simula múltiplos usuários enviando arquivos simultaneamente.

**Comando:**
```bash
# Ativar venv
source venv/bin/activate

# Executar teste (Ex: 5 usuários, 20 requests total)
python3 scripts/stress_test.py \
  --input "/home/rafael/gravações para analise/teste_humano" \
  --users 5 \
  --requests 20
```

**Resultados Esperados:**
- A API deve aceitar todas as requisições (`Status: 200`) rapidamente.
- O tempo de resposta deve ser baixo (apenas upload + enfileiramento).
- O Worker processará a fila no ritmo dele (assíncrono), sem travar a API.
