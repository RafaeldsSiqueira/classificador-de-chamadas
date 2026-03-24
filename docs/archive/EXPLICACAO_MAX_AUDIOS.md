# 📚 Explicação: O que significa "3 áudios por padrão"

## 🗂️ Estrutura dos Padrões

Cada padrão tem uma **pasta própria** com **múltiplos áudios**:

```
Audio de atendimento de padrão conhecido/
├── padrao114/          → 12 áudios .WAV
├── padrao129/          → 10 áudios .WAV  
├── padrao58/           → 43 áudios .WAV (o maior!)
├── padrao202/          → 12 áudios .WAV
└── ...
```

## 📊 Quantidade de Áudios por Padrão

| Padrão | Quantidade de Áudios |
|--------|---------------------|
| padrao58 | **43 áudios** |
| padrao19 | **18 áudios** |
| padrao880 | **14 áudios** |
| padrao5 | **14 áudios** |
| padrao500 | **14 áudios** |
| padrao129 | **10 áudios** |
| ... | ... |

**Total:** 308 áudios em 23 padrões diferentes

---

## 🎯 O que significa `--max-audios 3`?

**Significa:** Transcrever no máximo **3 áudios de cada padrão**.

### Exemplo Prático:

**padrao114** tem **12 áudios**:
- Com `--max-audios 3`: Transcreve apenas **3 dos 12** áudios
- Com `--max-audios 5`: Transcreve apenas **5 dos 12** áudios
- Com `--max-audios 12`: Transcreve **todos os 12** áudios

**padrao58** tem **43 áudios**:
- Com `--max-audios 3`: Transcreve apenas **3 dos 43** áudios
- Com `--max-audios 10`: Transcreve apenas **10 dos 43** áudios
- Com `--max-audios 1000`: Transcreve **todos os 43** áudios (já que 43 < 1000)

---

## 🤔 Por que limitar?

### Motivos para usar `--max-audios 3-5`:

1. **Tempo de processamento:**
   - Transcrever 1 áudio leva ~2-5 segundos
   - 308 áudios × 3s = **~15 minutos só de transcrição**
   - Gerar embeddings: ~0.5s cada = **~2-3 minutos extras**
   - **Total: ~20 minutos** para todos

2. **Diminuição de retorno:**
   - Os primeiros 3-5 áudios já capturam as principais variações
   - Áudios adicionais geralmente são muito similares
   - Mais áudios = pouco ganho adicional

3. **Custo de API:**
   - Cada embedding custa tokens da API
   - 308 embeddings vs 115 embeddings = quase 3x o custo

### Mas você PODE processar todos:

Se quiser máxima cobertura:
```bash
# Processa TODOS os 308 áudios
python rag_builder_from_audios.py --max-audios 1000
```

---

## 📈 Comparação

### Com `--max-audios 3`:
- **23 padrões × 3 áudios = ~69 exemplos** no RAG
- Tempo: ~10-15 minutos
- Cobertura: Boa (variações principais)

### Com `--max-audios 5`:
- **23 padrões × 5 áudios = ~115 exemplos** no RAG
- Tempo: ~20-25 minutos
- Cobertura: Muito boa (mais variações)

### Com `--max-audios 1000` (todos):
- **Todos os 308 áudios** processados
- Tempo: ~1-2 horas
- Cobertura: Máxima (todas variações possíveis)

---

## 💡 Recomendação

**Para começar:** `--max-audios 5`
- ✅ Boa cobertura
- ✅ Tempo razoável (~20 min)
- ✅ Custo controlado

**Se quiser mais:** `--max-audios 10`
- Melhor para produção
- Mais variações capturadas

**Máximo:** `--max-audios 1000`
- Apenas se precisar de cobertura máxima
- Demora mais mas processa tudo

---

## 🎯 Resumo

**"3 áudios por padrão"** = De cada pasta (padrao114, padrao129, etc), transcreve apenas 3 áudios, mesmo que a pasta tenha mais.

É uma **limitação para não demorar muito**, mas você pode aumentar ou processar todos se quiser!



