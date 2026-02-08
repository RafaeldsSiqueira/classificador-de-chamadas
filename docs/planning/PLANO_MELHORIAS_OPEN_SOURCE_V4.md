# 📋 PLANO DE MELHORIAS OPEN SOURCE - v4.0

**Data:** 28/12/2024  
**Status:** 📝 Proposta para Análise Futura  
**Versão Base:** v3.0 (Whisper Medium + RAG)

---

## 🎯 OBJETIVO

Criar uma versão melhorada (v4.0) com melhorias técnicas usando tecnologias 100% open source, mantendo compatibilidade com a v3.0.

**Este documento é uma PROPOSTA** para análise futura. As implementações NÃO foram aplicadas ainda.

---

## ✅ MELHORIAS PROPOSTAS

### 1. 📊 Logging Estruturado (Substituir 96+ `print()`)

**Status:** ⏳ Proposto (não implementado)

**Arquivos que seriam modificados:**
- `src/classifier.py` (29 ocorrências de `print()`)
- `src/classifier_llm.py` (28 ocorrências)
- `src/rag_search.py` (5 ocorrências)
- `src/generate_report.py` (7 ocorrências)

**Arquivos que seriam criados:**
- `src/utils/logger.py` - Logger estruturado
- `src/utils/__init__.py`

**Funcionalidades:**
- Logging estruturado (formato JSON)
- Rotação automática de arquivos (10MB, 5 backups)
- Níveis: DEBUG, INFO, WARNING, ERROR, CRITICAL
- Output: Console (formatado legível) + Arquivo (JSON estruturado)
- Contexto: Request IDs, timestamps, módulos

**Benefícios:**
- ✅ Debug 10x mais rápido
- ✅ Logs organizados e pesquisáveis
- ✅ Zero custo (Python nativo)
- ✅ Sem dependências externas

**Exemplo de código:**
```python
# ANTES:
print(f"Carregando modelo Whisper: {model_size}...")

# DEPOIS:
from src.utils.logger import StructuredLogger
logger = StructuredLogger()
logger.info("Carregando modelo Whisper", model_size=model_size)
```

---

### 2. 🎯 Sentence Transformers (Embeddings Locais)

**Status:** ⏳ Proposto (não implementado)

**Arquivos que seriam modificados:**
- `src/rag_search.py` - Substituir Google Embeddings API

**Arquivos que seriam criados:**
- `src/utils/embeddings.py` - Wrapper para Sentence Transformers

**Funcionalidades:**
- Modelo: `paraphrase-multilingual-mpnet-base-v2`
- Embeddings 100% locais (sem API)
- Fallback para Google API (opcional, via config)
- Cache de embeddings (futuro)

**Comparação:**

| Aspecto | Atual (Google API) | Proposto (Sentence Transformers) |
|---------|-------------------|----------------------------------|
| Precisão | 85% | 88-90% (+3-5%) |
| Custo | $0.0001/1k tokens | $0.00 (gratuito) |
| Privacidade | Cloud (parcial) | 100% Local ✅ |
| Offline | ❌ | ✅ Funciona |
| RAM adicional | 0MB | +500MB |
| Disco adicional | 0MB | +420MB (download único) |

**Benefícios:**
- ✅ +3-5% precisão (modelo multilingual melhor para português)
- ✅ 100% local (privacidade total)
- ✅ Zero custo (sem API)
- ✅ Funciona offline
- ✅ Economia de 20-30% no custo total

**Configuração:**
```bash
# Variável de ambiente (padrão: true = local)
USE_LOCAL_EMBEDDINGS=true

# Se false, usa Google API (compatibilidade com v3.0)
USE_LOCAL_EMBEDDINGS=false
```

---

### 3. 🧠 MLflow (Active Learning)

**Status:** ⏳ Proposto (não implementado)

**Arquivos que seriam criados:**
- `src/active_learning/__init__.py`
- `src/active_learning/tracker.py` - MLflow tracker
- `src/active_learning/analyzer.py` - Análise de candidatos

**Arquivos que seriam modificados:**
- `src/classifier.py` - Integrar tracking de candidatos RAG
- `src/classifier_llm.py` - Tracking de classificações

**Funcionalidades:**
- Track automático de candidatos RAG (`candidato_rag = True`)
- Métricas: confidence, frequency, accuracy
- Dashboard web local (MLflow UI - porta 5000)
- Análise de padrões e sugestões automáticas
- Agrupamento de padrões similares

**Benefícios:**
- ✅ Tracking automático (sem intervenção manual)
- ✅ Dashboard visual (MLflow UI)
- ✅ Sugestões inteligentes de novos padrões
- ✅ Zero custo (open source)

**Requisitos:**
- RAM: +100MB
- Disco: +50MB + espaço para runs MLflow
- Porta: 5000 (MLflow UI, opcional)

**Uso:**
```bash
# Inicia dashboard web
mlflow ui --port 5000

# Acessa: http://localhost:5000
# Visualiza candidatos RAG, métricas, sugestões
```

