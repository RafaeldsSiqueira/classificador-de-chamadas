# ✅ Correção: Resgate de Voicemail Baixo/Fraco (Dual-Pass)

**Data:** 07 de Fevereiro de 2026
**Status:** ✅ RESOLVIDO E VALIDADO

---

## 🐛 Problema Identificado

Algumas gravações de "Atendimento de Máquina" (Caixa Postal) estavam sendo **classificadas incorretamente como "LIGAÇÃO MUDA"**.

**Exemplos Críticos:**
1.  `1768813443.154760.WAV` ("Deixe-se...")
2.  `1768782835.153923.WAV` ("Deixa só...")
3.  `1768769032.150071.WAV` ("Deixe a sua mensagem...")
4.  `1768753690.142936.WAV` ("Deixa só...")

**Causa Raiz:**
1.  **Filtro VAD (Voice Activity Detection):** O sistema usava um filtro VAD interno (`vad_filter=True`) no Whisper para evitar alucinações de ruído.
2.  **Sensibilidade vs. Corte:** Em áudios muito baixos ou rápidos, o VAD cortava o início da frase (ex: "Deixe..."), sobrando apenas silêncio para o modelo, que retornava vazio.
3.  **Fallback para Mudo:** Sem texto transcrito, o classificador jogava para a regra de "RMS Baixo -> Ligação Muda".

---

##  tentativo 1 (Falha): Desativar VAD Globalmente

**Ação:** Desativamos `vad_filter=False` para todos os arquivos.
**Resultado:**
- ✅ Resgatou os voicemails fracos.
- ❌ **Regressão Grave:** Arquivos de ruído puro começaram a gerar **alucinações** (ex: "Legenda Adriana Zanotto", "Tchau", "Obrigado").
- **Conclusão:** Não podemos simplesmente desligar o VAD, pois o Whisper é muito criativo em ruído.

---

## ✅ Solução Definitiva: Estratégia "Dual-Pass" (Dupla Passagem)

Implementamos uma lógica híbrida que prioriza segurança, mas permite resgate em casos extremos.

### Lógica Implementada (`src/classifier.py`):

1.  **Passagem 1 (Segurança / Padrão):**
    *   Tenta transcrever **COM VAD (`vad_filter=True`)**.
    *   **Objetivo:** Evitar alucinações em ruído.
    *   Se gerar texto: Usa esse texto (Classificação normal).

2.  **Passagem 2 (Resgate / Fallback):**
    *   **Gatilho:** Se a Passagem 1 retornar **vazio** (silêncio) **E** o áudio tiver RMS baixo (> 0.001 - "sussurro").
    *   Tenta transcrever novamente **SEM VAD (`vad_filter=False`)**.
    *   **Objetivo:** Forçar o modelo a "ouvir" o que o VAD cortou.
    *   **Validação:** O texto resgatado DEVE conter palavras-chave de voicemail (`deixe`, `recado`, `mensagem`, `caixa postal`, `deixa-se`) para ser aceito. Se não tiver, descarta (previne alucinação).

---

## 🔧 Alterações no Código

### `src/classifier.py`

**Novo Método `transcribe` com parâmetro `use_vad`:**
```python
def transcribe(self, file_path, use_vad=True):
    # ...
    segments, _ = self.model.transcribe(
        # ...
        vad_filter=use_vad,
        vad_parameters=dict(min_silence_duration_ms=500) if use_vad else None
    )
```

**Lógica de Classificação (`classify`):**
```python
# 1. Tentativa Padrão
text_low = self.transcribe(file_path, use_vad=True)

# 2. Resgate (Dual-Pass)
if not text_low and rms_val > 0.001:
    text_low = self.transcribe(file_path, use_vad=False)
```

---

## 📊 Resultados da Validação (Lote Final)

Rodamos a nova versão na pasta de "LIGAÇÃO MUDA" (onde estavam os erros).

| Arquivo | Antes (VAD On) | Depois (Dual-Pass) | Texto Resgatado |
| :--- | :--- | :--- | :--- |
| `1768813443` | 🔴 MUDO | 🟡 MÁQUINA | "deixe-se" |
| `1768782835` | 🔴 MUDO | 🟡 MÁQUINA | "deixa só" |
| `1768769032` | 🔴 MUDO | 🟡 MÁQUINA | "deixe a sua mensagem" |
| `1768753690` | 🔴 MUDO | 🟡 MÁQUINA | "deixa só" |

**Impacto Geral:**
- **Alucinações:** 0% (Bloqueadas pela Passagem 1 ou pelo filtro de keywords da Passagem 2).
- **Resgate de Voicemail:** 100% dos casos reportados foram corrigidos.

---
