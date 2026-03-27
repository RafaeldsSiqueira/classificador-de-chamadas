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
*   📁 **`data/`**: Cérebro do RAG (Padrões conhecidos - CRÍTICO!)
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

1.  **Instalar Docker, Unzip e Curl:**
    ```bash
    sudo apt update && sudo apt install docker.io unzip curl -y
    ```
2.  **Configurar Permissões (Opcional, mas Recomendado):**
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

(Criar uma ponte contínua)
Se esse servidor vai ficar ligado 24/7 e você não quer se preocupar em ficar mantendo terminais abertos rodando port-forward, a melhor tática é usar um pequeno recurso de rede (socat) para escutar permanentemente a porta 8501 do seu Ubuntu/VPN e empurrar tudo para dentro do Minikube.

Rode isso uma única vez no terminal:

bash
minikube_ip=$(minikube ip)
sudo docker run -d --name vpn-proxy --restart unless-stopped -p 8501:80 alpine/socat tcp-listen:80,fork,reuseaddr tcp:$minikube_ip:80
O que isso faz? Isso cria um container super-leve chamado vpn-proxy que "captura" quando alguém na sua VPN acessar o IP 172.28.20.70:8501 e roteia a magia, de forma embutida e permanente, pro Ingress (porta 80) dentro do Minikube. Se a VM reiniciar, ele religa automaticamente!

Depois de rodar qualquer uma das duas opções, seu print com o ERR_CONNECTION_REFUSED vai sumir e a interface do Classificador de Chamadas vai aparecer redondinha!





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
5. Para detalhes técnicos de cada manifesto, leia: `plataforma_api/k8s/README.md`.

### Como atualizar chaves de API / Monitorar no Kubernetes

Se você alterar o arquivo `.env` após o deploy (por exemplo, atualizar a chave Hugging Face), o Kubernetes não lerá a mudança automaticamente. Você deve forçar a injeção do novo segredo e reiniciar o pod:

```bash
# Entre na pasta raiz do projeto
cd /home/rafael/meu_classificador
source .env

# Cria um novo segredo local e aplica no cluster, sobrescrevendo o antigo
kubectl create secret generic app-secrets \
  --from-literal=gemini-api-key="$GEMINI_API_KEY" \
  --from-literal=groq-api-key="$GROQ_API_KEY" \
  --from-literal=hf-token="$HF_TOKEN" \
  --from-literal=api-key="${API_SECRET_KEY:-default123}" \
  -n classificador \
  --dry-run=client -o yaml | kubectl apply -f -

# Reinicia graciosamente os Workers. O novo Pod vai nascer consumindo a chave nova!
kubectl rollout restart deployment classificador-worker -n classificador
```

Para ver o que a IA está processando em tempo real (Logs detalhados de diarização e RAG):
```bash
kubectl logs -f deployment/classificador-worker -n classificador
```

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

O script de deploy v4.1 é **silencioso por padrão** (ele joga os logs para o `/dev/null` para manter a tela limpa). Se você estiver em uma rede lenta, o passo `1/3` ou `2/3` pode levar 20 minutos ou mais.

### 8.1 Como verificar se o Docker está trabalhando
Se a tela não se mexer, abra um novo terminal na VM e rode:
```bash
# Se o %CPU estiver alto, ele está baixando/instalando em silêncio
ps aux | grep "docker build" | grep -v grep
```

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

---

## 9. ⚡ Aumentar Velocidade: Mais Workers em Paralelo

Por padrão, o sistema roda **1 Worker** por vez para garantir estabilidade. Para processar mais áudios em paralelo, você precisa editar 2 arquivos:

### 9.1 Quantidade de Workers — `plataforma_api/k8s/06-hpa.yaml`

```yaml
spec:
  minReplicas: 1        # Sempre 1 worker ligado
  maxReplicas: 1        # ← MUDE ESTE para 2, 3, 4...
```

O HPA cria Workers automaticamente quando a CPU passar de 70%.

### 9.2 Memória por Worker — `plataforma_api/k8s/04-worker.yaml`