---

### 4. 🐳 Docker (Containerização)

**Status:** ⏳ Proposto (não implementado)

**Arquivos que seriam criados:**
- `Dockerfile` - Imagem Docker otimizada
- `docker-compose.yml` - Orquestração local
- `.dockerignore` - Otimizar build
- `scripts/docker-entrypoint.sh` - Script de entrada

**Funcionalidades:**
- Container Docker completo
- Multi-stage build (otimizado para tamanho)
- Volume mounts para dados/resultados
- Variáveis de ambiente configuráveis
- MLflow UI como serviço separado (docker-compose)

**Benefícios:**
- ✅ Deploy fácil (uma imagem)
- ✅ Ambiente isolado e reproduzível
- ✅ Distribuição simples
- ✅ CI/CD ready

**Tamanho estimado da imagem:**
- Base: ~150MB (Python slim)
- Dependências: ~800MB
- Whisper Medium: ~1.5GB (baixado na primeira execução)
- Sentence Transformers: ~420MB (baixado na primeira execução)
- **Total final: ~3-4GB**

**Uso:**
```bash
# Build
docker build -t call-classifier:v4.0 .

# Run
docker run -v $(pwd)/data:/app/data \
           -v $(pwd)/amostras:/app/amostras \
           -e GEMINI_API_KEY=$GEMINI_API_KEY \
           call-classifier:v4.0
```

---

## 📦 DEPENDÊNCIAS NOVAS

### Requirements Atualizado

```txt
# Dependências existentes (manter)
librosa
numpy
faster-whisper
scipy
soundfile
google-generativeai  # Mantém para LLM (Gemini)
groq  # Mantém para fallback
tenacity
python-dotenv
xlsxwriter
scikit-learn
webrtcvad

# Novas dependências (adicionar)
sentence-transformers>=2.2.0  # Embeddings locais
mlflow>=2.8.0                  # Active Learning tracking
```

**Nota:** `feast` foi removido da proposta inicial por complexidade. Pode ser adicionado futuramente.

---

## 📁 ESTRUTURA DE ARQUIVOS PROPOSTA

```
classificador-de-chamadas-hibrido-com-rag/
├── src/
│   ├── classifier.py              # ✅ Modificado (logging)
│   ├── classifier_llm.py          # ✅ Modificado (logging + tracking)
│   ├── rag_search.py              # ✅ Modificado (sentence-transformers)
│   ├── generate_report.py         # ✅ Modificado (logging)
│   ├── padroes_operadoras.py      # ✅ Mantido (sem mudanças)
│   ├── utils/                     # ✨ NOVO
│   │   ├── __init__.py
│   │   ├── logger.py              # ✨ NOVO: Logging estruturado
│   │   └── embeddings.py          # ✨ NOVO: Sentence Transformers
│   └── active_learning/           # ✨ NOVO
│       ├── __init__.py
│       ├── tracker.py             # ✨ NOVO: MLflow tracker
│       └── analyzer.py            # ✨ NOVO: Análise de padrões
├── scripts/
│   └── [mantidos]                 # ⚠️ Logging nos principais apenas
├── tests/
│   └── [mantidos]                 # ✅ Sem mudanças
├── docs/
│   └── DOCUMENTATION.md           # ✅ ATUALIZADO
├── data/
│   └── [mantido]                  # ✅ Sem mudanças
├── logs/                          # ✨ NOVO (criado pelo logger)
├── mlruns/                        # ✨ NOVO (criado pelo MLflow)
├── Dockerfile                     # ✨ NOVO
├── docker-compose.yml             # ✨ NOVO
├── .dockerignore                  # ✨ NOVO
├── requirements.txt               # ✅ ATUALIZADO
└── README.md                      # ✅ ATUALIZADO
```

---

## 🔄 COMPATIBILIDADE COM v3.0

### ✅ Mantido Igual (100% Compatível)

- Interface pública das classes (`CallClassifier`, `SmartCallClassifier`)
- Métodos principais (`classify()`, `analyze_with_llm()`)
- Formato de saída (CSV, Excel)
- Metadados (campos do resultado)

### ✅ Melhorias Internas (Transparentes)

- Logging (antes: print, depois: logger) - **mesma funcionalidade**
- Embeddings (antes: Google API, depois: Local por padrão) - **mesma interface**
- Tracking (novo, não quebra compatibilidade)

### 🔧 Configuração (Opcional)

```bash
# Embeddings: local (padrão) ou Google API (compatibilidade)
USE_LOCAL_EMBEDDINGS=true  # true = local, false = Google API

# Logger: nível de log
LOG_LEVEL=INFO  # DEBUG, INFO, WARNING, ERROR

# MLflow: diretório de tracking
MLFLOW_TRACKING_URI=./mlruns
```

---

## 📊 IMPACTO ESPERADO

### Melhorias Técnicas

