# Avaliação do Projeto + Guia ChromaDB

## 📊 Estado Atual do Projeto

### Arquitetura Geral

```
Frontend (Streamlit) → API Gateway (FastAPI) → Redis Queue → Worker (Whisper + IA)
                                                                    ↓
                                              [classifier.py] → [classifier_llm.py]
                                                                    ↓
                                              Forense → RAG (ChromaDB) → LLM (Gemini/Groq)
```

### Módulos e Status

| Módulo | Arquivo | Status | Observação |
|---|---|---|---|
| Classificador Base | `src/classifier.py` | ✅ Estável | Regras RMS, Beep, VAD |
| Classificador LLM | `src/classifier_llm.py` | ✅ Atualizado | Veto Inteligente v4.3 aplicado hoje |
| Forense | `src/forensic_analyzer.py` | ✅ Estável | 6 camadas: Espectral + Diarização + LLM |
| Diarização | `src/diarization.py` | ✅ Estável | Pyannote 3.x |
| RAG | `src/rag_search.py` | ✅ Ativo | ChromaDB + fallback JSON |
| Relatório | `src/generate_report.py` | ✅ Estável | CSV + AI Review |
| Padrões Operadoras | `src/padroes_operadoras.py` | ✅ Estável | Regex para anúncios |

### Melhorias Aplicadas Hoje (v4.3)

- **VETO DE MÁQUINA INTELIGENTE**: O forense agora distingue silêncio digital (RMS < 0.01 → MÁQUINA) de ruído de presença humana (RMS 0.01–0.05 → CLIENTE MUDO)
- **Deploy script**: `rsync` automático `src/` → `gpu_worker/src/` antes de cada build

### Pontos de Atenção

> [!WARNING]
> O `src/` da raiz e `plataforma_api/gpu_worker/src/` são cópias duplicadas. O `deploy_minikube.sh` agora sincroniza automaticamente, mas edições manuais devem ser feitas no `src/` da raiz.

> [!NOTE]
> O ChromaDB fica em `data/chroma_db/` — este diretório **não vai para o git** (`.gitignore`). Em uma nova VM, é necessário reconstruir o ChromaDB.

---

## 🗄️ Guia de Manutenção do ChromaDB

### Onde fica

```
data/
├── chroma_db/           ← banco vetorial ativo
│   └── chroma.sqlite3   ← arquivo SQLite do ChromaDB
├── vector_store.json    ← backup legado (JSON)
└── vector_store.json.backup
```

### Coleção usada

- **Nome:** `padroes_rag`
- **Modelo de embedding:** `paraphrase-multilingual-MiniLM-L12-v2` (384 dimensões, suporte nativo PT-BR)
- **Métrica:** cosine similarity
- **Threshold padrão de match:** 0.85

---

### ✅ Ver o estado atual

```bash
# Quantos padrões estão no banco
python3 -c "
import chromadb
client = chromadb.PersistentClient(path='data/chroma_db')
col = client.get_or_create_collection('padroes_rag')
print(f'Total de padrões: {col.count()}')

# Mostra os 10 primeiros
sample = col.get(limit=10, include=['documents','metadatas'])
for i, doc in enumerate(sample['documents']):
    meta = sample['metadatas'][i]
    print(f'  ID: {sample[\"ids\"][i]} | Padrão: {meta.get(\"padrao\")} | Texto: {doc[:50]}')
"
```

---

### ➕ Adicionar um novo padrão

```bash
python3 -c "
import chromadb
import hashlib
from sentence_transformers import SentenceTransformer

model = SentenceTransformer('all-MiniLM-L6-v2')
client = chromadb.PersistentClient(path='data/chroma_db')
col = client.get_or_create_collection('padroes_rag', metadata={'hnsw:space': 'cosine'})

# === EDITE AQUI ===
texto = 'sua chamada está sendo encaminhada para a caixa postal'
padrao = 'ATENDIMENTO DE MÁQUINA'
classificacao = 'ATENDIMENTO DE MÁQUINA'
origem = 'manual'
# ==================

embedding = model.encode(texto).tolist()
doc_id = hashlib.md5(texto.encode()).hexdigest()

col.upsert(
    ids=[doc_id],
    embeddings=[embedding],
    documents=[texto],
    metadatas=[{'padrao': padrao, 'classificacao': classificacao, 'origem': origem}]
)
print(f'✅ Padrão adicionado. Total agora: {col.count()}')
"
```

