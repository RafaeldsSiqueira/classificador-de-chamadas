# 📚 API Reference - Classificador de Chamadas v3.3

Documentação técnica completa dos serviços e classes do sistema de classificação de chamadas.

---

## 📋 Índice

1. [CallClassifier](#callclassifier) - Classificador base sem LLM
2. [SmartCallClassifier](#smartcallclassifier) - Classificador com LLM (Gemini/Groq)
3. [RagSearchEngine](#ragsearchengine) - Sistema de busca semântica
4. [Utilitários](#utilitários)

---

## CallClassifier

**Arquivo:** `src/classifier.py`  
**Descrição:** Classificador base que usa processamento de sinal (DSP), transcrição (Whisper) e busca semântica (RAG) **sem LLM**.

### Construtor

```python
CallClassifier(model_size="large-v3-turbo", device="cpu", compute_type="int8")
```

**Parâmetros:**
- `model_size` (str): Modelo Whisper a usar
  - `"large-v3-turbo"` (padrão): 3x mais rápido, qualidade excelente ✅
  - `"medium"`: Balanceado
  - `"small"`: Rápido mas impreciso (não recomendado)
- `device` (str): `"cpu"` ou `"cuda"`
- `compute_type` (str): `"int8"`, `"int16"`, `"float16"`, `"float32"`

**Exemplo:**
```python
classifier = CallClassifier(model_size="large-v3-turbo")
```

---

### Métodos Principais

#### `classify(file_path)`

Classifica um arquivo de áudio completo usando o pipeline híbrido.

**Parâmetros:**
- `file_path` (str): Caminho absoluto do arquivo WAV/MP3

**Retorna:** `dict` com estrutura:
```python
{
    "arquivo": "exemplo.wav",
    "classificacao": "ATENDIMENTO DE MÁQUINA",
    "detalhes": "RAG SEMANTIC MATCH (score: 0.87)",
    "transcricao": "Deixe seu recado após o sinal",
    "duracao": 5.3,
    "rms": 0.045,
    "caminho_completo": "/path/to/exemplo.wav",
    
    # Metadados (opcionais)
    "metodo": "rag",  # "rag", "keyword", "llm", "signal"
    "origem_conhecida": True,
    "candidato_rag": False,
    "padrao_rag": "voicemail_operadora_vivo"
}
```

**Pipeline de Classificação:**
1. **Detecção de Silêncio** (RMS < 0.01) → `LIGAÇÃO MUDA`
2. **Detecção de Beep** (FFT) → `ATENDIMENTO DE MÁQUINA`
3. **Busca RAG** (threshold 0.62) → Classificação específica
4. **RAG Near-Miss** (0.45-0.62) → Marca para LLM (se usando `SmartCallClassifier`)
5. **Keyword Matching** → Padrões conhecidos
6. **Diarização** → Humano vs Máquina (por contagem de falantes)

**Exemplo:**
```python
result = classifier.classify("amostras/chamada_001.wav")
print(f"Classificação: {result['classificacao']}")
print(f"Transcrição: {result['transcricao']}")
```

---

#### `transcribe(file_path, use_vad=True)`

Transcreve áudio para texto usando Whisper.

**Parâmetros:**
- `file_path` (str): Caminho do áudio
- `use_vad` (bool): Se `True`, usa Voice Activity Detection (padrão)

**Retorna:** `str` - Texto transcrito

**Comportamento Especial (v3.2 - Dual-Pass):**
- Se volume RMS < 0.02 (voicemail fraco), faz **segunda tentativa com VAD desligado**
- Valida resultado com keywords de voicemail
- Previne alucinações usando lista de exclusão

**Exemplo:**
```python
texto = classifier.transcribe("audio.wav", use_vad=True)
```

---

#### `normalize_result(result)`

Mapeia categorias técnicas detalhadas para as **5 categorias canônicas** do sistema legado.

**Categorias Canônicas:**
1. `ligação muda`
2. `cliente mudo`
3. `atendimento de maquina`
4. `anúncio_da_operadora`
5. `atendimento de padrão conhecido`

**IMPORTANTE:** Preserva metadados RAG (`metodo`, `origem_conhecida`, `candidato_rag`, `padrao_rag`).

**Exemplo:**
```python
result = classifier.classify("audio.wav")
normalized = classifier.normalize_result(result)
print(normalized["classificacao"])  # Uma das 5 categorias canônicas
```

---

#### `process_batch(input_path, output_csv="relatorios/relatorio_chamadas.csv", organize=False)`

Processa uma pasta inteira de áudios e gera relatório CSV.

**Parâmetros:**
- `input_path` (str): Pasta com áudios (processa recursivamente)
- `output_csv` (str): Caminho do CSV de saída
- `organize` (bool): Se `True`, move arquivos para pastas por classificação

**Exemplo:**
```python
classifier.process_batch(
    input_path="amostras/",
    output_csv="relatorios/meu_relatorio.csv",
    organize=True
)
```

---

### Métodos Auxiliares

#### `detect_silence(y, threshold=0.005)`
Detecta silêncio por RMS.

#### `detect_beep(y, sr)`
Detecta tons usando FFT.

#### `load_audio(file_path)`
Carrega áudio (tenta `ffmpeg` primeiro, depois `librosa`).

#### `is_hallucination(text)`
Verifica se texto é alucinação conhecida do Whisper.

#### `normalize_text_for_rag(text)`
Normaliza texto antes de busca RAG (corrige erros de transcrição).

#### `extract_classification_from_rag_match(rag_match, transcription="")`
Extrai classificação específica de um match RAG.

---

## SmartCallClassifier

**Arquivo:** `src/classifier_llm.py`  
**Descrição:** Extensão de `CallClassifier` com análise via **LLM** (Google Gemini ou Groq fallback).

### Construtor

```python
SmartCallClassifier(api_key=None, model_size="large-v3-turbo", device="cpu", compute_type="int8")
```

**Parâmetros:**
- `api_key` (str, opcional): Chave Gemini. Se `None`, lê de `GEMINI_API_KEY` no `.env`
- Demais parâmetros: Idênticos a `CallClassifier`

**Exemplo:**
```python
# Lê API key do .env
classifier = SmartCallClassifier()

# Ou passa explicitamente
classifier = SmartCallClassifier(api_key="AIza...")
```

---

### Métodos Principais

#### `classify(file_path)`

Sobrescreve o método base. **Pipeline híbrido: Regras → RAG → LLM**.

**Lógica de Skip de LLM:**
Não usa LLM (economia) se:
- Classificado por RAG direto (score ≥ 0.62)
- Classificado por keyword match
- RMS < 0.01 (silêncio absoluto)

**FORÇA uso de LLM se:**
- RAG Near-Miss (score 0.45-0.62) detectado
- Classificação base é `FALA DETECTADA (REVISAR)`

**Retorna:** `dict` (mesma estrutura de `CallClassifier.classify`)

**Exemplo:**
```python
result = classifier.classify("chamada.wav")
if "IA:" in result["detalhes"]:
    print("Classificação via LLM")
```

---

#### `analyze_with_llm(text, duration=0.0, rms=0.0, is_beep=False)`

Envia transcrição para o LLM para análise contextual.

**Parâmetros:**
- `text` (str): Transcrição do áudio
- `duration` (float): Duração em segundos
- `rms` (float): Volume RMS
- `is_beep` (bool): Se beep foi detectado

**Retorna:** `str` - Classificação do LLM

**Comportamento:**
- Usa Gemini (`gemini-2.0-flash-exp`)
- Fallback automático para Groq (Llama 3.3 70B) em caso de erro
- **Sticky Fallback:** Se Groq funcionar, continua usando Groq

**Exemplo:**
```python
classificacao_llm = classifier.analyze_with_llm(
    text="Olá, você ligou para...",
    duration=8.5,
    rms=0.035
)
```

---

#### `call_groq_fallback(prompt)`

Chama API da Groq como fallback do Gemini.

**Modelo:** `llama-3.3-70b-versatile`

**Retorna:** `str` - Resposta do LLM

---

### Organização de Arquivos (LLM)

Quando `organize=True`, arquivos classificados via LLM vão para:
```
relatorios/
├── IA__atendimento_de_maquina/
├── IA__humano/
└── IA__cliente_mudo/
```

Classificações via regras/RAG vão para pastas padrão (sem prefixo `IA__`).

---

## RagSearchEngine

**Arquivo:** `src/rag_search.py`  
**Descrição:** Motor de busca semântica usando embeddings Google (`text-embedding-004`).

### Construtor

```python
RagSearchEngine(vector_store_path="vector_store.json")
```

**Parâmetros:**
- `vector_store_path` (str): Caminho do banco vetorial JSON

**Exemplo:**
```python
rag = RagSearchEngine("data/vector_store.json")
```

---

### Métodos

#### `search(text, threshold=0.85)`

Busca padrão mais similar no banco vetorial.

**Parâmetros:**
- `text` (str): Texto da query
- `threshold` (float): Score mínimo (0.0-1.0) para considerar match

**Retorna:** `tuple` (match, score)
- `match` (dict): `{"padrao": "nome_padrao", "texto": "exemplo...", "embedding": [...]}`
- `score` (float): Similaridade de cosseno

**Exemplo:**
```python
match, score = rag.search("Deixe seu recado após o sinal", threshold=0.62)
if match:
    print(f"Padrão: {match['padrao']} (Score: {score:.3f})")
```

---

#### `get_embedding(text)`

Obtém embedding para texto (com cache local).

**Cache:** Armazena embeddings em `cache/embeddings/` (MD5 hash).

**Rotação de API Keys:** Usa até 3 chaves (`GEMINI_API_KEY`, `_2`, `_3`) automaticamente.

**Retorna:** `list[float]` - Vetor de embedding (768 dimensões)

---

### Estatísticas de Cache

```python
print(f"Cache hits: {rag.cache_hits}")
print(f"Cache misses: {rag.cache_misses}")
```

---

## Utilitários

### 📡 padroes_operadoras.py - Detector de Mensagens de Operadoras

**Arquivo:** `src/padroes_operadoras.py`  
**Descrição:** Biblioteca com **227+ padrões** de mensagens de operadoras brasileiras (Vivo, Claro, TIM, Oi) baseados em regulamentações ANATEL.

#### Dicionário de Padrões (`PADROES_OPERADORAS`)

Contém 10 categorias de mensagens:

| Categoria | Exemplos | Qtd Padrões |
|-----------|----------|-------------|
| `numero_inexistente` | "o número que você discou não existe", "número desativado" | 16 |
| `bloqueio_restricao` | "telefone encontra-se bloqueado", "saldo insuficiente" | 10 |
| `falha_rede` | "todas as linhas estão ocupadas", "serviço indisponível" | 8 |
| `fora_de_area` | "fora da área de cobertura", "sem cobertura" | 7 |
| `ocupado` | "a pessoa não pode atender", "linha ocupada" | 4 |
| `tente_mais_tarde` | "tente mais tarde", "ligue novamente mais tarde" | 4 |
| `voicemail` | "deixe seu recado após o sinal", "caixa postal" | 65+ |
| `operadora_*` | Mensagens específicas de Vivo, Claro, TIM, Oi | 12 |
| `ura_atendimento` | "pressione 1", "menu de opções" | 6 |

#### Função Principal

```python
detectar_padrao_operadora(transcricao)
```

**Parâmetros:**
- `transcricao` (str): Texto transcrito do áudio

**Retorna:** `tuple` (tipo_padrao, classificacao)
- `tipo_padrao` (str): Uma das categorias acima (`"numero_inexistente"`, `"voicemail"`, etc.)
- `classificacao` (str): `"ANÚNCIO DE OPERADORA"` ou `"ATENDIMENTO DE MÁQUINA"`
- `(None, None)` se nenhum padrão detectado

**Lógica de Classificação:**
- **ANÚNCIO DE OPERADORA:** `numero_inexistente`, `bloqueio_restricao`, `falha_rede`, `fora_de_area`, `tente_mais_tarde`
- **ATENDIMENTO DE MÁQUINA:** `ocupado`, `voicemail`, `operadora_*`, `ura_atendimento`

**Exemplo de Uso:**
```python
from padroes_operadoras import detectar_padrao_operadora, PADROES_OPERADORAS

# Verificar padrões disponíveis
print(f"Padrões de voicemail: {len(PADROES_OPERADORAS['voicemail'])}")

# Detectar padrão em transcrição
texto = "sua chamada está sendo encaminhada para a caixa postal"
tipo, classificacao = detectar_padrao_operadora(texto)

if tipo:
    print(f"Padrão: {tipo}")  # "voicemail"
    print(f"Classificação: {classificacao}")  # "ATENDIMENTO DE MÁQUINA"
else:
    print("Nenhum padrão detectado")
```

**Casos de Uso:**
- Classificação rápida sem LLM (economia)
- Validação de resultados RAG
- Detecção de anúncios antes do 200 OK (SIP)

---

### 🎤 diarization.py - Contador de Falantes

**Arquivo:** `src/diarization.py`  
**Descrição:** Wrapper para **Pyannote.audio 3.1** que conta quantos falantes diferentes há em um áudio.

#### Classe `SpeakerDiarizer`

**Construtor:**
```python
SpeakerDiarizer(token=None)
```

**Parâmetros:**
- `token` (str, opcional): Token HuggingFace. Se `None`, lê de `HF_TOKEN` (variável de ambiente)

**Requisitos:**
- Modelo: `pyannote/speaker-diarization-3.1` (gated - requer token)
- GPU: Opcional (usa CUDA se disponível, senão CPU)

#### Métodos

##### `load_model()`
Carrega pipeline Pyannote (lazy loading).

##### `process_file(audio_path)`

Analisa áudio e retorna informações de falantes.

**Retorna:** `dict`
```python
{
    "num_speakers": 2,  # Número de falantes únicos
    "turns": 15,        # Número de turnos de fala
    "speakers": ["SPEAKER_00", "SPEAKER_01"],  # IDs dos falantes
    "error": None       # Se houver erro
}
```

**Exemplo de Uso:**
```python
from diarization import SpeakerDiarizer
import os

# Configurar token
os.environ["HF_TOKEN"] = "hf_..."

# Inicializar
diarizer = SpeakerDiarizer()

# Processar áudio
result = diarizer.process_file("chamada.wav")

print(f"Falantes: {result['num_speakers']}")
print(f"Turnos: {result['turns']}")

if result['num_speakers'] == 1:
    print("Monólogo (provável máquina/voicemail)")
elif result['num_speakers'] >= 2:
    print("Diálogo (provável humano)")
```

**Integração com Classificador:**
O `CallClassifier` usa diarização para:
- Diferenciar monólogos (1 falante = máquina) de diálogos (2+ = humano)
- Complementar classificação quando RAG/keywords falham

**Patches de Compatibilidade:**
O módulo inclui 2 patches automáticos:
1. **Torchaudio 2.x:** Adiciona `list_audio_backends()` para compatibilidade com SpeechBrain
2. **PyTorch 2.6+:** Adiciona classes Pyannote aos `safe_globals` (segurança pickle)

---

### 📊 generate_report.py - Gerador de Relatórios Excel

**Arquivo:** `src/generate_report.py`  
**Descrição:** Converte CSV de classificação em **relatório Excel profissional** com dashboard executivo.

#### Função Principal

```python
generate_report(csv_path)
```

**Parâmetros:**
- `csv_path` (str): Caminho do CSV gerado por `CallClassifier.process_batch()`

**Saída:** Arquivo Excel em `relatorios/Relatorio_Auditoria_YYYYMMDD_HHMM.xlsx`

#### Estrutura do Excel

**Aba 1: Dashboard (Resumo Executivo)**
- 📊 Gráfico de barras (distribuição por categoria)
- 📈 Estatísticas gerais (total, categorias únicas)
- 📋 Tabela resumo com % e quantidade

**Aba 2: Análise Detalhada**
- Todas as chamadas com colunas:
  - Arquivo, Classificação, Detalhes, Transcrição, Caminho
- **Formatação condicional:**
  - 🟢 Verde: `ATENDIMENTO HUMANO`
  - 🔴 Vermelho: `LIGAÇÃO MUDA`, `CLIENTE MUDO`
  - 🟠 Amarelo: `ATENDIMENTO DE MÁQUINA`
  - 🔵 Azul: `ANÚNCIO DE OPERADORA`
  - 🟣 Roxo: `ATENDIMENTO DE PADRÃO CONHECIDO`

**Aba 3: Candidatos RAG (se existirem)**
- Chamadas marcadas como `candidato_rag = True`
- Para análise e inclusão futura no RAG

**Exemplo de Uso:**
```python
from generate_report import generate_report

# Após processar lote
generate_report("relatorios/resultado_batch.csv")

# Saída: relatorios/Relatorio_Auditoria_20260208_1145.xlsx
```

**Categorias Padrão (garantidas no dashboard):**
1. ATENDIMENTO HUMANO
2. ATENDIMENTO DE MÁQUINA
3. ATENDIMENTO DE PADRÃO CONHECIDO
4. LIGAÇÃO MUDA
5. CLIENTE MUDO
6. ANÚNCIO DE OPERADORA

**Formatações Aplicadas:**
- Cabeçalhos: Azul escuro (#4472C4) com texto branco
- Linhas alternadas: Cinza claro para legibilidade
- Células de transcrição: Wrap text automático
- Larguras de coluna: Ajustadas automaticamente

**Requisitos:**
- `pandas`
- `xlsxwriter`

---

### 🔧 Exemplo Integrado

```python
from classifier_llm import SmartCallClassifier
from generate_report import generate_report

# 1. Processar lote
classifier = SmartCallClassifier()
classifier.process_batch(
    input_path="amostras/",
    output_csv="relatorios/resultado.csv",
    organize=True
)

# 2. Gerar relatório Excel
generate_report("relatorios/resultado.csv")

# 3. Abrir Excel gerado
# relatorios/Relatorio_Auditoria_20260208_1145.xlsx
```

---

## 🔧 Exemplos de Uso Completo

### 1. Processamento Simples

```python
from classifier import CallClassifier

classifier = CallClassifier()
result = classifier.classify("audio.wav")
print(result["classificacao"])
```

---

### 2. Processamento com LLM

```python
from classifier_llm import SmartCallClassifier

classifier = SmartCallClassifier()
result = classifier.classify("audio.wav")

if "IA:" in result["detalhes"]:
    print(f"LLM: {result['classificacao']}")
```

---

### 3. Lote com Paralelismo

```bash
# Via linha de comando
python scripts/processamento_lote.py amostras/ \
    --output relatorios/resultado.csv \
    --workers 7 \
    --organize
```

---

### 4. Busca RAG Manual

```python
from rag_search import RagSearchEngine

rag = RagSearchEngine()
match, score = rag.search("deixe sua mensagem", threshold=0.62)

if match:
    print(f"Padrão: {match['padrao']}")
    print(f"Confiança: {score:.2%}")
```

---

## 📊 Metadados do Resultado

Todos os métodos `classify()` retornam metadados adicionais:

| Campo | Tipo | Descrição |
|-------|------|-----------|
| `metodo` | str | `"rag"`, `"keyword"`, `"llm"`, `"signal"` |
| `origem_conhecida` | bool | Se padrão foi reconhecido (RAG/keyword) |
| `candidato_rag` | bool | Se foi candidato para inclusão futura no RAG |
| `padrao_rag` | str | Nome do padrão RAG usado (se aplicável) |

---

## 🔗 Fluxograma de Decisão

```mermaid
graph TD
    A[Áudio] --> B{RMS < 0.01?}
    B -->|Sim| C[LIGAÇÃO MUDA]
    B -->|Não| D{Beep detectado?}
    D -->|Sim| E[ATENDIMENTO DE MÁQUINA]
    D -->|Não| F[Transcreve Whisper]
    F --> G{RAG score ≥ 0.62?}
    G -->|Sim| H[Classificação RAG]
    G -->|Não| I{Score 0.45-0.62?}
    I -->|Sim| J[LLM Near-Miss]
    I -->|Não| K{Keyword match?}
    K -->|Sim| L[Classificação Keyword]
    K -->|Não| M{Diarização}
    M --> N{1 falante?}
    N -->|Sim| O[MÁQUINA]
    N -->|Não| P[HUMANO/LLM]
```

---

## 📝 Notas de Versão

### v3.3 (Fevereiro 2026)
- ✅ RAG Near-Miss Logic (0.45-0.62)
- ✅ Processamento Paralelo
- ✅ API Key Propagation

### v3.2 (Janeiro 2026)
- ✅ Dual-Pass Transcription (VAD adaptativo)
- ✅ Whisper Large-v3-Turbo como padrão

### v3.0 (Dezembro 2024)
- ✅ RAG com threshold 0.62
- ✅ Validação cruzada de keywords

---

**Atualizado em:** 08/02/2026  
**Versão do Sistema:** v3.3

---

## SpeakerDiarizer

**Arquivo:** `src/diarization.py`  
**Descrição:** Identifica quantos falantes únicos existem no áudio e quando cada um fala (Speaker Diarization).

### Construtor

```python
SpeakerDiarizer(token=None)
```

**Parâmetros:**
- `token` (str, opcional): Token do HuggingFace. Se None, procura pela variável de ambiente `H F_TOKEN`.

**Exemplo:**
```python
diarizer = SpeakerDiarizer()
diarizer.load_model()
```

---

### Métodos

#### `load_model()`

Carrega o modelo de diarização Pyannote na memória (lazy loading).

**Modelo Padrão:** `pyannote/speaker-diarization-community-1`  
**Fallback:** `pyannote/speaker-diarization-3.1` (se Community-1 inacessível)

**Variável de Ambiente:**
- `PYANNOTE_MODEL=official` força o uso do modelo Legacy (3.1)

**Exemplo:**
```python
diarizer.load_model()  # Carrega Community-1 (default)
```

---

#### `process_file(audio_path)`

Processa um arquivo de áudio e retorna informações sobre os falantes.

**Parâmetros:**
- `audio_path` (str): Caminho do arquivo de áudio

**Retorna:** `dict` com:
- `num_speakers` (int): Número de falantes únicos detectados
- `turns` (int): Número de turnos de fala
- `speakers` (list): Lista de IDs dos falantes
- `overlap_duration` (float): Duração total de overlaps (segundos)
- `overlap_ratio` (float): Razão overlap/fala (0.0 a 1.0)
- `total_duration` (float): Duração total do áudio
- `is_likely_human_dialogue` (bool): True se overlap > 1% e num_speakers >= 2
- `error` (str, opcional): Mensagem de erro se falhou

**Auto-Healing (ADPCM):**
Se detectar arquivo MS ADPCM (erro de seek), converte automaticamente para PCM 16kHz via `ffmpeg` e reprocessa.

**Exemplo:**
```python
result = diarizer.process_file("audio.wav")
print(f"Falantes: {result['num_speakers']}")
print(f"Overlap: {result['overlap_ratio']:.2%}")
```

---

## ForensicAnalyzer

**Arquivo:** `src/forensic_analyzer.py`  
**Descrição:** Análise forense multi-camadas para distinguir chamadas humanas  de robóticas (URAs).

### Função Principal

#### `compute_forensic_score(audio_path, transcription, diarizer)`

Calcula Score Sintético (-1.0 a +1.0) usando 6 camadas de análise.

**Parâmetros:**
- `audio_path` (str): Caminho do arquivo de áudio
- `transcription` (str): Transcrição Whisper
- `diarizer` (SpeakerDiarizer): Instância do diarizador (já inicializado)

**Retorna:** `tuple` de 3 elementos:
1. `score` (float): Score Sintético
   - `> 0.4`: Robô/URA (alta confiança)
   - `< -0.2`: Humano (alta confiança)
   - `Entre -0.2 e 0.4`: Zona Incerta (acionar LLM)
2. `diar_info` (dict): Informações de diarização
3. `spec_info` (dict): Informações espe ctrais (Librosa)

**Camadas de Análise:**
1. **Física (Librosa):** Espectro de frequências
2. **Comportamental (Pyannote):** Interrupções e overlaps
3. **Contagem (Pyannote):** Número de falantes
4. **Semântica (Whisper):** Palavras-chave URA
5. **Fusão:** Combinação de probabilidades
6. **LLM Tira-Teima:** Gemini/Groq para casos incertos

**Exemplo:**
```python
score, diar, spec = compute_forensic_score(
    audio_path="call.wav",
    transcription="menu opção",
    diarizer=SpeakerDiarizer()
)

if score > 0.4:
    print("Robô confirmado!")
elif score < -0.2:
    print("Humano confirmado!")
else:
    print(f"Incerto (score={score:.2f}), aconselha LLM")
```

---

