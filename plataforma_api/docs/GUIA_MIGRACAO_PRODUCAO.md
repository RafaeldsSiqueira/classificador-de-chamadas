# 🚀 Guia de Migração e Deploy (Produção)

Este guia contém o passo-a-passo exato para levar seu Classificador de Chamadas para uma nova máquina (Servidor ou PC novo) usando Docker.

---

## 1. O que Copiar? (O Jeito Fácil)

Para não levar "lixo" para o novo servidor (como a pasta `venv`, caches pesados da HuggingFace ou arquivos temporários), criamos um script que compacta apenas o essencial.

Na sua máquina atual (onde o sistema já funciona), rode o seguinte comando no terminal na pasta raiz do projeto:
```bash
bash plataforma_api/scripts/preparar_producao.sh
```

**Resultado:**
Isso vai criar um arquivo chamado `classificador_producao_YYYYMMDD.zip` na raiz do seu projeto. 
Dentro dele estarão apenas as pastas obrigatórias:
*   📁 **`src/`**: Código Fonte
*   📁 **`scripts/`**: Scripts de Automação
*   📁 **`data/`**: Cérebro do RAG — inclui `vector_store.json` (backup) e `chroma_db/` (banco vetorial ChromaDB) — **CRÍTICO!**
*   📁 **`plataforma_api/`**: Servidor API, Worker e Frontend Dashboard
*   📄 **`requirements.txt`** e arquivos `.env`

Leve **APENAS este arquivo `.zip`** para a nova máquina e descompacte-o lá.

---

## 2. Configurar o Ambiente (`.env`)

Na nova máquina, dentro da pasta `meu_classificador`, crie um arquivo chamado `.env` (sem nome, só a extensão).

**Conteúdo do `.env`:**
```ini
# --- Chaves de API (Inteligência) ---
# Cole suas chaves reais aqui (sem aspas)

GEMINI_API_KEY=AIzaSy...
GROQ_API_KEY=gsk_...
HF_TOKEN=hf_...

# --- Configurações do Sistema ---
# (Pode deixar padrão)
REDIS_HOST=redis
REDIS_PORT=6379
QUEUE_NAME=filas:processamento
USE_GPU=false
# Mude USE_GPU=true se o servidor tiver placa NVIDIA
```

---

## 3. Instalação e Execução (Docker)

Com os arquivos copiados e o `.env` criado, abra o terminal na pasta `meu_classificador` e rode:

### Passo 3.1: Preparar o Solo (Instalar Docker e Utilitários)

Se a sua VM for nova (Ubuntu ou Debian), você precisará instalar o motor Docker e as ferramentas básicas de compactação antes de rodar o deploy:

1.  **Instalar Docker, Unzip, Curl e Pip:**
    ```bash
    sudo apt update && sudo apt install docker.io unzip curl python3-pip -y
    ```
2.  **Instalar dependências de IA (ChromaDB + Sentence Transformers):**
    ```bash
    pip3 install "chromadb>=1.0.0" "sentence-transformers>=2.2.0" --break-system-packages
    ```
3.  **Migrar banco vetorial para ChromaDB (1 vez só):**
    ```bash
    python3 scripts/migrar_rag_para_chroma.py --force
    ```
4.  **Configurar Permissões do Docker (Opcional, mas Recomendado):**
    Para rodar o deploy sem precisar de `sudo` o tempo todo:
    ```bash
    sudo usermod -aG docker $USER
    ```
    *Obs: Após rodar este comando, você precisará sair e entrar novamente (ou reiniciar a sessão SSH/VPN) para que a permissão surta efeito.*

### Passo 3.2: Subir o Sistema
Navegue até a pasta da API onde está o `docker-compose.yml`:

```bash
cd plataforma_api
docker-compose up --build -d
```

*   `--build`: Garante que ele baixe e instale tudo atualizado.
*   `-d`: Roda em segundo plano (libera o terminal).

**Como saber se funcionou?**
Rode: `docker ps`
Você deve ver 3 containers ativos: `call-classifier-api`, `call-classifier-worker` e `call-classifier-redis`.

---

## 4. Testar o Sistema

Agora que o servidor está rodando, vamos stressar ele.

### Passo 4.1: Enviar Áudios (Lote)
Volte para a pasta raiz (`cd ..`) e use o script de cliente (ele roda de fora do Docker mesmo, na sua máquina):

```bash
# Exemplo: Enviar pasta de teste local
python3 scripts/client_api.py \
  --input "/caminho/para/seus/audios" \
  --url "http://localhost:8000" \
  --review
```

## 5. Como apontar o Frontend para a API?

O **Dashboard em Streamlit** (Frontend) conversa com o Cérebro do sistema (API) via requisições HTTP (REST). Essa ponte é definida pela variável `API_URL` que fica dentro do `plataforma_api/docker-compose.yml`.