---

### ✏️ Corrigir / atualizar um padrão existente

> O `upsert` faz insert ou update pelo ID (hash MD5 do texto). Se o texto for o mesmo, atualiza o padrão/classificação. Se o texto mudou, use exclusão + inserção.

```bash
python3 -c "
import chromadb
import hashlib
from sentence_transformers import SentenceTransformer

model = SentenceTransformer('all-MiniLM-L6-v2')
client = chromadb.PersistentClient(path='data/chroma_db')
col = client.get_or_create_collection('padroes_rag', metadata={'hnsw:space': 'cosine'})

# === EDITE AQUI: texto EXATO que já está no banco ===
texto = 'sua chamada está sendo encaminhada para a caixa postal'
novo_padrao = 'ATENDIMENTO DE MÁQUINA'        # novo valor
nova_classificacao = 'ATENDIMENTO DE MÁQUINA'  # novo valor
# ======================================================

embedding = model.encode(texto).tolist()
doc_id = hashlib.md5(texto.encode()).hexdigest()

col.upsert(
    ids=[doc_id],
    embeddings=[embedding],
    documents=[texto],
    metadatas=[{'padrao': novo_padrao, 'classificacao': nova_classificacao, 'origem': 'correcao_manual'}]
)
print(f'✅ Padrão corrigido: {doc_id}')
"
```

---

### 🔍 Buscar padrões por texto similar

```bash
python3 -c "
import chromadb
from sentence_transformers import SentenceTransformer

model = SentenceTransformer('all-MiniLM-L6-v2')
client = chromadb.PersistentClient(path='data/chroma_db')
col = client.get_or_create_collection('padroes_rag')

# === EDITE AQUI ===
texto_busca = 'deixe sua mensagem após o sinal'
top_n = 5
# ==================

vec = model.encode(texto_busca).tolist()
results = col.query(
    query_embeddings=[vec],
    n_results=top_n,
    include=['documents','metadatas','distances']
)

print(f'Top {top_n} similares a: \"{texto_busca}\"')
for i in range(len(results['ids'][0])):
    dist = results['distances'][0][i]
    score = 1.0 - dist / 2.0
    meta = results['metadatas'][0][i]
    doc = results['documents'][0][i]
    print(f'  [{i+1}] Score: {score:.3f} | Padrão: {meta.get(\"padrao\")} | Texto: {doc[:60]}')
"
```

---

### ❌ Excluir um padrão

```bash
python3 -c "
import chromadb
import hashlib

client = chromadb.PersistentClient(path='data/chroma_db')
col = client.get_or_create_collection('padroes_rag')

# OPÇÃO 1: Excluir pelo texto exato (gera o ID automaticamente)
texto = 'texto exato do padrão a excluir'
doc_id = hashlib.md5(texto.encode()).hexdigest()

# OPÇÃO 2: Excluir pelo ID direto (use após fazer uma busca)
# doc_id = 'abc123...'  

col.delete(ids=[doc_id])
print(f'✅ Padrão excluído. Total agora: {col.count()}')
"
```

---

### 🧹 Exportar backup / Migrar para outra VM

```bash
# Exporta todos os padrões para JSON
python3 -c "
import chromadb, json

client = chromadb.PersistentClient(path='data/chroma_db')
col = client.get_or_create_collection('padroes_rag')
total = col.count()
todos = col.get(limit=total, include=['documents','metadatas','embeddings'])

backup = []
for i in range(len(todos['ids'])):
    backup.append({
        'id': todos['ids'][i],
        'texto': todos['documents'][i],
        'embedding': todos['embeddings'][i],
        'metadata': todos['metadatas'][i]
    })

with open('data/backup_chroma_$(date +%Y%m%d).json', 'w') as f:
    json.dump(backup, f, ensure_ascii=False, indent=2)

print(f'✅ {total} padrões exportados para backup.')
"
```

```bash
# Reconstrói o ChromaDB a partir do backup JSON (em nova VM)
python3 scripts/migrar_rag_para_chroma.py
```

---

### 🚨 Recuperação de Emergência — ChromaDB Inconsistente na VM

