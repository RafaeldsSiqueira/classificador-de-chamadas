# 🚢 Guia de Deploy — Kubernetes (Classificador de Chamadas v4.1)

## Arquitetura k8s

```
Internet
   │
   ▼
[Ingress NGINX]                  ← Porta pública única (URL do sistema)
   │         │
   │         └─── /api ──────────▶ [api-service:8000]
   │                                      │
   └──────── / ──────────▶ [frontend-service:8501]
                                          │
                          [classificador-api Pod x2]
                                  │
                           [redis-service:6379]
                                  │
                         [classificador-worker Pod x1-5]
```

### O Que Cada Container Faz?

*   **`classificador-api`:** É o "garçom". Ele recebe os áudios do Painel Web ou via chamadas REST (`/v1/classify`), checa se os dados estão corretos e joga o arquivo na fila do Redis. É muito leve, responde rápido e nunca roda a IA diretamente por conta própria.
*   **`redis`:** É a "memória temporária" (e o pulmão do sistema). Ele segura a lista de chamadas pendentes e distribui para os Workers. Tem disco persistente (`PVC`) para não perder os áudios agendados caso o servidor reinicie.
*   **`classificador-worker`:** É o motor "braçal". Ele fica em silêncio escutando o Redis. Quando chega um áudio, 1 Worker pega. Dentro deste container rola o poder computacional massivo (Whisper Turbo + Pyannote Diarization + LLM Gemini/Groq). Escala automaticamente graças ao `HPA`.
*   **`classificador-frontend`:** É o Dashboard Visual feito em Streamlit. Hospeda as abas interativas, gestão RAG visual, upload Drag-And-Drop e consumo de dados de banco.

---

## ⚡ Automação Zero-Click (A Cura do "Na Minha Máquina Funciona")

Se você clonar este repositório em um servidor Ubuntu virgem (VM ou PC novo) que só tenha o Docker instalado, você **não precisa rodar passo-a-passo**. Nós criamos o Gatilho Mágico:

```bash
chmod +x scripts/deploy_minikube.sh
./scripts/deploy_minikube.sh
```

Esse script faz tudo sozinho:
1. Instala e configura `kubectl` e `minikube` (se não existirem).
2. Sobe o cluster dimensionando a CPU e RAM correta.
3. Transforma seu arquivo `.env` em um Secret do Kubernetes automaticamente (criptografia on-the-fly).
4. Compila as 3 imagens Docker já apontando para a rede interna do Minikube.
5. Injeta os manifestos de infraestrutura (Redis, API, Worker, HPA, Ingress).
6. Te cospe o Link final pronto pro uso!

---

## Pré-requisitos

### 1. Instalar Minikube (Desenvolvimento Local)
```bash
# Linux
curl -LO https://storage.googleapis.com/minikube/releases/latest/minikube-linux-amd64
sudo install minikube-linux-amd64 /usr/local/bin/minikube

# Subir o cluster local
minikube start --memory=8192 --cpus=4

# Habilitar addons necessários
minikube addons enable ingress
minikube addons enable metrics-server
```

### 2. Build das Imagens Docker
> ⚠️ As imagens precisam estar visíveis para o cluster Minikube.
```bash
# Aponta o Docker para o registry do Minikube
eval $(minikube docker-env)

cd /home/rafael/meu_classificador

# Builda as 3 imagens
docker build -t meu-classificador-api:latest \
  -f plataforma_api/services/api/Dockerfile.api .

docker build -t meu-classificador-worker:latest \
  -f plataforma_api/services/worker/Dockerfile.worker .

docker build -t meu-classificador-frontend:latest \
  -f plataforma_api/frontend/Dockerfile plataforma_api/frontend/
```

---

## Deploy Completo (Ordem Correta!)

### Passo 1: Configurar os Secrets com as Chaves Reais
```bash
# ⚠️ Substituir pelos valores reais antes de executar
kubectl create secret generic app-secrets \
  --from-literal=gemini-api-key=SUA_CHAVE_GEMINI \
  --from-literal=groq-api-key=SUA_CHAVE_GROQ \
  --from-literal=hf-token=SEU_TOKEN_HF \
  --from-literal=api-key=SUA_API_KEY_INTERNA \
  -n classificador
```

### Passo 2: Aplicar todos os manifestos em ordem
```bash
cd plataforma_api/k8s

kubectl apply -f 00-namespace.yaml     # Cria o namespace isolado
kubectl apply -f 01-configmap.yaml     # Variáveis de configuração
kubectl apply -f 02-redis.yaml         # Redis (fila de jobs)
kubectl apply -f 03-api.yaml           # API FastAPI (gateway)
kubectl apply -f 04-worker.yaml        # Worker Whisper (processamento)
kubectl apply -f 05-frontend.yaml      # Dashboard Streamlit + Ingress
kubectl apply -f 06-hpa.yaml           # Auto-scaling
```

### Passo 3: Verificar se tudo subiu
```bash
# Ver todos os recursos no namespace
kubectl get all -n classificador

# Esperar todos os Pods ficarem no status "Running"
kubectl get pods -n classificador -w

# Ver o IP do Ingress (onde o painel está disponível)
kubectl get ingress -n classificador
```

---

## Acessar o Sistema

### Minikube Local
```bash
# Pega o IP do Minikube
minikube ip
# Exemplo: 192.168.49.2

# Adiciona no /etc/hosts para acessar por nome
echo "192.168.49.2 classificador.local" | sudo tee -a /etc/hosts

# Acessa no browser:
# http://classificador.local/       (Painel Streamlit)
# http://classificador.local/docs   (Swagger da API)
```

### Tunel Minikube (alternativa mais simples)
```bash
minikube tunnel
# OU
minikube service frontend-service -n classificador --url
```

---

## Comandos Úteis de Monitoramento

```bash
# Atualizar Variáveis de Ambiente (.env) sem fazer build novamente
# Use sempre que editar o .env para injetar a nova chave e forçar o restart dos Pods 
source .env
kubectl create secret generic app-secrets \
  --from-literal=gemini-api-key="$GEMINI_API_KEY" \
  --from-literal=groq-api-key="$GROQ_API_KEY" \
  --from-literal=hf-token="$HF_TOKEN" \
  --from-literal=api-key="${API_SECRET_KEY:-default123}" \
  -n classificador \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl rollout restart deployment classificador-worker -n classificador

# Ver logs da API em tempo real
kubectl logs -f deployment/classificador-api -n classificador

# Ver logs do Worker em tempo real (Para acompanhar o progresso de transcrição e chamadas em fila)
kubectl logs -f deployment/classificador-worker -n classificador

# Ver uso de CPU/RAM de cada Pod
kubectl top pods -n classificador

# Escalar o Worker manualmente (para testes)
kubectl scale deployment classificador-worker --replicas=3 -n classificador

# Ver histórico de escalonamento do HPA
kubectl describe hpa classificador-worker-hpa -n classificador

# Deletar tudo e recomeçar
kubectl delete namespace classificador
```

---

## Troubleshooting

| Sintoma | Diagnóstico | Solução |
|---------|-------------|---------|
| Pod em `Pending` | Recursos insuficientes | `kubectl describe pod <nome> -n classificador` |
| Pod em `CrashLoopBackOff` | Erro na aplicação | `kubectl logs <pod> -n classificador --previous` |
| Ingress não responde | Controller não instalado | `minikube addons enable ingress` |
| ImagePullBackOff | Imagem não encontrada | Rodar `eval $(minikube docker-env)` antes do build |
| Secrets não carregam | Namespace errado | `kubectl get secrets -n classificador` |
