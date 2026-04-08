# Nota Técnica: Reforço das Barreiras de Análise Forense (v4.5)

**Versão:** 4.5  
**Data:** 08/04/2026  
**Arquivo afetado:** `src/classifier_llm.py`  
**Motivação:** Caso real em produção onde 3 áudios humanos foram validados, sendo 2 deles máquinas que passaram indevidamente como HUMANO pelo LLM.

---

## 1. Contexto — O Problema

Durante validação manual com 3 casos reais, foram identificados os seguintes falsos positivos (áudios de máquina classificados como HUMANO):

| ID | Transcript | Duração | Score Forense | Resultado (antes) | Resultado (correto) |
|---|---|---|---|---|---|
| `36f746da` | "deixe a sua mente." | 23.7s | +0.10 | IA: HUMANO ❌ | ATENDIMENTO DE MÁQUINA |
| `f2cea8eb` | "se você dissesse o nome e o mulher..." | 2.8s | N/A | IA: HUMANO ❌ | ATENDIMENTO DE MÁQUINA |

**Causa raiz:** O LLM estava sendo usado como árbitro final nos casos incertos, e ele priorizava o **texto da transcrição** sobre os dados físicos (score forense, espectro, número de falantes). A física do áudio existia, mas não era imposta como veto de código.

> "PQ SOMENTE A TRANSCRIÇÃO É VÁLIDO — temos que apresentar tudo que temos."

---

## 2. Mudanças Implementadas

### 2.1 — Frases URA Expandidas (pré-LLM)

**Arquivo:** `classifier_llm.py`, bloco `ura_phrases`

Adicionadas variantes com conjugação "dissesse" que interceptam o áudio **antes de chamar o LLM**:

```python
# Variantes novas adicionadas
"se você dissesse o nome"   # caso real f2cea8eb
"se voce dissesse o nome"
"se você dissesse seu nome"
"você dissesse o nome"
"dissesse o nome e"
"diga o seu nome"
"fale o seu nome"
```

**Efeito:** Caso 3 (`f2cea8eb`) é interceptado deterministicamente, sem consumir API.

---

### 2.2 — Score Forense Universal (áudios curtos < 5s)

**Arquivo:** `classifier_llm.py`, bloco após verificação espectral curta

Antes, `forensic_score` só era calculado para áudios ≥ 5s (com diarização). Áudios curtos chegavam ao LLM sem score, que então decidia **só pelo texto**.

```python
# NOVO: Para áudios < 5s, calcula score parcial (só espectral + beep + keywords)
if duration < 5.0 and self.forensic_enabled and "forensic_score" not in result:
    score_parcial, details_parcial = compute_forensic_score(
        overlap_ratio=0.0, turns=0, spectral=spectral_curto,
        num_speakers=0, transcricao=transcricao.lower(),
        is_likely_human_dialogue=False, has_early_beep=has_early_beep
    )
    result["forensic_score"] = score_parcial
    result["forensic_details"] = "; ".join(details_parcial) + " [PARCIAL: sem diarização]"
```

**Efeito:** O LLM sempre recebe um `forensic_score` real, mesmo para áudios de 2–4 segundos.

---

### 2.3 — Armazenamento dos Valores Espectrais Brutos

**Arquivo:** `classifier_llm.py`, após cálculo do score forense (bloco >= 5s)

Os valores espectrais brutos (`centroid_std`, `rolloff_mean`, `flatness_mean`) agora são salvos em `result["spectral_raw"]` para que o veto pós-LLM possa consultá-los diretamente:

```python
if spectral:
    result["spectral_raw"] = spectral
    print(f"🔬 Espectral Bruto: centroid_std={...} | rolloff={...}Hz | flatness={...}")
```

**Motivação:** O score agrega tudo em um número. Os valores brutos permitem verificar se a física confirma síntese **independentemente do score agregado**, tornando o veto auditável.

---

### 2.4 — Veredicto Forense com Grau de Confiança

**Arquivo:** `classifier_llm.py`, bloco de construção do `forensic_context` enviado ao LLM

Antes, o veredicto era binário (`"ROBÔ"` ou `"HUMANO/INCERTO"`). Agora é gradual:

| Score | Veredicto enviado ao LLM |
|---|---|
| ≤ -0.15 | `"HUMANO (score negativo — reduz suspeita de máquina)"` |
| -0.15 a 0.05 | `"INCERTO — zona neutra, texto não é suficiente para decidir"` |
| 0.05 a 0.30 | `"SUSPEITA DE MÁQUINA (score positivo fraco — texto genérico deve ser interpretado como URA)"` |
| > 0.30 | `"MÁQUINA (score alto — evidência física forte de síntese)"` |

**Efeito:** Para o caso `36f746da` (score 0.10), o LLM passa a receber `"SUSPEITA DE MÁQUINA"` em vez de apenas `"ROBÔ"` sem contexto de intensidade.

---

### 2.5 — Prompt do LLM Reestruturado com Hierarquia de Prioridade

**Arquivo:** `classifier_llm.py`, método `analyze_with_llm()`