> [!CAUTION]
> Use este procedimento quando aparecer o erro `"Collection [UUID] does not exist"` nos resultados de classificação. Isso indica que o ChromaDB está com estado inconsistente (diretórios de segmentos órfãos ou SQLite vazio).

**Causa:** O ChromaDB armazena a coleção no `chroma.sqlite3` E em diretórios UUID separados (segmentos HNSW). Se o SQLite for zerado durante um deploy mas os diretórios não forem (ou vice-versa), o banco quebra silenciosamente na inicialização e explode durante a query em produção.

**One-liner de recuperação completa** (validado em produção — 07/04/2026):

```bash
# Detecta automaticamente o pod da API e reconstrói o ChromaDB do zero
POD=$(kubectl get pods -n classificador --no-headers | grep api | grep Running | head -1 | awk '{print $1}')
kubectl exec -it $POD -n classificador -- bash -c "
rm -rf /app/data/chroma_db/* && 
python3 -c \"import sys; sys.path.insert(0,'/app/src'); import json; from rag_search import RagSearchEngine; p=json.load(open('/app/data/vector_store.json')); rag=RagSearchEngine(); [rag.chunk_and_index(x.get('texto',''),x.get('padrao',''),x.get('classificacao',''),x.get('origem','json_migrado')) for x in p if x.get('texto') and x.get('padrao')]; print('Vetores:', rag.collection.count())\"
"
```

O que esse comando faz:
1. Encontra o pod da API em execução automaticamente
2. Apaga todo o conteúdo de `chroma_db/` (SQLite + diretórios de segmentos)
3. Usa o `rag_search.py` (com o modelo correto `paraphrase-multilingual-MiniLM-L12-v2`) para reindexar os 22 padrões do `vector_store.json`
4. Imprime a contagem final de vetores (esperado: ~46 vetores para 22 padrões)

**Verificar se o segundo pod também está OK** (ambos compartilham o mesmo PVC):

```bash
for POD in $(kubectl get pods -n classificador --no-headers | grep api | grep Running | awk '{print $1}'); do
    echo -n "$POD → "
    kubectl exec -it $POD -n classificador -- python3 -c "
import sys; sys.path.insert(0,'/app/src')
from rag_search import RagSearchEngine
r = RagSearchEngine()
print(f'Vetores: {r.collection.count() if not r._use_fallback else \"FALLBACK JSON\"}')" 2>&1 | tail -1
done
```

**Resultado esperado:** `Vetores: 46` em todos os pods.

> [!IMPORTANT]
> Os **Workers** carregam o `RagSearchEngine` **uma vez na inicialização** e mantêm o estado em memória. Mesmo após reconstruir o ChromaDB nos pods da API, os workers continuarão usando o banco antigo/quebrado até serem reiniciados.

**Passo final obrigatório — Reiniciar os workers:**

```bash
# Reinicia os workers para recarregarem o ChromaDB atualizado
kubectl rollout restart deployment/classificador-worker -n classificador

# Aguarda os novos pods subirem
kubectl rollout status deployment/classificador-worker -n classificador

# Confirma que os workers enxergam os 46 vetores
for POD in $(kubectl get pods -n classificador --no-headers | grep worker | grep Running | awk '{print $1}'); do
    echo -n "$POD → "
    kubectl exec -it $POD -n classificador -- python3 -c "
import sys; sys.path.insert(0,'/app/src')
from rag_search import RagSearchEngine
r = RagSearchEngine()
print(f'Vetores: {r.collection.count() if not r._use_fallback else \"FALLBACK JSON\"}')" 2>&1 | tail -1
done
```

Após isso, resubmeta as gravações que retornaram `ERRO` para reclassificação.

---

### ⚠️ Regras importantes

1. **Nunca edite o `chroma.sqlite3` diretamente** — use sempre o Python via `chromadb`
2. **O ID é o MD5 do texto** — se dois textos idênticos são adicionados, o segundo sobrescreve o primeiro
3. **O banco NÃO vai para o git** — em nova VM, rode `scripts/migrar_rag_para_chroma.py` para reconstruir
4. **Threshold de 0.85** — abaixo disso é "near-miss" e vai para o LLM. Acima, é "RAG HIT" direto
5. **Após alterações**, reinicie o worker para recarregar o banco: `kubectl rollout restart deployment/classificador-worker -n classificador`