### Cenário A: Tudo na mesma máquina via Docker (Recomendado/Padrão)
Se você instalar o pacote `.zip` completo num servidor e subir o Docker Compose inteiro (API + Worker + Frontend), **você não precisa mudar nada.**

No `docker-compose.yml`, o Frontend já nasce apontando para o nome interno da rede Docker da API:
```yaml
  frontend:
    environment:
      - API_URL=http://api:8000  # "api" é o nome do container no Docker
```
Para acessar o painel de qualquer lugar, basta abrir no navegador: `http://IP_DO_SERVIDOR:8501`. O Frontend interno magicamente vai falar com a API localmente.

### Cenário B: Instalações Separadas (API num servidor pesado, Frontend num servidor leve)
Se você decidiu separar fisicamente (instalou a API na máquina 192.168.1.100 e o Frontend na sua máquina local):
1. No servidor Frontend, edite o `plataforma_api/docker-compose.yml`.
2. Troque o `API_URL` pelo IP real da API:
```yaml
  frontend:
    environment:
      - API_URL=http://192.168.1.100:8000  # Aponta p/ fora da rede Docker
```
3. Reinicie o frontend: `docker compose restart frontend`.

> **Importante:** Se você separar, certifique-se de que o Firewall da máquina da API permita a porta `8000` ser acessada por outras máquinas da mesma rede.

---

## 5. Manutenção

### Atualizar o RAG
Se você adicionar novos padrões no `data/vector_store.json`, basta reiniciar o worker para ele carregar:

```bash
cd plataforma_api
docker-compose restart worker
```

### Ver Logs (Debug)
Se algo der errado, veja o que o Worker está fazendo:

```bash
docker logs -f call-classifier-worker
```

---

## ❓ Perguntas Frequentes (FAQ)

### 1. Preciso criar Redes ou Volumes manualmente?
**NÃO.** O `docker-compose` cria tudo automaticamente para você:
*   🌐 **Rede:** Ele cria uma rede interna chamada `plataforma_api_default` onde a API e o Redis conversam.
*   💾 **Volumes:** Ele monta as pastas automaticamente (`./data` -> `/app/data`). Você não precisa rodar `docker volume create`.

### 2. Posso levar só a imagem sem o código fonte?
Para simplificar, este guia recomenda copiar a pasta do projeto (Método "Build Local").
Se você quiser levar *apenas* a imagem compilada (sem o código fonte `src/`), você precisaria:
1.  Salvar a imagem: `docker save ... | gzip > imagem.tar.gz`
2.  No `docker-compose.yml`, remover as linhas de `volumes:` que montam o código (`../src:/app/src`).
3.  Usar `image: ...` em vez de `build: ...`.

**Recomendação:** Use o método de cópia de pasta (descrito acima). É mais robusto para manutenção.

---

## 🚢 6. Deploy Avançado (Kubernetes)

A partir da **v4.1**, o sistema suporta orquestração via Kubernetes para alta disponibilidade e auto-scaling.

**Quando usar K8s vs Docker?**
-   **Docker Compose:** Ideal para 1 servidor único (VPS, Dedicado). Simples de gerenciar.
-   **Kubernetes:** Ideal para clusters, escalabilidade automática de Workers (Whisper) e tolerância a falhas.

### Como realizar o Deploy k8s:
1. Siga o Passo 1 deste guia para enviar o `.zip` para o servidor de controle (Master).
2. Descompacte e configure o `.env`.
3. Certifique-se de que o **kubectl** e **minikube** (ou seu cluster real) estão instalados.
4. Execute o script de automação:
   ```bash
   chmod +x scripts/deploy_minikube.sh
   ./scripts/deploy_minikube.sh
   ```
5. **Acesso Remoto (VM):** Se o seu servidor for uma VM remota, torne o Painel visível para o seu navegador local com:
   ```bash
   kubectl port-forward --address 0.0.0.0 -n classificador svc/frontend-service 8501:8501
   ```
6. Para detalhes técnicos de cada manifesto, leia: `plataforma_api/k8s/README.md`.

---

## 🚀 7. Passo a Passo: Suporte a GPU NVIDIA (Alta Performance)

Se o seu servidor de destino possuir uma placa de vídeo NVIDIA, siga este roteiro exato para garantir que o sistema utilize a aceleração por hardware (Whisper/Pyannote ficarão até 10x mais rápidos).

### Passo 7.1: Preparar o Servidor (Host)
O Docker sozinho não "enxerga" a placa de vídeo. Você precisa instalar os drivers no Ubuntu e o Toolkit da NVIDIA:

