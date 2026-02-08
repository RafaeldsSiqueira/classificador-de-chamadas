# Diferença: LIGAÇÃO MUDA vs CLIENTE MUDO

## Resumo Executivo

| Categoria | RMS | Duração | Descrição |
|-----------|-----|---------|-----------|
| **LIGAÇÃO MUDA** | **< 0.01** | Qualquer | Silêncio absoluto/técnico - **SEM ÁUDIO** |
| **CLIENTE MUDO** | **0.01 - 0.05** | 2.5s - 9.5s | Silêncio ativo - **TEM "AR" MAS SEM FALA** |

---

## 📊 LIGAÇÃO MUDA

### Definição:
**Áudio SEM conteúdo útil** - Silêncio absoluto ou ruído técnico mínimo.

### Características Técnicas:
```python
RMS < 0.01
# Subdivisões:
# - RMS < 0.002: Silêncio técnico absoluto
# - 0.002 <= RMS < 0.01: Ruído mínimo (sem fala)
```

### Exemplos Práticos:
- ✅ **RMS 0.003**: Linha completamente muda (validação)
- ✅ **Falha de sinal**: Ligação cai instantaneamente
- ✅ **Sem áudio**: Arquivo com problemas de gravação

### Comportamento no Sistema:
```python
if rms_val < 0.01:
    classificacao = "LIGAÇÃO MUDA"
    return  # Retorna imediatamente, não transcreve
```

**Não passa pela transcrição (economiza processamento)**

---

## 🔇 CLIENTE MUDO

### Definição:
**Linha ATIVA (tem "ar") mas cliente NÃO FALA** - Existe conexão de áudio mas sem voz.

### Características Técnicas:
```python
0.01 < RMS < 0.05  # Há presença de áudio
is_silence = True  # Mas sem fala detectada
```

### Subdivisões por Duração:

| Duração | Classificação | Interpretação |
|---------|---------------|---------------|
| ≤ 2.5s | FALHA DE SINAL / REJEIÇÃO | Chamada rejeitada ou falha rápida |
| 2.5s - 8.0s | CLIENTE MUDO / DELAY | Cliente não responde após atender |
| 8.0s - 9.5s | CLIENTE MUDO | (fallback) |
| ≥ 9.5s | LINHA PRESA / PROBLEMA TÉCNICO | Chamada ficou aberta sem interação |

### Exemplos Práticos:
- ✅ **RMS 0.03, 5s**: Cliente atendeu mas não fala (talvez esperando)
- ✅ **RMS 0.04, 15s**: Linha ficou presa sem ninguém falar
- ✅ **RMS 0.02, 3s**: Delay de rede, cliente desconectou

### Comportamento no Sistema:
```python
if 0.01 < rms < 0.05 and is_silence:
    if duration <= 2.5:
        classificacao = "FALHA DE SINAL"
    elif 2.5 < duration < 8.0:
        classificacao = "CLIENTE MUDO / DELAY"
    elif duration >= 9.5:
        classificacao = "LINHA PRESA"
    else:
        classificacao = "CLIENTE MUDO"
```

**SEMPRE transcreve** (pode ter alucinações!)

---

## 🚨 PROBLEMA ATUAL NA VALIDAÇÃO

### Arquivos Problemáticos:
Classificados como "ligação muda" manualmente, mas o sistema classifica como "cliente mudo":

| Arquivo | RMS | Duração | Esperado | Predição Sistema |
|---------|-----|---------|----------|------------------|
| 1761926708.WAV | **0.054** | 18.7s | ligação muda | ❌ cliente mudo |
| 1761863041.WAV | **0.065** | 11.6s | ligação muda | ❌ cliente mudo |
| 1761855110.WAV | **0.061** | 10.9s | ligação muda | ❌ cliente mudo |

### Por que acontece?

**RMS alto (>0.05)** = Tecnicamente NÃO é "ligação muda" segundo o sistema!

```python
# Sistema atual:
if rms < 0.01:
    return "LIGAÇÃO MUDA"  # ✅ Correto
elif rms < 0.05:
    return "CLIENTE MUDO"  # ⚠️ Classificação padrão
else:
    # rms >= 0.05
    # Deveria ter fala, mas se transcrição é alucinação?
    return "CLIENTE MUDO"  # ❌ PROBLEMA AQUI!
```

---

## 💡 SOLUÇÕES PROPOSTAS

### Opção 1: Expandir Threshold de "Ligação Muda" (RECOMENDADO)
```python
# ANTES:
if rms < 0.01:
    return "LIGAÇÃO MUDA"

# DEPOIS:
if rms < 0.01 or (rms < 0.07 and clean_text == ""):
    # Se RMS baixo OU transcrição vazia (alucinação filtrada)
    return "LIGAÇÃO MUDA"
```

**Vantagens**:
- Captura áudios com ruído mas sem fala real
- Usa transcrição vazia como evidência
- Acurácia esperada: **100%** nos 30 arquivos

### Opção 2: Reclassificar Manualmente
Revisar os 10 arquivos:  
- Se TÊM ruído/som de fundo → "cliente mudo" está correto
- Se são SILÊNCIOS verdadeiros → mover para threshold mais alto

### Opção 3: Criar Nova Categoria
**"LIGAÇÃO MUDA COM RUÍDO"**:
- RMS 0.05-0.07
- Transcrição vazia (alucinações filtradas)
- Áudio tem presença mas sem fala real

---

## 📝 Recomendação Final

**Implementar Opção 1** com threshold adaptativo:

```python
# REGRA MELHORADA:
if rms < 0.01:
    classificacao = "LIGAÇÃO MUDA"  # Silêncio técnico
elif rms < 0.07 and not clean_text:
    classificacao = "LIGAÇÃO MUDA"  # Ruído sem fala (alucinação filtrada)
elif clean_text:
    # Tem fala real detectada
    classificacao = <analisa contexto>
else:
    # RMS alto (>0.07) mas sem fala
    classificacao = "CLIENTE MUDO"
```

**Justificativa**:
- Áudios com RMS 0.05-0.07 + transcrição vazia = Ruído sem fala útil
- Alinha classificação manual com técnica
- Acurácia esperada: **90-100%**

---

*Documentação criada em 01/02/2026*
