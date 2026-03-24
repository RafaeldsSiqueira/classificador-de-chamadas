# ==============================================================================
# Dockerfile.frontend (Dashboard Streamlit)
# Container leve para o painel de operação. Não inclui modelos de IA.
# ==============================================================================

FROM python:3.10-slim

WORKDIR /app

# ---- Dependências Python do Frontend ----
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ---- Código do Frontend ----
COPY . .

# ---- Porta Streamlit ----
EXPOSE 8501

# ---- Comando de Start ----
# O app.py do Streamlit está em /app/frontend/app.py dentro do container
# (montado via volume: ./frontend:/app/frontend no docker-compose)
CMD ["streamlit", "run", "frontend/app.py", "--server.address=0.0.0.0", "--server.port=8501"]
