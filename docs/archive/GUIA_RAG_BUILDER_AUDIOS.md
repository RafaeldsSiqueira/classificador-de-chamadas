# 📚 Guia: Alimentar RAG com Áudios da Pasta de Padrões

## 🎯 Objetivo

Usar os **308 áudios** da pasta `Audio de atendimento de padrão conhecido` para enriquecer o banco vetorial do RAG com múltiplas variações de cada padrão.

## 📊 Situação Atual

- ✅ **23 padrões** no CSV de resumo (1 texto por padrão)
- ✅ **308 áudios** nas subpastas (múltiplos exemplos por padrão)
- ✅ **RAG atual:** 23 exemplos (apenas do CSV)

## 🔧 Como Funciona

O script `rag_builder_from_audios.py`:

1. **Carrega padrões existentes** do CSV de resumo
2. **Percorre as subpastas** (padrao114, padrao129, etc)
3. **Transcreve os áudios** usando Whisper
4. **Gera embeddings** para cada transcrição
5. **Adiciona ao banco vetorial** (vector_store.json)

## 🚀 Como Usar

### Uso Básico (Recomendado):
```bash
# Transcreve até 5 áudios por padrão (padrão)
python rag_builder_from_audios.py
```

### Personalizado:
```bash
# Transcreve até 10 áudios por padrão
python rag_builder_from_audios.py --max-audios 10

# Não carrega padrões do CSV (começa do zero)
python rag_builder_from_audios.py --skip-csv

# Pasta customizada
python rag_builder_from_audios.py --base-dir "outra/pasta"
```

## 📈 Impacto Esperado

### Antes:
- 23 exemplos no RAG (1 por padrão)
- Taxa de match: ~6-7%

### Depois (com 5 áudios/padrão):
- **~115 exemplos** no RAG (5 por padrão)
- **Variações** de cada padrão
- Taxa de match estimada: **20-30%**

### Máximo Teórico (todos os 308 áudios):
- **308 exemplos** no RAG
- Taxa de match estimada: **40-50%**

## ⚙️ Parâmetros

| Parâmetro | Padrão | Descrição |
|-----------|--------|-----------|
| `--max-audios` | 5 | Máximo de áudios por padrão para transcrever |
| `--base-dir` | `Audio de atendimento de padrão conhecido` | Pasta base com padrões |
| `--skip-csv` | False | Não carregar padrões do CSV |

## 🔄 Processo

1. **Carrega CSV** → Adiciona 23 padrões existentes
2. **Percorre pastas** → Encontra áudios
3. **Transcreve** → Gera texto de cada áudio
4. **Filtra** → Remove duplicatas e textos muito curtos
5. **Gera embeddings** → Usa API Gemini para cada texto
6. **Salva** → Atualiza vector_store.json

## 💾 Backup Automático

O script **sempre faz backup** antes de sobrescrever:
- `vector_store.json.backup` - Backup do arquivo anterior

## ⏱️ Tempo Estimado

Com 5 áudios por padrão (23 padrões = ~115 áudios):
- **Transcrição:** ~5-10 minutos (Whisper local)
- **Embeddings:** ~10-15 minutos (API Gemini, com rate limiting)
- **Total:** ~15-25 minutos

## ✅ Validação

Após executar, teste com:
```bash
python test_rag_reconstruido.py
```

Isso mostrará:
- Quantos padrões foram encontrados
- Taxa de uso do RAG
- Se está funcionando corretamente

---

**Recomendação:** Comece com `--max-audios 5` para testar, depois aumente gradualmente.



