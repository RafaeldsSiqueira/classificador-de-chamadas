FROM python:3.10-slim

WORKDIR /app

# Instala dependências do sistema (ffmpeg, git, libsndfile)
RUN apt-get update && apt-get install -y     ffmpeg     git     libsndfile1     && rm -rf /var/lib/apt/lists/*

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
