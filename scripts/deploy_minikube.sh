#!/bin/bash
# ==============================================================================
# DEPLOY KUBERNETES ZERO-CLICK (Desenvolvimento Local & VMs de Teste)
# Cura definitiva para a síndrome de "Na minha máquina funciona".
# ==============================================================================
set -e

echo "🚀 Iniciando Deploy Zero-Click do Classificador v4.1..."

# 1. Validação de Pré-requisitos Nativos
if ! command -v docker &> /dev/null; then
    echo "❌ Erro Fatal: O Docker não está instalado nesta máquina. Instale o Docker Engine antes de continuar."
    exit 1
fi

if [ ! -f ".env" ]; then
    echo "❌ Erro Fatal: Arquivo .env não encontrado na raiz do projeto. Copie de .env.example e configure suas chaves!"
    exit 1
fi

# 2. Instalação e Configuração do Kubectl (Se precisar)
if ! command -v kubectl &> /dev/null; then
    echo "📦 Instalando kubectl..."
    curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
    sudo install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl
    rm kubectl
fi

# 3. Instalação e Subida do Minikube (Se precisar)
if ! command -v minikube &> /dev/null; then
    echo "📦 Instalando Minikube..."
    curl -LO https://storage.googleapis.com/minikube/releases/latest/minikube-linux-amd64
    sudo install minikube-linux-amd64 /usr/local/bin/minikube
    rm minikube-linux-amd64
fi

# Checar se Minikube já está rodando
if ! minikube status | grep -q "host: Running"; then
    echo "⚙️  Ligando Turbinas: Subindo Minikube com 7 CPUs e 15GB de RAM..."
    minikube start --memory=15000 --cpus=7 --disk-size=60g --driver=docker
fi

echo "🔌 Ativando Roteamento (Ingress & Metrics)..."
minikube addons enable ingress
minikube addons enable metrics-server

# 4. Sincroniza src/ → gpu_worker/src/ (garante que ambos estejam idênticos)
echo "🔁 Sincronizando src/ → plataforma_api/gpu_worker/src/..."
rsync -a --checksum src/ plataforma_api/gpu_worker/src/
echo "   ✅ Código fonte sincronizado."

echo "🧹 Limpando cache do Python (__pycache__) para evitar código velho nas imagens Docker..."
find . -type d -name "__pycache__" -exec rm -rf {} +
find . -type f -name "*.pyc" -delete

# 5. Build de Imagens Docker Nativas do Cluster
echo "🐳 Redirecionando contexto Docker para dentro do Minikube..."
eval $(minikube docker-env)

echo "🔨 [1/3] Construindo Imagem: API Gateway..."
docker build -t meu-classificador-api:latest -f plataforma_api/services/api/Dockerfile.api . > /dev/null

echo "🔨 [2/3] Construindo Imagem: Worker (Whisper/Pyannote)..."
docker build -t meu-classificador-worker:latest -f plataforma_api/services/worker/Dockerfile.worker . > /dev/null

echo "🔨 [3/3] Construindo Imagem: Frontend (Streamlit)..."
docker build -t meu-classificador-frontend:latest -f plataforma_api/frontend/Dockerfile plataforma_api/frontend/ > /dev/null

# 5. Criptografia On-The-Fly (Lendo Chaves Reais)
echo "🔐 Injetando Chaves do .env com Segurança..."
source .env

# Evitar falhar caso o namespace já exista
kubectl create namespace classificador --dry-run=client -o yaml | kubectl apply -f -

echo "   > Criptografando .env para Kubernetes Secrets"
kubectl create secret generic app-secrets \
  --from-literal=gemini-api-key="$GEMINI_API_KEY" \
  --from-literal=groq-api-key="$GROQ_API_KEY" \
  --from-literal=hf-token="$HF_TOKEN" \
  --from-literal=api-key="${API_SECRET_KEY:-default123}" \
  -n classificador \
  --dry-run=client -o yaml | kubectl apply -f -

# 6. Apply da Infraestrutura (na ordem correta de dependências)
echo "🏗️  Erguendo Arquitetura..."
kubectl apply -f plataforma_api/k8s/01-configmap.yaml        # Variáveis de ambiente
kubectl apply -f plataforma_api/k8s/02-redis.yaml            # Redis + PVC Redis
kubectl apply -f plataforma_api/k8s/02-shared-storage.yaml  # PVCs compartilhados (uploads, relatorios, rag-data)
kubectl apply -f plataforma_api/k8s/03-api.yaml              # API Gateway
kubectl apply -f plataforma_api/k8s/04-worker.yaml           # Worker Whisper
kubectl apply -f plataforma_api/k8s/05-frontend.yaml         # Frontend Streamlit + Ingress
kubectl apply -f plataforma_api/k8s/06-hpa.yaml              # Auto-scaling (API: até 8x, Worker: até 5x)


# 7. Sincronização e Reinício (Garante que a última versão do código suba)
echo "🔄 Sincronizando: Reiniciando Pods para carregar imagens novas..."
kubectl rollout restart deployment classificador-api -n classificador
kubectl rollout restart deployment classificador-worker -n classificador
kubectl rollout restart deployment classificador-frontend -n classificador

# Aguarda um pouco para os nomes novos aparecerem no log
sleep 2

echo ""
echo "================================================================="
echo "✅ BINGO! Deploy Realizado e Pods Reiniciados com Sucesso."
echo "================================================================="
echo "🌐 Acesse o painel colando esse(s) IP(s) no seu Navegador:"
minikube ip
echo "Se o IP não resolver, rode em outro terminal: minikube tunnel"
echo ""
echo "📊 Para verificar o nascimento dos seus pods, rode:"
echo "kubectl get pods -n classificador -w"
echo "================================================================="

