# Relatório de Implantação e Otimização do Classificador em VM 🚀

Este documento consolida as alterações vitais de infraestrutura e aplicação necessárias para subir o *Classificador de Chamadas* (**v4.2**) em uma Máquina Virtual robusta (Ex: 24GB RAM / 14 vCPUs). Sem essas configurações, o sistema sofre de gargalos de I/O, OOMKills e erros de dimensionalidade vetorial.

## 1. Desbloqueio de Hardware do Minikube

Por padrão, o Minikube cria uma máquina virtual/container limitada a 8GB de RAM e 4 CPUs, o que imediatamente causa colapso (Load Average > 200) ao tentar rodar o Whisper + Pyannote no Kubernetes.

**Alteração Realizada:** 
No arquivo `scripts/deploy_minikube.sh`, atualizada a flag de inicialização. Deixamos o *Sweet Spot* de `20000MB` e `12 CPUs` para preservar cerca de 4.8GB e 2 Cores para a VM Hospedeira (Ubuntu) respirar, evitando Kernel Panic.
```diff
- minikube start --memory=8192 --cpus=4 --disk-size=30g --driver=docker
+ minikube start --memory=20000 --cpus=12 --disk-size=40g --driver=docker
```

## 2. Ponto de Montagem do RAG (Minikube Mount)

Diferente de Docker puro, o Minikube roda sua própria VM. O K8S não consegue ler o diretório físico do Ubuntu diretamente sem que seja estabelecida uma ponte permanente.

**Passo 1: Criar o Serviço Nativo no Linux (Systemd)**
Precisamos garantir que a ponte funcione no fundo 24hrs por dia e volte caso a VM reinicie.
Crie o arquivo de serviço:
`sudo nano /etc/systemd/system/minikube-rag-mount.service`

Cole rigorosamente este conteúdo:
```ini
[Unit]
Description=Minikube mount da pasta RAG
After=network.target

[Service]
Type=simple
User=classificadorchamadas
ExecStart=/usr/local/bin/minikube mount /home/classificadorchamadas/Documentos/classificador-de-chamadas/data:/mnt/rag-data
TimeoutSec=infinity
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Ative e inicie o serviço para mantê-lo rodando ativamente:
```bash
sudo systemctl daemon-reload
sudo systemctl enable minikube-rag-mount.service
sudo systemctl start minikube-rag-mount.service
sudo systemctl status minikube-rag-mount.service
```

**Passo 2: Configurando o YAML do Kubernetes (Removendo o Antigo)**
O arquivo `plataforma_api/k8s/02-shared-storage.yaml` define os discos do sistema. Se você acabou de trazer este código, o cluster já deve ter um `rag-data-pvc` "podre" lá dentro.
**Ação Crítica:** Delete o disco podre antes de aplicar, senão o kubernetes vai ignorar a sua nova amarração:
```bash
kubectl delete pvc rag-data-pvc -n classificador
```

Em seguida, aplique as modificações no `02-shared-storage.yaml`:
- O `hostPath` do PV (Persistent Volume) deve apontar explicitamente para o lado da ponte DE DENTRO do minikube (`/mnt/rag-data`).
- **O grande truque para ligar a ponte:** Defina `storageClassName: ""` em ambos e adicione `volumeName: rag-data-pv` no PVC. Isso impede que o Minikube tente fabricar um disco falso e obriga ele a usar seu túnel físico.

Exemplo da configuração final do RAG no YAML:
```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: rag-data-pv
spec:
  capacity:
    storage: 2Gi
  accessModes:
    - ReadWriteOnce
  storageClassName: ""          # <-- OBRIGATÓRIO (Impede discos dinâmicos)
  persistentVolumeReclaimPolicy: Retain
  hostPath:
    path: /mnt/rag-data         # <-- OBRIGATÓRIO (A ponte que entra no minikube)
    type: DirectoryOrCreate
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: rag-data-pvc
  namespace: classificador
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: ""          # <-- OBRIGATÓRIO
  volumeName: rag-data-pv       # <-- OBRIGATÓRIO (Gruda no seu túnel)
  resources:
    requests:
      storage: 2Gi