```yaml
resources:
  requests:
    memory: "4Gi"   # Reserva por worker
  limits:
    memory: "10Gi"  # Máximo por worker (Whisper + Pyannote)
```

### 9.3 Cálculo Obrigatório de RAM Antes de Escalar

> **Nunca aumente `maxReplicas` sem fazer esta conta!**

```
RAM total do servidor ÷ 10GB por worker = máximo seguro de workers

Exemplos:
  16GB  ÷ 10GB = 1 worker  → maxReplicas: 1  (Minikube local)
  32GB  ÷ 10GB = 3 workers → maxReplicas: 3
  64GB  ÷ 10GB = 6 workers → maxReplicas: 5  (deixe sempre 14GB de folga)
 128GB  ÷ 10GB = 12 workers → maxReplicas: 10
```

Se ultrapassar o limite de RAM, o Linux vai matar os Workers com **OOMKilled** (Exit Code 137), derrubando o processamento em cascata.

### 9.4 Aplicar as Mudanças

> ✅ **Não é necessário rebuild de imagem Docker nem reiniciar nada manualmente.**
> Basta editar os arquivos e rodar os 2 comandos abaixo — o Kubernetes lê as novas configurações e aplica sozinho.

```bash
kubectl apply -f plataforma_api/k8s/04-worker.yaml
kubectl apply -f plataforma_api/k8s/06-hpa.yaml
```

O que acontece automaticamente:
- **Se aumentou `maxReplicas`** → novos Workers são criados quando a CPU do cluster subir acima de 70%
- **Se alterou memória** → os pods existentes são recriados com a nova cota (Rolling Update sem queda de serviço)

---

## 10. 🧠 Ativar o RAG (Base de Padrões Conhecidos)

O `vector_store.json` contém os padrões de áudio já aprendidos pelo sistema. Ele **não é carregado automaticamente** no cluster — é necessário copiá-lo manualmente para o volume do Kubernetes após o deploy.

### 10.1 Verificar se o RAG está ativo

```bash
kubectl exec deployment/classificador-worker -n classificador -- ls -lh /app/data/
```

- Se a pasta estiver **vazia** (`total 0`): RAG inativo → siga o passo 10.2
- Se mostrar `vector_store.json`: RAG ativo ✅

Você também pode confirmar nos logs do Worker:
```
RAG: Base vetorial carregada! X padrões indexados.  ← RAG ATIVO
RAG: Base vetorial não encontrada. RAG inativo.     ← RAG INATIVO
```

### 10.2 Carregar o vector_store.json no cluster

Na pasta raiz do projeto, rode:
```bash
kubectl cp data/vector_store.json \
  classificador/$(kubectl get pod -l app=classificador-worker -n classificador -o jsonpath="{.items[0].metadata.name}"):/app/data/vector_store.json
```

### 10.3 Confirmar que foi carregado

```bash
kubectl exec deployment/classificador-worker -n classificador -- python3 -c \
  "import json; d=json.load(open('/app/data/vector_store.json')); print(f'✅ RAG ativo! Padrões: {len(d)}')"
```

> ⚠️ O volume `rag-data-pvc` é **persistente** — o arquivo sobrevive a restarts do pod. Mas se recriar o cluster do zero, execute estes passos novamente.

---

## 11. 📁 Gestão de Relatórios (CSVs, Excel, IA)

Todos os relatórios gerados via painel são salvos em um **Volume Persistente (`relatorios-pvc`)**. Isso garante que os arquivos não se percam se o pod reiniciar e que todos os serviços (API e Frontend) vejam os mesmos arquivos.

- **Caminho Interno nos Pods:** `/app/relatorios/`

### 🧹 Como apagar os relatórios? (Zerar Base)

No painel (Frontend), existem dois botões com funções diferentes:

