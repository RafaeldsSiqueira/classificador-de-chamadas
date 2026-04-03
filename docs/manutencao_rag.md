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
- **Modelo de embedding:** `all-MiniLM-L6-v2` (384 dimensões)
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

### ⚠️ Regras importantes

1. **Nunca edite o `chroma.sqlite3` diretamente** — use sempre o Python via `chromadb`
2. **O ID é o MD5 do texto** — se dois textos idênticos são adicionados, o segundo sobrescreve o primeiro
3. **O banco NÃO vai para o git** — em nova VM, rode `scripts/migrar_rag_para_chroma.py` para reconstruir
4. **Threshold de 0.85** — abaixo disso é "near-miss" e vai para o LLM. Acima, é "RAG HIT" direto
5. **Após alterações**, reinicie o worker para recarregar o banco: `kubectl rollout restart deployment/classificador-worker -n classificador`