1.  **Instalar Drivers NVIDIA:**
    ```bash
    sudo apt update
    sudo apt install nvidia-driver-535 -y  # Ou a versão recomendada para sua placa
    ```
2.  **Instalar o NVIDIA Container Toolkit:**
    ```bash
    sudo apt install nvidia-container-toolkit -y
    sudo systemctl restart docker
    ```

### Passo 7.2: Configurar as Variáveis (`.env`)
No seu arquivo `.env`, altere o parâmetro de GPU para habilitar a lógica interna de processamento:
```ini
USE_GPU=true
```

### Passo 7.3: Habilitar Hardware no Docker Compose
Se estiver usando o Docker Compose simples, adicione estas linhas no serviço `worker` dentro do seu `plataforma_api/docker-compose.yml`:

```yaml
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
```

### Passo 7.4: Validar a Aceleração
Após subir o sistema com `docker compose up -d`, verifique se o Worker está usando a GPU consultando os logs:
```bash
docker logs -f call-classifier-worker
```
*Procure por mensagens como "PyTorch: Using CUDA" ou "Whisper: Device set to cuda".*

```

### Passo 7.5: Suporte a GPU no Kubernetes (Opcional)
Se estiver usando a opção de deploy via Kubernetes (`deploy_minikube.sh`), o processo muda:

1.  **Instalar o Plugin de Dispositivo no Cluster:**
    ```bash
    kubectl create -f https://raw.githubusercontent.com/NVIDIA/k8s-device-plugin/v0.14.0/nvidia-device-plugin.yml
    ```
2.  **Habilitar no Manifesto:**
    Edite o arquivo `plataforma_api/k8s/04-worker.yaml` e descomente a linha `nvidia.com/gpu: 1` dentro da seção `resources: limits:`.

---

## 🔍 8. Diagnóstico: O que fazer se o Deploy parecer "parado"?

O script de deploy v4.2 é **silencioso por padrão** (ele joga os logs para o `/dev/null` para manter a tela limpa). Se você estiver em uma rede lenta, o passo `1/3` ou `2/3` pode levar 20 minutos ou mais.

### 8.0 Monitorar imagens durante o build

> ⚠️ As imagens são construídas **dentro do Docker do Minikube**, por isso `docker images` no terminal normal não mostra nada. Use o contexto correto:

```bash
# Entrar no contexto docker do Minikube
eval $(minikube docker-env)

# Ver as imagens e quando foram construídas
docker images | grep meu-classificador
# Coluna "CREATED" mostra o progresso: "2 minutes ago" = phase concluída

# Voltar ao contexto normal
eval $(minikube docker-env -u)
```

**Ver CPU do Minikube (indica build ativo):**
```bash
docker stats --no-stream
# minikube com ~20-30% CPU = build acontecendo
```

**Tempo estimado por fase:**
| Fase | Imagem | Tempo |
|------|--------|-------|
| 1 | `meu-classificador-api` | ~5-10 min |
| 2 | `meu-classificador-worker` | ~15-25 min |
| 3 | `meu-classificador-frontend` | ~3-5 min |

### 8.2 Como ver o progresso real (Debug)
Se quiser cancelar o script (Ctrl+C) e rodar o build vendo todas as mensagens na tela, use os comandos manuais:

1.  **Build da API (1/3):**
    ```bash
    eval $(minikube docker-env) && \
    docker build -t meu-classificador-api:latest -f plataforma_api/services/api/Dockerfile.api .
    ```
2.  **Build do Worker IA (2/3 - Mais pesado):**
    ```bash
    eval $(minikube docker-env) && \
    docker build -t meu-classificador-worker:latest -f plataforma_api/services/worker/Dockerfile.worker .
    ```
3.  **Build do Frontend (3/3):**
    ```bash
    eval $(minikube docker-env) && \
    docker build -t meu-classificador-frontend:latest -f plataforma_api/frontend/Dockerfile plataforma_api/frontend/
    ```

### 8.3 Finalização do Deploy
Após os 3 builds acima terminarem com sucesso, as imagens estarão no cache do Minikube. Agora, basta rodar o script principal novamente:
```bash
./scripts/deploy_minikube.sh
```
*O script detectará que as imagens já existem e passará direto para a criação dos containers e serviços K8s.*

### 8.4 Validação Final
```bash
# Pods todos Running?
kubectl get pods -n classificador

# ChromaDB carregou no worker?
kubectl logs deployment/classificador-worker -n classificador | grep -E "ChromaDB|padrões"
# Esperado: "RAG: ChromaDB carregado com 38 padrões na memória."

# Zero erros de shape?
kubectl logs deployment/classificador-worker -n classificador | grep -i "shape"
# Esperado: nenhuma linha
```

---
*Documentação v4.2 - Classificador de Chamadas Híbrido* 🤖🦾