1.  **Botão "🗑️ Limpar" (ao lado da seleção):** apenas reseta a sua tela. **NÃO apaga nenhum arquivo** do servidor. Útil para limpar a seleção atual.
2.  **Botão "🗑️ Zerar Gráficos e Registros" (em Ferramentas Administrativas):** Esse é o comando real de limpeza. Ele apaga os resultados do banco de dados (Redis) e **deleta todos os arquivos físicos** (.csv, .xlsx, .md) da pasta de relatórios. Use com cautela!

### 📋 Comandos Úteis para Gestão via Terminal

**1. Listar relatórios existentes no servidor:**
```bash
kubectl exec deployment/classificador-api -n classificador -- ls -lh /app/relatorios/
```

**2. Baixar um relatório para seu computador local:**
```bash
# Primeiro, pegue o nome real do pod da API
export API_POD=$(kubectl get pod -l app=classificador-api -n classificador -o jsonpath="{.items[0].metadata.name}")

# Depois, copie o arquivo desejado
kubectl cp classificador/${API_POD}:/app/relatorios/NOME_DO_ARQUIVO.xlsx ./meu_relatorio_local.xlsx
```

**3. Limpar relatórios antigos via terminal (Cuidado!):**
```bash
kubectl exec deployment/classificador-api -n classificador -- rm /app/relatorios/*.csv
```

---

## 12. 🚀 Portabilidade: Como usar em um novo projeto

Se você quiser clonar este repositório para usar em outro projeto ou servidor, siga estes **3 passos obrigatórios** para o motor funcionar:

1.  **Configurações (.env):** O arquivo `.env` não sobe para o Git por segurança. Você precisará criá-lo na raiz do novo projeto com as suas chaves (`GEMINI_API_KEY`, `GROQ_API_KEY`, `HF_TOKEN`, etc.).
2.  **RAG (Base de Padrões):** O banco `vector_store.json` também é ignorado pelo Git devido ao seu tamanho. Você deve:
    *   Copiar o seu `vector_store.json` atual para a pasta `data/` do novo projeto.
    *   Seguir os comandos da **Seção 10** deste guia para carregar o arquivo no volume do Kubernetes após o primeiro deploy.
3.  **Deploy:** Com o Minikube e Docker rodando, basta executar:
    ```bash
    ./scripts/deploy_minikube.sh
    ```
    O script subirá automaticamente o Redis, a API, o Worker e o Frontend, deixando o sistema pronto para uso.

---

## 13. 🧹 Manutenção e Limpeza (Parar/Apagar)

Se você precisar parar o sistema ou remover os containers do seu cluster Kubernetes:

### 13.1 Parar o sistema temporariamente
Se você quer que as configurações continuem lá, mas os containers parem de rodar:
```bash
kubectl scale deployment/classificador-api --replicas=0 -n classificador
kubectl scale deployment/classificador-worker --replicas=0 -n classificador
kubectl scale deployment/classificador-frontend --replicas=0 -n classificador
```

### 13.2 Apagar tudo (Remove os containers e serviços)
Para remover completamente a infraestrutura do cluster (exceto os dados persistentes):
```bash
kubectl delete -f plataforma_api/k8s/
```
*Isso apaga os Pods, Deployments, HPAs e Services.*

### 13.3 Reiniciar um container específico
Se um pod estiver travado, basta deletá-lo. O Kubernetes criará um novo automaticamente em segundos:
```bash
kubectl delete pod <NOME_DO_POD> -n classificador
```

### 13.4 Limpar TUDO (Reset Completo da Máquina)
Se você quer deixar a máquina **zero bala** para um novo deploy, removendo inclusive seus relatórios e bancos de dados:

**A. Remover infra e dados:**
```bash
kubectl delete -f plataforma_api/k8s/
kubectl delete pvc --all -n classificador
```
*Atenção: O comando `delete pvc` apaga os arquivos de relatórios e a base RAG que enviamos.*

**B. (Opcional) Limpar o Minikube do zero:**
Se quiser resetar o cluster inteiro e começar do absoluto zero:
```bash
minikube delete
minikube start --cpus 8 --memory 16384
```

---
*Documentação v4.1 - Classificador de Chamadas Híbrido* 🤖🦾





