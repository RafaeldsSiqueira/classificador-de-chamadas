# PLANO DE MELHORIAS OPEN SOURCE - v4.2

**Criado em:** 28/12/2024  
**Atualizado em:** 06/04/2026  
**Status:** Em Andamento — 2 de 4 melhorias implementadas  
**Versão Atual:** v4.2 (Classificador com RAG ChromaDB + API Kubernetes)

---

## OBJETIVO

Evoluir o classificador com melhorias técnicas usando tecnologias 100% open source, mantendo compatibilidade retroativa entre versões.

---

## RESUMO DE STATUS

| Melhoria | Status | Versão Entregue |
|---|---|---|
| Sentence Transformers (Embeddings Locais) | ✅ Implementado | v4.1 |
| Docker + Containerização | ✅ Implementado | v4.0 |
| Logging Estruturado | ❌ Pendente | — |
| MLflow (Active Learning) | ❌ Pendente | — |

---

## MELHORIAS IMPLEMENTADAS

### 1. Sentence Transformers — Embeddings Locais

**Status:** ✅ **IMPLEMENTADO em v4.1**

A proposta original era substituir os embeddings da Google API pelo modelo local `paraphrase-multilingual-mpnet-base-v2`. Implementamos com o modelo `all-MiniLM-L6-v2` (384 dimensões), que oferece melhor equilíbrio entre velocidade e precisão para português.

**O que foi feito:**
- `src/rag_search.py` reescrito para usar `chromadb.PersistentClient`
- Embeddings gerados localmente via `SentenceTransformer("all-MiniLM-L6-v2")`
- Script `scripts/migrar_rag_para_chroma.py` para migração one-shot do JSON legado
- Fallback automático para `vector_store.json` se ChromaDB não existir

**Resultado real alcançado vs proposta:**

| Aspecto | Proposto | Entregue |
|---|---|---|
| Modelo | `paraphrase-multilingual-mpnet-base-v2` | `all-MiniLM-L6-v2` |
| Dimensões | 768 | 384 (mais leve) |
| Latência de busca | estimada | < 50ms (HNSW) |
| Custo de API | Eliminado | Eliminado ✅ |
| Privacidade | 100% local | 100% local ✅ |
| Offline | Sim | Sim ✅ |

---

### 2. Docker + Containerização

**Status:** ✅ **IMPLEMENTADO em v4.0**

A proposta era criar um `Dockerfile` + `docker-compose.yml` simples. Entregamos uma arquitetura muito mais robusta: **3 containers orquestrados via Kubernetes (Minikube)**.

**O que foi entregue:**
- `plataforma_api/Dockerfile.api` — FastAPI + Redis
- `plataforma_api/Dockerfile.worker` — Whisper + Pyannote + classificador
- `plataforma_api/Dockerfile.frontend` — Streamlit
- `plataforma_api/k8s/` — 7 YAMLs de deploy Kubernetes
- `scripts/deploy_minikube.sh` — Deploy automatizado completo
- HPA configurado: worker (max 2 réplicas), API (max 6 réplicas)

**Variáveis de ambiente configuráveis via `plataforma_api/.env`.**

---

## MELHORIAS PENDENTES

### 3. Logging Estruturado (Substituir print())

**Status:** ❌ Pendente  
**Prioridade:** Alta — afeta diagnóstico em produção

**Problema atual:**  
O sistema usa ~96 chamadas `print()` espalhadas em 4 arquivos. Em produção (Kubernetes), esses prints aparecem misturados nos logs do pod sem contexto (sem timestamps estruturados, sem níveis de severidade, sem request IDs).

**Arquivos afetados:**
- `src/classifier.py` (~29 prints)
- `src/classifier_llm.py` (~28 prints)
- `src/rag_search.py` (~5 prints)
- `src/generate_report.py` (~7 prints)

**Solução proposta:**

Criar `src/utils/logger.py` com `StructuredLogger` baseado em `logging` nativo do Python:

```python
# ANTES:
print(f"Carregando modelo Whisper: {model_size}...")

# DEPOIS:
from src.utils.logger import get_logger
logger = get_logger(__name__)
logger.info("Carregando modelo Whisper", extra={"model_size": model_size})
```

**Configuração via variavel de ambiente:**
```bash
LOG_LEVEL=INFO  # DEBUG, INFO, WARNING, ERROR, CRITICAL
LOG_FORMAT=json  # json (producao) ou text (desenvolvimento)
```

**Esforço estimado:** 3-4 horas  
**Risco:** Baixo (sem breaking changes)

---

### 4. MLflow — Active Learning e Tracking

**Status:** ❌ Pendente  
**Prioridade:** Média — melhoria de qualidade de longo prazo

**Objetivo:**  
Rastrear automaticamente os áudios classificados como `candidato_rag=True` (ou seja, áudios que o RAG não reconheceu com confiança) para identificar padrões novos que deveriam ser adicionados ao ChromaDB.

**Arquivos a criar:**
- `src/active_learning/tracker.py` — Grava candidatos no MLflow
- `src/active_learning/analyzer.py` — Agrupa candidatos similares

**Arquivos a modificar:**
- `src/classifier_llm.py` — Integrar tracking pós-classificação

**Uso:**
```bash
# Iniciar dashboard de análise
mlflow ui --port 5000
# Acessa: http://localhost:5000
```

**Requisitos adicionais:**
```txt
mlflow>=2.8.0
```

**Esforço estimado:** 4-6 horas  
**Risco:** Baixo (additive, sem breaking changes)

---

## COMPATIBILIDADE

Todas as melhorias pendentes são **backward compatible**:

- Logging: substitui `print()` sem alterar a interface pública das classes
- MLflow: tracking adicional, não interfere no fluxo de classificação

---

## PREREQUISITOS PARA IMPLEMENTAR O LOGGING

1. Confirmar que o Kubernetes não trunca logs > 10MB (ajustar `RotatingFileHandler`)
2. Definir padrão de `request_id` para rastrear um audio do Redis até o resultado
3. Garantir que logs do worker em JSON sejam parseáveis pelo `kubectl logs`

---

## DECISAO: QUANDO IMPLEMENTAR

- **Logging**: Implementar antes do próximo deploy em produção com carga real (lotes > 500 arquivos/dia)
- **MLflow**: Implementar após 30 dias de operação em produção, quando houver dados suficientes de `candidato_rag` para análise

---

**Autor:** Análise Técnica  
**Revisado em:** 06/04/2026

