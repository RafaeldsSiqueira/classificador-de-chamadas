# TECHNICAL_NOTE_DIARIZATION_FIX.md

> **Tipo:** Nota Técnica de Auditoria  
> **Componente:** `src/diarization.py` + `requirements.txt`  
> **Status:** ✅ Resolvido via pinning de versão

---

## 1. Contexto: O Papel da Diarização na Arquitetura

A biblioteca `pyannote.audio` opera **antes** do LLM (Gemini/Groq) e é responsável por gerar os metadados temporais do áudio. Ela produz três métricas críticas para a tomada de decisão do classificador:

| Métrica | Descrição | Impacto na Classificação |
|---|---|---|
| `num_speakers` | Número de locutores detectados | Distingue monólogo (URA/caixa postal) de diálogo (humano) |
| `overlap_ratio` | Proporção de vozes sobrepostas | Principal indicador de interação humana vs. robô |
| `turns` | Número de trocas de turno | Mede a alternância e cadência da conversa |

> **Atenção:** Sem a diarização fornecendo a flag `is_likely_human_dialogue`, o LLM do RAG opera "cego" temporalmente — baseado apenas na transcrição de texto do Whisper — comprometendo severamente a precisão na detecção de URAs vs. Humanos.

---

## 2. O Incidente: `AudioDecoder is not defined`

### Causa Raiz

O modelo `pyannote/speaker-diarization-community-1` foi validado no ambiente `pyannote.audio==3.3.x`. Na versão `4.0.x`, o Pyannote migrou sua arquitetura interna para exigir a biblioteca `torchcodec` (novo decodificador nativo C++, exposto como a classe `AudioDecoder`).

Ao usar a imagem Docker `python:3.10-slim` (Debian leve), a instalação de `pyannote.audio==4.0.4` + `torchcodec` falha silenciosamente na compilação das extensões C++ que dependem de bibliotecas `.so` do FFmpeg do sistema. O resultado é um `ImportError` engolido pela biblioteca, que culmina no crash em runtime:

```
NameError: name 'AudioDecoder' is not defined
```

### Consequência Operacional

Quando a rotina travava ao processar áudios longos (>10s), o handler de erros retornava todas as métricas de diarização como zero (`num_speakers=0`, `overlap_ratio=0.0`, etc.), enviando o pipeline desfalcado para a classificação do RAG e degradando silenciosamente a qualidade das predições.

### Por que o Patch 3 não resolveu definitivamente

O `PATCH 3` no código original tentava injetar um `DummyAudioDecoder` ou importar `AudioReader` como substituto. Isso evitava o crash na importação mas não resolvia o decodificador subjacente — o pipeline ainda falhava ao tentar processar o áudio de fato.

---

## 3. Resolução: Pinning de Versão para o Ambiente Validado

A solução adotada foi o **rebaixamento (downgrade) e fixação de versão** no `requirements.txt`:

```diff
- pyannote.audio==4.0.4
- torchcodec==0.10.0
+ pyannote.audio==3.3.1
# torchcodec removido — não é exigido pelo pyannote 3.x
```

O `pyannote.audio==3.3.1` usa `soundfile` e `torchaudio` convencional para I/O de áudio, ignorando completamente a exigência do `torchcodec`/`AudioDecoder`.

### Ajuste opcional de torch/torchaudio (máxima compatibilidade)

Para garantir a combinação mais estável com `pyannote.audio==3.3.1`:

```
torch==2.1.2
torchaudio==2.1.2
```

---

## 4. Mudanças no `diarization.py`

| Patch | Antes | Depois | Justificativa |
|---|---|---|---|
| **Patch 1** (`list_audio_backends`) | Mantido | ✅ Mantido | Ainda necessário com `torchaudio>=2.x`, independente do pyannote |
| **Patch 2** (safe globals PyTorch 2.6+) | Mantido | ✅ Mantido | Necessário sempre que `torch>=2.6`, independente do pyannote |
| **Patch 3** (`AudioDecoder`) | Presente | ❌ Removido | Exclusivo do pyannote `>=4.0`. Com `3.3.1`, é letra morta e gerava ruído |

Adicionalmente, o argumento `token=` do `Pipeline.from_pretrained` foi normalizado para `use_auth_token=` (nomenclatura correta da API do pyannote 3.x).

---

## 5. Plano de Verificação

```bash
# 1. Validar dependências instaladas
pip show pyannote.audio torch torchaudio | grep -E "^(Name|Version)"

# 2. Smoke test do motor básico de VAD/diarização
python -m pytest tests/test_vad_dependency.py -v

# 3. Teste de integração com arquivo real (se disponível)
python src/diarization.py path/to/sample_audio.wav
```

---

## 6. Referências

- [pyannote.audio releases](https://github.com/pyannote/pyannote-audio/releases)
- [torchcodec — PyTorch Blog](https://pytorch.org/blog/introducing-torchcodec/)
- [Issue raiz: `AudioDecoder` não definido em ambientes Debian slim](https://github.com/pyannote/pyannote-audio/issues)
