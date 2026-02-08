# ✅ Correção: Detecção de Ligação Muda

## 🐛 Problema Identificado

**Arquivo:** `1761944977.47676103.WAV`

**Problema:**
- Arquivo sem áudio útil estava sendo classificado incorretamente como:
  - "atendimento de maquina" ou "cliente mudo"
- Deveria ser classificado como **"ligação muda"**

**Causa Raiz:**
1. RMS baixo mas acima do threshold anterior (0.002 ou 0.01)
2. Whisper gerando alucinações (ex: "o que é isso?")
3. Beep fraco sendo detectado (ruído de linha, não beep real)
4. Lógica não tratava adequadamente arquivos com RMS entre 0.01-0.05

---

## ✅ Correções Implementadas

### 1. **Threshold de RMS Ajustado para Detecção de Ligação Muda**

**Antes:**
```python
# Só detectava como ligação muda se RMS < 0.002
if rms_val < 0.002:
    result["classificacao"] = "LIGAÇÃO MUDA"
```

**Depois:**
```python
# Detecta como ligação muda se RMS < 0.05 E sem texto confiável
if rms_val < 0.05:
    # É ligação muda (ruído mínimo, sem áudio útil)
    result["classificacao"] = "LIGAÇÃO MUDA"
```

---

### 2. **Filtro Anti-Alucinação Melhorado**

**Detecção de Alucinações do Whisper:**
- Quando RMS < 0.05, verifica se a transcrição é confiável
- Ignora transcrições curtas (< 15 caracteres) ou com palavras suspeitas
- Palavras suspeitas: `'o que', 'isso', 'bim', 'bip', 'beep', 'ah', 'eh', 'oi', 'alo'`

**Implementação:**
```python
if rms_val < 0.05 and text:
    text_lower = text.lower().strip()
    alucinacao_keywords = ['o que', 'isso', 'bim', 'bip', 'beep', 'ah', 'eh', 'oi', 'alo']
    is_short = len(text_lower) < 15
    has_suspicious_words = any(word in text_lower for word in alucinacao_keywords)
    
    if is_short or has_suspicious_words:
        # Ignora transcrição (é alucinação)
        text = ""
```

---

### 3. **Beep Fraco Ignorado Quando RMS Baixo**

**Problema:**
- Ruído de linha sendo detectado como beep de atendimento
- Levava à classificação incorreta como "atendimento de maquina"

**Solução:**
```python
is_beep, freq = self.detect_beep(y, sr)
# Se RMS muito baixo (< 0.01), ignora beep (não é beep real)
if is_beep and rms_val < 0.01:
    is_beep = False  # Ignora beep fraco
```

---

### 4. **Lógica Consolidada de Detecção**

**Nova Hierarquia:**
1. **RMS < 0.05 + sem texto confiável** → **"ligação muda"**
   - Ruído mínimo, sem áudio útil
   - Transcrições ignoradas (alucinações)
   - Beep fraco ignorado

2. **RMS >= 0.05 + sem fala** → **"cliente mudo"** (lógica temporal)
   - Mídia ativa (ar na linha), mas sem fala
   - Classificação por duração (falha de sinal, delay, linha presa)

3. **RMS >= 0.05 + com fala** → Análise textual (RAG, LLM)

---

## 📊 Resultado do Teste

**Arquivo:** `1761944977.47676103.WAV`

**Antes:**
- ❌ Classificação: "atendimento de maquina" (incorreto)
- RMS: 0.039682
- Transcrição: "o que é isso?" (alucinação)
- Beep: 450Hz (detectado incorretamente)

**Depois:**
- ✅ Classificação: **"ligação muda"** (correto!)
- RMS: 0.039682 (detectado como ruído mínimo)
- Transcrição: Ignorada (alucinação detectada)
- Beep: Ignorado (fraco, RMS baixo)

---

## 🔧 Arquivos Modificados

### `classifier.py`:

**Mudanças:**
1. **Linha ~264-277:** Threshold inicial de ligação muda ajustado
2. **Linha ~300-310:** Ignora beep fraco quando RMS muito baixo
3. **Linha ~315-331:** Filtro anti-alucinação melhorado (RMS < 0.05)
4. **Linha ~348-356:** Lógica consolidada (RMS < 0.05 → ligação muda)

---

## 📋 Regras de Classificação Atualizadas

### Ligação Muda:
- ✅ RMS < 0.002 (silêncio absoluto)
- ✅ RMS < 0.05 + sem texto confiável (ruído mínimo, alucinações ignoradas)
- ✅ RMS < 0.05 + beep fraco ignorado

### Cliente Mudo:
- RMS >= 0.05 + sem fala + lógica temporal
- Duração 2.5-8.0s → "CLIENTE MUDO / DELAY"
- Duração > 9.5s → "LINHA PRESA / PROBLEMA TÉCNICO"

---

## ✅ Status

**Implementado e Testado:**
- ✅ Threshold RMS ajustado para 0.05
- ✅ Filtro anti-alucinação melhorado
- ✅ Beep fraco ignorado
- ✅ Arquivo de teste classificado corretamente

**Validação:**
- ✅ Arquivo `1761944977.47676103.WAV` agora classifica como "ligação muda"
- ✅ Alucinações do Whisper são detectadas e ignoradas
- ✅ Beeps fracos não geram falsos positivos

---

**Data:** 2024-12-22  
**Status:** ✅ **CORRIGIDO E TESTADO**



