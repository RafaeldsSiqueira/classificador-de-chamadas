#!/bin/bash
# scripts/assemble_gpu_worker.sh
# Cria um pacote autossuficiente para deploy em servidor GPU

TARGET_DIR="plataforma_api/gpu_worker"
mkdir -p $TARGET_DIR

echo "📦 Montando pacote em $TARGET_DIR..."

# 1. Copia Source Code (Core)
cp -r src $TARGET_DIR/src

# 2. Copia Scripts necessários
mkdir -p $TARGET_DIR/scripts
cp scripts/worker_redis.py $TARGET_DIR/scripts/
cp scripts/limpar_padroes_humanos.py $TARGET_DIR/scripts/ 

# 3. Copia Arquivos de Configuração
cp requirements.txt $TARGET_DIR/
cp .env $TARGET_DIR/ 2>/dev/null || echo "⚠️ .env não copiado (segurança)"

# 4. Cria Dockerfile Otimizado
cat > $TARGET_DIR/Dockerfile <<EOF
FROM python:3.10-slim

WORKDIR /app

# Instala dependências do sistema (ffmpeg, git, libsndfile)
RUN apt-get update && apt-get install -y \
    ffmpeg \
    git \
    libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

# Copia e instala requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia código fonte
COPY src/ /app/src/
COPY scripts/ /app/scripts/

# Define PYTHONPATH
ENV PYTHONPATH=/app/src:/app

# Comando de execução
CMD ["python3", "scripts/worker_redis.py"]
EOF

echo "✅ Pacote GPU montado em $TARGET_DIR"
echo "👉 Para testar: cd $TARGET_DIR && docker build -t classificador-worker ."