| Melhoria | Impacto | Benefício |
|----------|---------|-----------|
| **Logging estruturado** | Alto | Debug 10x mais rápido, logs organizados |
| **Sentence Transformers** | Alto | +3-5% precisão, privacidade total, zero custo |
| **MLflow** | Médio | Tracking automático, dashboard visual |
| **Docker** | Médio | Deploy fácil, ambiente isolado |

### Melhorias de Performance

| Métrica | v3.0 (Atual) | v4.0 (Proposto) | Melhoria |
|---------|--------------|-----------------|----------|
| **Precisão RAG** | 85% | 88-90% | +3-5% |
| **Custo/mês** (100k áudios) | $20-50 | $15-40 | -20-30% |
| **Privacidade** | Parcial | Total | 100% |
| **RAM necessária** | ~1.6GB | ~2.2GB | +600MB |
| **Offline** | ❌ | ✅ | Funciona |

### Melhorias de Uso

- ✅ Deploy fácil (Docker)
- ✅ Tracking visual (MLflow UI)
- ✅ Logs organizados
- ✅ Ambiente isolado (container)

---

## ⚙️ REQUISITOS DO SISTEMA

### Mínimos Recomendados

- **RAM:** 4GB (recomendado: 8GB)
- **Disco:** 5GB livres (para modelos + logs + MLflow)
- **CPU:** 2 cores (recomendado: 4 cores)
- **OS:** Linux, macOS, Windows (com Docker)

### Primeira Execução

- Download Whisper Medium: ~1.5GB (~5-10 min)
- Download Sentence Transformers: ~420MB (~2-3 min)
- **Total:** ~2GB download (~10-15 min primeira vez)

---

## 🔧 FLUXO DE IMPLEMENTAÇÃO PROPOSTO

### Fase 1: Preparação (1 hora)
1. Criar estrutura de diretórios (`src/utils/`, `src/active_learning/`)
2. Atualizar `requirements.txt`
3. Criar `.dockerignore`

### Fase 2: Logger (2-3 horas)
1. Criar `src/utils/logger.py`
2. Substituir `print()` em arquivos principais
3. Testar logging

### Fase 3: Embeddings (2-3 horas)
1. Criar `src/utils/embeddings.py`
2. Modificar `rag_search.py`
3. Testar embeddings locais
4. Validar compatibilidade

### Fase 4: MLflow (2-3 horas)
1. Criar `src/active_learning/tracker.py`
2. Integrar tracking
3. Testar MLflow UI

### Fase 5: Docker (1-2 horas)
1. Criar `Dockerfile`
2. Criar `docker-compose.yml`
3. Testar build e execução

### Fase 6: Documentação (1-2 horas)
1. Atualizar `README.md`
2. Atualizar `docs/DOCUMENTATION.md`
3. Criar `docs/CHANGELOG.md`

**Tempo total estimado:** 12-18 horas

---

## ⚠️ RISCOS E CONSIDERAÇÕES

### Riscos Identificados

1. **Tamanho do Docker image** (~3-4GB)
   - Mitigação: Multi-stage build, `.dockerignore` otimizado

2. **Primeira execução lenta** (download modelos)
   - Mitigação: Documentado, cache de modelos

3. **Aumento de RAM** (+600MB)
   - Mitigação: Documentado, recomendado 4GB+ RAM

4. **Compatibilidade com vector_store.json existente**
   - Mitigação: Manter compatibilidade, testar com dados reais

### Rollback Plan

Se algo der errado:
1. Manter branch v3.0 intacta
2. Reverter mudanças específicas
3. Fallback automático para Google API (embeddings)

---

## ✅ CHECKLIST DE VALIDAÇÃO (Futuro)

Antes de commit final:

- [ ] Logger substitui todos os print() principais
- [ ] Embeddings locais funcionam corretamente
- [ ] Fallback para Google API funciona (teste com `USE_LOCAL_EMBEDDINGS=false`)
- [ ] MLflow tracking grava candidatos
- [ ] MLflow UI acessível (porta 5000)
- [ ] Dockerfile builda sem erros
- [ ] Container executa corretamente
- [ ] Testes com dados reais passam
- [ ] Documentação atualizada
- [ ] README.md atualizado
- [ ] requirements.txt atualizado

---

## 📝 NOTAS IMPORTANTES

1. **Este é um PLANO**, não uma implementação
2. Todas as mudanças são **opcionais** e **backward compatible**
3. Fallback automático para funcionalidades v3.0 se necessário
4. Zero breaking changes esperados
5. Pode ser implementado gradualmente (fase por fase)

---

## 🎯 DECISÃO FUTURA

Quando decidir implementar:

1. Revisar este documento
2. Validar requisitos de sistema
3. Testar com dados reais (amostra pequena)
4. Implementar fase por fase
5. Validar cada fase antes de prosseguir

---

**Criado em:** 28/12/2024  
**Autor:** Análise Técnica  
**Status:** 📝 Proposta para Análise