```

## 3. Otimização Brutal do Worker (Recursos e Threads)

O modelo Whisper Large consome vastos recursos. Para estabilizar a VM, implementamos um mapa estratégico de cálculo multithread para os 14 Core disponíveis.

### 🧠 Mapa Real dos 14 Cores
- **2 Cores** → Reservados para o sistema base da VM (Ubuntu, Sistema de Arquivos, SSH).
- **12 Cores** → Autorizados e dedicados integralmente ao Kubernetes (Minikube).
  - São balanceados da seguinte forma:
    - **Worker HPA (Max 2 réplicas)**: Puxa cargas extremas. Cada Worker ativo consome até **6 Cores** limitados matematicamente. Pico total seguro de 12 Cores em momentos de pico de classificação RAG simultânea.
    - **API HPA (Max 6 réplicas)**: Puxa carga leve (rede). Cada API exige apenas frações curtas de um Core (`250m` a `500m`), se distribuindo nos espaços ociosos da máquina para garantir rápida comunicação do frontend.

---

### 📄 Arquivo `plataforma_api/k8s/04-worker.yaml`
Adicione o teto matemático rígido de Threads (6) logo no fim do bloco `env:`, e atualize seus `resources:` de 5 GiB a 9 GiB para não ser derrubado pelo OOMKill:

```yaml
          env:
            # (abaixo das outras variáveis)
            - name: OMP_NUM_THREADS
              value: "6"
            - name: MKL_NUM_THREADS
              value: "6"
            - name: TORCH_NUM_THREADS
              value: "6"
            - name: NUMBA_NUM_THREADS
              value: "6"
          resources:
            requests:
              memory: "5Gi"
              cpu: "3000m"
            limits:
              memory: "9Gi"
              cpu: "6000m"
```

---

### 📄 Arquivo `plataforma_api/k8s/06-hpa.yaml`
Ajuste os valores do Autoscaler conforme a divisão estrutural de escalonamento calculada:

**Ajuste da API Gateway (Muitos acessos):**
Ela é leve e rápida; garante que o site e requests da fila encham sem travar:
```yaml
  minReplicas: 2
  maxReplicas: 6
```

**Ajuste do Worker Pesado (Classificação LLM/Whisper):**
**Aviso!** Nunca passe o `maxReplicas` de 2! Como configuramos o limite a bater `9Gi` de memória por worker, 3 workers exigiriam (27GiB), causando o colapso e morte do cluster de 20GiB em minutos.
```yaml
  minReplicas: 1
  maxReplicas: 2
```

## 4. Roteiro do Conserto do RAG (768 vs 384 Dimensões)

Ao migrar código para produção, se você reaproveitar um arquivo `vector_store.json` de um ambiente antigo, ele pode possuir vetores de dimensões elevadas (768). Como o código otimizado moderno usa o eficiente `all-MiniLM-L6-v2` (384 dimensões), a incompatibilidade matemática gera o erro: `shapes (384,) and (768,) not aligned`.

**Ação de Correção Definitiva:**
Você precisa sobrescrever as dimensões matemáticas de volta para 384, re-codificando os textos antigos usando um script embutido. 

**Passo A: Criar o script de conserto na pasta `data`**
Na própria máquina Ubuntu física (na pasta `classificador-de-chamadas/data`), crie um arquivo chamado `data/consertar_dimensoes_rag.py`:
```python
import json
from sentence_transformers import SentenceTransformer

print("Carregando modelo RAG (384 dimensões)...")
model = SentenceTransformer("all-MiniLM-L6-v2")

print("Lendo a base velha (768 dimensões)...")
with open("data/vector_store.json", "r", encoding="utf-8") as f:
    data = json.load(f)

print(f"Recalculando embeddings para {len(data)} padrões...")
for item in data:
    if "texto" in item and item["texto"]:
        item["embedding"] = model.encode(item["texto"]).tolist()

