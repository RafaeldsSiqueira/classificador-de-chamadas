# Plataforma de Classificação v2 (Microserviços) 🚀

Esta pasta contém a nova arquitetura baseada em API e Workers.

## Estrutura
- `docker-compose.yml`: Orquestrador dos serviços (API + Worker + Redis).
- `services/api`: API Gateway (FastAPI) - Leve e rápido.
- `services/worker`: Processador (Whisper/Forense) - Pesado, roda em background.

## Como Rodar (Localmente)

1. **Pré-requisitos**:
   - Docker e Docker Compose instalados.
   - GPU Nvidia (Opcional, mas recomendado para produção).

2. **Subir os serviços**:
   ```bash
   # Rodar na pasta plataforma_api
   docker-compose up --build
   ```

3. **Testar a API**:
   - Acesso ao Swagger UI (Interativo): [http://localhost:8000/docs](http://localhost:8000/docs)
   - **Triagem Síncrona (Tempo Real para PABX)**: `POST /v1/audio/triage` (Devolve o resultado na hora analisando texto e a acústica avançada, incluindo ZCR e RMS para áudios curtos).
   - Enviar áudio para Fila Lote: `POST /v1/classify`
   - Verificar status da Fila: `GET /v1/jobs/{job_id}`

## Configuração
As variáveis de ambiente são carregadas do arquivo `.env` na raiz do projeto (passado para o container).

### Principais Variáveis:
- `CELERY_BROKER_URL`: URL do Redis.
- `USE_GPU`: `true` ou `false`.
- `GROQ_API_KEY`: Chave da Groq (para o Worker).
- `GEMINI_API_KEY`: Chave do Gemini (para o Worker).

## Monitoramento
- **Redis**: [http://localhost:6379](http://localhost:6379) (Sem UI nativa, usar Redis Commander se necessário).
- **Worker Logs**: `docker-compose logs -f worker`