O bloco de instruções foi reescrito em **3 prioridades explícitas** e os metadados forenses recebem destaque visual:

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
METADADOS FORENSES — PRIORIDADE MÁXIMA (leia antes da transcrição)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[PRIORIDADE 1 — FÍSICA DO ÁUDIO]
  Score > 0.05 + texto genérico = ATENDIMENTO_MAQUINA

[PRIORIDADE 2 — DURAÇÃO]
  Áudio < 5s com fala: suspeita máxima de TTS/URA

[PRIORIDADE 3 — TEXTO (menor peso)]
  Texto sozinho NÃO é suficiente para classificar como HUMANO se score >= 0.05
```

---

### 2.6 — Novo Veto Pós-LLM: Veto Combinado com Confirmação Física (PRINCIPAL)

**Arquivo:** `classifier_llm.py`, bloco pós-parse do JSON do LLM

Esta é a mudança mais crítica. Antes, apenas dois vetos existiam:
- Score ≥ 0.35 → VETO FORENSE FORTE
- spectral_machine_prob ≥ 0.30 → VETO ESPECTRAL

Adicionado **terceiro gatilho** que cobre a zona cinza (score 0.05–0.35):

```python
elif f_score >= 0.05 and num_sp <= 1 and not has_strong_human_kw:
    raw = result.get("spectral_raw", {})
    centroid_std  = raw.get("centroid_std", 9999)
    rolloff_mean  = raw.get("rolloff_mean", 9999)
    flatness_mean = raw.get("flatness_mean", 0.0)

    # Confirmação pela física do áudio (pelo menos 1 indicador):
    spectral_confirms_synth = (
        centroid_std < 700      # variância tonal baixa = voz robótica
        or rolloff_mean < 2200  # corte de frequência = codec URA
        or flatness_mean > 0.25 # espectro plano = TTS
    )

    if spectral_confirms_synth:
        → VETO FÍSICO (confirmado pela física)
    else:
        → VETO COMBINADO (comportamental, espectro inconclusivo)
```

**Lógica do veto combinado:**
> URA/TTS fala de **1 lado** (monólogo). Score positivo fraco + 1 falante + sem keywords inequívocas de humano real = assinatura de URA, **independente da duração do áudio**.

**Keywords que protegem o humano real e evitam falso veto:**
```
"alô", "oi", "quem fala", "senhor", "senhora", "cpf",
"boleto", "quitar", "veículo", "vou pagar", "já paguei",
"tudo bem", "tá bom", "pode falar", etc.
```

---

## 3. Diagrama: Fluxo de Barreiras Atualizado

```
Áudio recebido
    │
    ├─ BARREIRA 1: Beep físico pré-atendimento (detect_early_beep)
    │   → Score +1.0 → MÁQUINA (bypass tudo)
    │
    ├─ BARREIRA 2: Frases URA determinísticas (ura_phrases)
    │   → "se você dissesse o nome", "diga o seu nome", etc.
    │   → MÁQUINA (sem LLM)
    │
    ├─ BARREIRA 3: Score forense universal (compute_forensic_score)
    │   → Roda para TODOS os áudios (incluindo < 5s, NOVO)
    │   → Score ≥ 0.4 → MÁQUINA (bypass LLM)
    │   → Score ≤ -0.15 → força LLM com evidência humana
    │
    ├─ LLM (groq/gemini) com dossiê forense completo
    │   → Recebe: score + veredicto gradual + espectral + duração
    │   → Hierarquia explícita: física > duração > texto (NOVO)
    │
    └─ BARREIRA 4 pós-LLM (NOVA — veto de código, LLM não pode contornar)
        ├─ Score ≥ 0.35 → VETO FORENSE FORTE
        ├─ spectral_prob ≥ 0.30 → VETO ESPECTRAL
        └─ score 0.05–0.35 + monólogo + sem kw humana → VETO COMBINADO/FÍSICO
```

---

## 4. Casos de Teste

Script de validação: `tests/test_veto_pos_llm.py`

```bash
# Teste rápido (sem GPU/API) — simula lógica de veto com dados dos casos reais
python3 tests/test_veto_pos_llm.py

# Teste com pipeline real (requer API key + Whisper)
RUN_FULL_PIPELINE=1 python3 tests/test_veto_pos_llm.py
```

**Resultado esperado:**
```
✅ CASO 1 — alô? (HUMANO REAL)            → HUMANO
✅ CASO 2 — deixe a sua mente (MÁQUINA)   → ATENDIMENTO DE MÁQUINA  
✅ CASO 3 — se você dissesse o nome       → ATENDIMENTO DE MÁQUINA
3/3 aprovados
```

---

## 5. Scores de Referência Atualizados

| Score | Interpretação | Ação |
|---|---|---|
| ≤ -0.15 | HUMANO (física indica voz orgânica) | Força LLM com evidência humana |
| -0.15 a +0.05 | INCERTO | LLM decide com todos os dados |
| +0.05 a +0.35 | SUSPEITA DE MÁQUINA | LLM + Veto Combinado pós-LLM |
| > +0.35 | MÁQUINA (física confirma síntese) | Bypass LLM → ATENDIMENTO DE MÁQUINA |

> **Anterior:** A zona de veto de máquina começava em +0.40. Agora o sistema age desde +0.05 quando combinado com sinais comportamentais e espectrais.