# Salvar arquivo fixado no mesmo arquivo
with open("data/vector_store.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print("✅ SUCESSO! vector_store.json atualizado para 384 dimensões.")
```

**Passo B: Rodar de dentro do Pod Mestre**
Como a pasta `data` do Ubuntu está espelhada para a pasta `/app/data` do container (pela ponte que configuramos passo 2), o Pod tem acesso a esse script.
```bash
# Entrar no worker e rodar o conversor que atualiza a base para 384D
kubectl exec -it deployment/classificador-worker -n classificador -- python3 data/consertar_dimensoes_rag.py

# Reiniciar o worker em seguida para ele carregar a base atualizada para a Memória RAM
kubectl rollout restart deployment/classificador-worker -n classificador
```

### Validação de Produção
- [x] OOMKills Mitigados
- [x] RAG Acessível
- [x] Threads Limitadas a 6.

---

## 5. Monitoramento do Deploy (Durante o Build)

O script `deploy_minikube.sh` constrói **3 imagens Docker** dentro do contexto do Minikube. Como ele roda `eval $(minikube docker-env)` internamente, as imagens ficam **dentro da VM do Minikube**, não visíveis no Docker da máquina hospedeira.

### Como monitorar em outro terminal enquanto o deploy roda:

**Ver o progresso do build das imagens (dentro do Minikube):**
```bash
eval $(minikube docker-env)
docker images | grep meu-classificador
# Coluna "CREATED" mostra quando cada imagem foi construída
# Esperado: api, worker e frontend com timestamps recentes
eval $(minikube docker-env -u)  # Volta ao contexto normal
```

**Ver uso de recursos (o Minikube consome CPU durante o build):**
```bash
docker stats --no-stream
# CONTAINER=minikube com ~20-30% CPU = build em andamento
```

**Acompanhar nascimento dos pods após o build:**
```bash
kubectl get pods -n classificador -w
# Quando AGE mostrar poucos minutos (ex: "2m") = pods novos subiram
```

### Tempo estimado por fase:
| Fase | Imagem | Tempo |
|------|--------|-------|
| 1 | `meu-classificador-api` | ~5-10 min |
| 2 | `meu-classificador-worker` | ~15-25 min (mais pesada: Torch, Whisper, Pyannote) |
| 3 | `meu-classificador-frontend` | ~3-5 min |

> **Nota:** Segundo deploy em diante é mais rápido pois o Docker aproveita camadas em cache. Só reconstrói a partir da camada que mudou (geralmente o COPY do código).

### Validação Final do Deploy
```bash
# 1. Todos os pods Running com AGE recente?
kubectl get pods -n classificador

# 2. ChromaDB carregou corretamente no worker?
kubectl logs deployment/classificador-worker -n classificador | grep -E "ChromaDB|carregado|padrões"
# Esperado: "RAG: ChromaDB carregado com 38 padrões na memória."

# 3. Zero erros de shape?
kubectl logs deployment/classificador-worker -n classificador | grep -i "shape"
# Esperado: nenhuma linha
```

---

## 6. Migração para ChromaDB (v4.2 — Substitui o JSON Legado)

A partir da v4.2, o RAG usa **ChromaDB** como banco vetorial persistente, eliminando definitivamente os erros de `shape mismatch` (384 vs 768 dimensões).

**Instalar dependências (na VM hospedeira):**
```bash
# Instalar pip se não existir
sudo apt update && sudo apt install -y python3-pip

# Instalar ChromaDB e Sentence Transformers
pip3 install "chromadb>=1.0.0" "sentence-transformers>=2.2.0" --break-system-packages
```

**Migrar o banco (executar 1 vez na VM):**
```bash
cd ~/Documentos/classificador-de-chamadas
python3 scripts/migrar_rag_para_chroma.py --force
```

**Verificar integridade:**
```bash
python3 -c "
import chromadb
client = chromadb.PersistentClient(path='data/chroma_db')
print(f'✅ {client.get_collection(\"padroes_rag\").count()} padrões no ChromaDB')
"
# Esperado: ✅ 38 padrões no ChromaDB
```

> Após a migração, o sistema usa automaticamente o ChromaDB. O `vector_store.json` é mantido como backup.

---


## 7. Roadmap: Migração para GPU (Futuro)

Se o classificador-de-chamadas no futuro crescer e justificar o aluguel de uma máquina suprema com placa de vídeo (Ex: Nvidia L4, T4, A10g), toda essa estrutura do Kubernetes será reaproveitada perfeitamente. Você só precisará atualizar as seguintes 4 chaves para liberar a Inteligência Artificial acelerada por Hardware:

1. **Na Máquina Linux Host:** Será obrigatório instalar via linha de comando os Drivers CUDA Nvidia e o pacote extra `nvidia-container-toolkit` que joga a Placa da máquina para dentro de "ambientes enjaulados".
2. **Na Geração do Minikube:** No script de deploy, atualize o comando para exigir passthrough de GPU:
   ```bash
   minikube start --memory=20000 --cpus=12 --gpus all --driver=docker
   ```
3. **No Limite do Worker (`04-worker.yaml`):** Exatamente no bloco `resources` -> `limits` de memória limitados aos 9GiB, nós injetaremos a requisição extra para monopolizar 1 ou 2 placas no seu processamento:
   ```yaml
   limits:
     nvidia.com/gpu: "1"  # Essa é a mágica para a Placa de Vídeo.
     memory: "9Gi"
     cpu: "6000m"
   ```
4. **No Sistema de Imagem (`Dockerfile.worker`):** Por conta dos cálculos paralelos, o sistema Base deixará de ser um `python-slim` e assumirá uma infraestrutura pesada (`FROM nvidia/cuda:12.1.0-runtime-ubuntu...`), de onde o PyTorch do Whisper será extraído no setup de Deploy!

