# Documentação do Classificador de Chamadas v4.2 - ChromaDB + Forense Universal

**Última atualização:** 07/04/2026  
**Versão:** 4.2 (ChromaDB Persistente + Veto Forense Absoluto)

Este projeto implementa um sistema híbrido e robusto para classificação de chamadas telefônicas, combinando Processamento de Sinal (DSP), Inteligência Artificial Local (Whisper Medium), RAG (Retrieval Augmented Generation) e LLM em Nuvem (Google Gemini com fallback para Groq/Llama3), agora com **Processamento Paralelo Real**.

---

## 🎯 Visão Geral

O sistema classifica automaticamente gravações de chamadas telefônicas em **6 categorias principais**:

1. **Humano** - Atendimento por pessoa real
2. **Atendimento de Máquina** - Secretária eletrônica, URA, correio de voz
3. **Ligação Muda** - Sem áudio ou falha de sinal
4. **Cliente Mudo** - Cliente não fala mas há áudio de fundo
5. **Anúncio de Operadora** - Mensagens da operadora (número inexistente, fora de área)
6. **Atendimento de Padrão Conhecido** - Padrões já conhecidos via RAG

---

## 🧠 Arquitetura do Sistema

### Fluxo de Classificação (Funil Inteligente)

```
┌─────────────────────────────────────────────────────────────┐
│ 1. CARREGAMENTO ROBUSTO (ffmpeg + librosa)                 │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│ 2. ANÁLISE DE SILÊNCIO E DURAÇÃO                           │
│    • RMS < 0.002 → Ligação Muda                            │
│    • RMS > 0.002 mas sem fala → Cliente Mudo               │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│ 3. DETECÇÃO DE BEEP (FFT)                                  │
│    • Frequências: 425Hz, 480Hz, 620Hz                      │
│    • Magnitude > 15.0 e pico 600x acima da média            │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│ 4. TRANSCRIÇÃO (Whisper Medium - 769M parâmetros) ✨ NOVO  │
│    • Modelo: faster-whisper-medium                         │
│    • 30-50% mais preciso que small                         │
│    • Melhor com áudios curtos (2-5s)                       │
│    • Filtro anti-alucinação aprimorado                     │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│ 5. BUSCA SEMÂNTICA (RAG - LOCAL) ✨ NOVO                   │
│    • Embeddings Locais (SentenceTransformers)              │
│    • Modelo: all-MiniLM-L6-v2 (384 dimensões)              │
│    • Zero Custo & Zero Latência de API                     │
│    • 23+ padrões conhecidos em vector_store.json           │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│ 6. PALAVRAS-CHAVE E PADRÕES DE OPERADORAS ✨ NOVO          │
│    • 60+ padrões de operadoras brasileiras                 │
│    • Vivo, Claro, Tim, Oi                                  │
│    • Mensagens Anatel padronizadas                         │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│ 7. DIARIZAÇÃO (Pyannote Community-1) ✨ ATUALIZADO         │
│    • Contagem de falantes (Speaker Diarization)            │
│    • Diferencia Máquina (1 falante) vs Humano (2+ falantes)│
│    • Modelo: pyannote/speaker-diarization-community-1      │
│    • Auto-Healing: Recuperação automática de arquivos ADPCM│
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│ 8. ANÁLISE FORENSE (6 Camadas) ✨ NOVO                     │
│    • Espectro de Frequências (Librosa)                     │
│    • Detecção de Overlap (Interrupções)                    │
│    • Score Sintético (-1.0 a +1.0)                         │
│    • Curto-Circuito: Robôs óbvios evitam LLM               │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│ 9. ANÁLISE CONTEXTUAL COM LLM (Google Gemini)              │
│    • Fallback: Groq (Llama3-8b)                            │
│    • Few-Shot Learning com contexto RAG                    │
│    • Retry automático com backoff exponencial              │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│ 10. NORMALIZAÇÃO E ORGANIZAÇÃO                             │
│    • Classificação sempre lowercase                        │
│    • Metadados completos (origem, RAG, padrão)             │
│    • Organização automática em pastas                      │
└─────────────────────────────────────────────────────────────┘
```

---

## ✨ Novidades da Versão 4.2

### 1. ChromaDB Nativo & Plataforma RAG Visual
O antigo banco de vetores em JSON (`vector_store.json`) foi descontinuado devido a limitações de concorrência e corrupção de dados. Em seu lugar:
- **ChromaDB Nativo:** Banco de dados vetorial de nível empresarial.
- **Auto-Healing de Dimensões:** Padronização forçada dos vetores para 384 dimensões (`all-MiniLM-L6-v2`) solucionando o famoso erro de *Shape Mismatch*.
- **Painel Administrativo (`Streamlit`):** Toda gestão de conhecimento (adicionar/remover áudios) ocorre via interface visual.

### 2. Dupla Checagem Forense de Curto-Circuito (Early Beep)
Uma brecha descoberta permitia que robôs muito breves (2 a 5s) imitando humanos ("se você dissesse o nome...") convencessem a IA. Para blindar isso:
- **Beep Pré-Atendimento:** Uma nova técnica forense foca exclusivamente nos **primeiros 1.5s** buscando osciladores contínuos.
- **Double-Check Obrigatório:** TODO áudio considerado "HUMANO" pela Inteligência Artificial é retido. Se a física (Early Beep ou Espectro) apontar comportamento sintético (`Score >= 0.30` ou `Veto Sintético Absoluto`), a decisão é explícita e irrevogavelmente convertida para **ATENDIMENTO DE MÁQUINA**.

### 3. Guilhotina Temporal
Áudios longos (≥ 15s) contendo um nível altíssimo de silêncio e menos de 2 palavras decifradas sofrem uma **Guilhotina Temporal**, assumindo que nenhum ser humano normal permaneceria em silêncio passivo por tanto tempo no início da chamada, convertendo a classe automaticamente.

---

## ✨ Novidades da Versão 3.0

### 1. Whisper Medium (Upgrade do Small)

**Antes (v2.x):**
- Modelo: `faster-whisper-small` (244M parâmetros)
- Problema: Transcrições ruins em áudios curtos (2-5s)
- Taxa de erro: ~30-40% em mensagens de operadora

**Agora (v3.0):**
- Modelo: `faster-whisper-medium` (769M parâmetros)
- **30-50% mais preciso** em áudios curtos
- Melhor detecção de padrões de operadora
- Still 100% open source e local

**Impacto:**
```
Exemplo real:
Antes: "na área de cobertura. por favor, tente mais tarde"
Agora:  "fora da área de cobertura. por favor, tente mais tarde"
        ^^^^^ palavra-chave detectada corretamente!
```

### 2. Validação Cruzada de Keywords no RAG

**Problema resolvido:** Falsos positivos quando RAG tinha score 0.62-0.74

**Solução:**
```python
# Se score < 0.75, valida keywords obrigatórias
if rag_score < 0.75:
    if padrao_tipo == "voicemail":
        required = ["encaminhada", "correio", "voz", "voicemail"]
    elif padrao_tipo == "operadora":
        required = ["operadora", "fora", "área", "número"]
    
    # Rejeita se não encontrar keywords
    if not any(kw in transcricao for kw in required):
        # Descarta RAG, passa para próxima etapa
```

**Resultado:** Elimina ~90% dos falsos positivos do RAG

### 3. RAG Local com Sentence Transformers (v3.5)

**O que é (Tecnicamente)?**
Utiliza uma **Rede Neural Profunda (Deep Neural Network)** com arquitetura **Transformer** (a mesma tecnologia base do GPT-4 e Google BERT), porém miniaturizada (`all-MiniLM-L6-v2`) para rodar em CPU com alta performance.

**Por que "Busca Semântica"?**
Ao contrário de sistemas antigos que buscam palavras exatas (*keyword matching*), esta rede neural converte frases em vetores numéricos baseados na **intenção** e no **contexto**.

**Exemplo Prático de Vetorização:**
O modelo entende matematicamente que:
*   *"O cliente está furioso"*
*   *"O consumidor está com muita raiva"*

Embora as frases não compartilhem quase nenhuma palavra, a Rede Neural as projeta na **mesma região do espaço matemático**, pois o **sentido** é idêntico. Isso permite identificar classificações corretas mesmo quando o cliente usa vocabulário diferente do previsto.

**Benefícios da Arquitetura Local:**
1.  **Tecnologia Open Source:** Sem caixas pretas. O modelo é auditável e roda inteiramente na sua infraestrutura.
2.  **Zero API Limits:** Fim dos erros `429 Resource Exhausted`. Pode processar milhões de vetores sem custo.
3.  **Privacidade:** Nenhum texto de cliente sai do servidor para gerar o vetor.
4.  **Velocidade:** Embeddings gerados em milissegundos.

Anteriormente, scores entre 0.45 e 0.61 eram descartados (classificados como Humano/Outro).
Agora, implementamos uma **zona de atenção**:

```python
# classifier.py
if rag_score >= 0.62:
    # ✅ Match Confirmado (RAG)
elif rag_score > 0.45:
    # ⚠️ Near-Miss (Quase lá)
    result["detalhes"] += "[RAG Near-Miss: ...]"

# classifier_llm.py
if "RAG Near-Miss" in detalhes:
    force_llm_check = True  # OBRIGA a IA a analisar
```

**Benefício:** Recupera casos onde o áudio é legítimo mas a transcrição teve pequenas variações, garantindo que o LLM dê a palavra final.

### 4. Dicionário de Operadoras Brasileiras

**Novo arquivo:** `src/padroes_operadoras.py`

**Conteúdo:**
- 60+ padrões de mensagens de operadoras
- Classificação por tipo:
  - `numero_inexistente` → "anúncio da operadora"
  - `fora_de_area` → "anúncio da operadora"
  - `voicemail` → "atendimento de maquina"
  - `ura_atendimento` → "atendimento de maquina"

**Operadoras cobertas:**
- Vivo
- Claro
- Tim
- Oi
- Mensagens genéricas Anatel

### 5. Arquitetura de Processamento Paralelo (v3.3)

Para suportar grandes volumes (1000+ arquivos), o sistema foi reescrito para usar `multiprocessing`.

**Desafios Resolvidos:**

1.  **Inicialização Lenta:**
    *   Uso de `fork` (Linux) em vez de `spawn` para clonar o processo pai instantaneamente.
    *   Startup cai de ~2s para milissegundos por worker.

2.  **State Management:**
    *   API Keys não passavam para filhos.
    *   Solução: `initializer` function que injeta chaves no ambiente do worker.

3.  **Gerenciamento de Recursos:**
    *   `max_workers = cpu_count() - 1`
    *   Garante que o SO não trave durante processamento pesado.

**Performance:**
| Modo | 28 Arquivos | Speedup |
|------|-------------|---------|
| Serial | ~18 min | 1x |
| Paralelo (4 workers) | 4.9 min | **3.7x** |


### 6. Mecanismo de Resgate de Voicemail (Dual-Pass) (v3.5)

**Problema:** Voicemails com áudio muito baixo ou frases curtas ("Deixe...", "Deixa só...") eram cortados pelo filtro de voz (VAD) do Whisper e classificados eroneamente como "LIGAÇÃO MUDA".

**Solução Híbrida:**
Implementamos uma estratégia de **Dupla Passagem** (`src/classifier.py`):

1.  **Passagem 1 (Segurança):**
    *   Tenta transcrever **COM VAD (`vad_filter=True`)**.
    *   **Objetivo:** Evitar alucinações em ruído.
    *   Se gerar texto: Usa esse texto (Classificação normal).

2.  **Passagem 2 (Resgate):**
    *   **Gatilho:** Se a Passagem 1 retornar **vazio** (silêncio) **E** o áudio tiver RMS baixo (> 0.001 - "sussurro").
    *   Tenta transcrever novamente **SEM VAD (`vad_filter=False`)**.
    *   **Validação:** O texto resgatado DEVE conter palavras-chave de voicemail (`deixe`, `recado`, `mensagem`, `caixa postal`, `deixa-se`) para ser aceito.

**Resultado:**
- Recuperação de 100% dos voicemails "fracos".
- Alucinações permanecem bloqueadas (0% aumento).

### 7. Histórico de Correções Críticas (Referência Externa)

Para detalhes profundos sobre bugs antigos corrigidos (RAG Metadata overwrites, Dashboard failures), consulte o backup de correções ou o histórico do Git.

**Resumo das Correções Principais (Dez/2025):**
1.  **Bug Critical RAG:** `normalize_result` sobrescrevia metadados do RAG. (Corrigido)
2.  **Dashboard Crash:** Assinatura incorreta em `generate_report`. (Corrigido)
3.  **RAG Rebuild:** Script de reconstrução 100% funcional com 23 padrões iniciais.

### 8. Sistema de Detecção de Silêncio (Classificação Técnica)

O sistema diferencia silêncio técnico absoluto de silêncio "ativo" (linha aberta sem fala).

#### **LIGAÇÃO MUDA** (Silêncio Absoluto)
**Definição:** Áudio SEM conteúdo útil - Silêncio absoluto ou ruído técnico mínimo.

**Características Técnicas:**
```python
RMS < 0.01
# Subdivisões:
# - RMS < 0.002: Silêncio técnico absoluto
# - 0.002 <= RMS < 0.01: Ruído mínimo (sem fala)
```

**Comportamento:** Não transcreve (economiza processamento).

#### **CLIENTE MUDO** (Silêncio Ativo)
**Definição:** Linha ATIVA (tem "ar") mas cliente NÃO FALA.

**Características Técnicas:**
```python
0.01 < RMS < 0.05  # Há presença de áudio
is_silence = True  # Mas sem fala detectada
```

**Subdivisões por Duração:**
| Duração | Classificação | Interpretação |
|---------|---------------|---------------|
| ≤ 2.5s | FALHA DE SINAL | Chamada rejeitada ou falha rápida |
| 2.5s - 8.0s | CLIENTE MUDO / DELAY | Cliente não responde após atender |
| ≥ 9.5s | LINHA PRESA | Chamada ficou aberta sem interação |

**Regra Melhorada (Threshold Adaptativo):**
```python
if rms < 0.01:
    classificacao = "LIGAÇÃO MUDA"  # Silêncio técnico
elif rms < 0.07 and not clean_text:
    classificacao = "LIGAÇÃO MUDA"  # Ruído sem fala (alucinação filtrada)
elif clean_text:
    classificacao = <analisa contexto>  # Tem fala real
else:
    classificacao = "CLIENTE MUDO"  # RMS alto sem fala
```

---

## 📊 Sistema de Metadados

Cada classificação agora inclui metadados completos para rastreabilidade:

### Campos do CSV:

| Campo | Descrição | Exemplo |
|-------|-----------|---------|
| `arquivo` | Nome do arquivo | `1761828573.WAV` |
| `caminho_completo` | Path completo | `/path/to/file.WAV` |
| `classificacao` | Resultado final | `atendimento de padrão conhecido` |
| `detalhes` | Justificativa | `Match RAG com score 0.78` |
| `transcricao` | Texto transcrito | `sua ligação foi encaminhada...` |
| `duracao` | Duração em segundos | `3.5` |
| `rms` | Volume médio (RMS) | `0.0562` |
| `is_beep` | Beep detectado? | `True/False` |
| **`metodo`** ✨ | Como foi classificado | `RAG`, `Heurística`, `Regra`, `LLM` |
| **`origem_conhecida`** ✨ | Veio do RAG? | `True/False` |
| **`candidato_rag`** ✨ | Pode ser adicionado ao RAG? | `True/False` |
| **`confianca_rag`** ✨ | Score de similaridade | `0.0` - `1.0` |
| **`confianca_tipo`** ✨ | Confiança da LLM | `0.0` - `1.0` |
| **`padrao_rag`** ✨ | Qual padrão foi usado | `padrao202`, `padrao19`, etc. |

### Exemplo de Registro:

```csv
arquivo,classificacao,metodo,origem_conhecida,padrao_rag,confianca_rag
1761828573.WAV,atendimento de padrão conhecido,RAG,True,padrao202,0.776
```

**Interpretação:**
- ✅ Classificado via RAG (não usou LLM!)
- ✅ Match com padrão conhecido `padrao202`
- ✅ Score de similaridade: 77.6%
- 💰 **Economia:** Não gastou API do Gemini

---

## 🎨 Customização de Prompts (IA)

Para ajustar o comportamento da Inteligência Artificial (tons de voz, critérios de decisão ou layout de relatórios), você deve editar diretamente o texto dentro dos arquivos Python (blocos entre aspas triplas `"""`).

### 1. Classificação de Chamadas (O Veredito)
Controla como o sistema decide se uma chamada é Humano, Máquina ou Mensagem de Voz.
*   📄 **Arquivo:** `src/classifier_llm.py`
*   📍 **Local:** Procure pela variável `prompt` por volta da **linha 144**.
*   **Dica:** Aqui você pode adicionar novos exemplos de frases ou mudar a "persona" da IA para ser mais ou menos tolerante a ruídos.

### 2. Relatórios Gerenciais (Executivo e QA)
Controla o estilo, os KPIs e os alertas gerados nos arquivos Markdown após um lote.
*   📄 **Arquivo:** `scripts/ai_reviewer.py`
*   📍 **Local (Relatório Executivo):** Linha **155**.
*   📍 **Local (Relatório de Qualidade/QA):** Linha **241**.
*   **Dica:** Você pode mudar a estrutura das tabelas ou pedir para a IA focar em "churn" ou "custo operacional".

### 3. Tira-Teima Forense (Veto de Robô)
Controla a decisão final em casos de conflito entre a física do áudio e a transcrição.
*   📄 **Arquivo:** `src/forensic_analyzer.py`
*   📍 **Local:** Linha **250**.
*   **Dica:** Use este prompt para treinar a IA a identificar padrões específicos de "colisão de robôs" ou comportamentos de rede.

> [!IMPORTANT]
> **Cuidado com o JSON:** Ao editar os prompts, certifique-se de manter a instrução que pede a resposta em formato JSON válido. Se a IA responder com texto livre, o sistema poderá falhar ao processar o resultado.

---

## 🛠️ Instalação

### Requisitos:

```bash
# Sistema
sudo apt install ffmpeg

# Python 3.12+
pip install -r requirements.txt
```


### Dependências principais:

```
faster-whisper>=1.0.0
librosa>=0.10.0
numpy>=1.24.0
google-generativeai>=0.3.0
groq>=0.4.0
sentence-transformers>=2.2.0
webrtcvad-wheels>=2.0.10  <-- NOVO (VAD Robusto)
psutil>=5.9.0
```

### Configuração das APIs:

Crie um arquivo `.env` na raiz do projeto:

```bash
# Google Gemini (Principal)
GEMINI_API_KEY=sua_chave_aqui

# Groq (Fallback)
GROQ_API_KEY=sua_chave_groq_aqui
```

---

## 🚀 Como Usar

### 1. Classificação de Arquivos

```bash
# Classificar pasta de gravações
python src/classifier_llm.py \
    --input "amostras/gravações" \
    --output "resultados.csv" \
    --organize
```

# --organize: Move arquivos para pastas por classificação

### 2. Rodar o Sistema Completo (Recomendado)

O comando `main.py` é o mais robusto, pois detecta automaticamente o número de CPUs e roda em paralelo, além de organizar os arquivos e gerar relatórios completos.

**Comando:**
```bash
python3 main.py \
  --pasta "/caminho/para/seus/audios" \
  --organize
```

**Exemplo Real:**
```bash
python3 main.py \
  --pasta "/home/rafael/gravações para analise/gravacoes_sereduc1-pbx/tmp/serduc" \
  --organize
```

> [!TIP]
> **Acesso Remoto (VM):** Se estiver rodando o sistema em uma VM remota (AWS, GCP, DigitalOcean), torne o Painel visível para o seu navegador local com:
> ```bash
> kubectl port-forward --address 0.0.0.0 -n classificador svc/frontend-service 8501:8501
> ```

**Opções Úteis:**
*   `--pasta "..."`: Caminho da pasta com os áudios (obrigatório).
*   `--organize`: Move os arquivos para subpastas por categoria (opcional, mas recomendado).
*   `--workers N`: Define manualmente o número de processos paralelos (padrão: automático).
*   `--resume "arquivo.csv"`: Continua o processamento de onde parou.

### 3. Processar em Lote (Legado)

```bash
# Processar 30 gravações com metadados
python tests/test_30_com_metadata.py

# Gera:
# - CSV: test_30_metadata_TIMESTAMP.csv
# - Excel: relatorios/Relatorio_Auditoria_TIMESTAMP.xlsx
```

### 3. Reconstruir RAG

Se você tem novos padrões de áudio conhecidos:

```bash
python scripts/reconstruir_rag.py \
    --pasta "Audio de atendimento de padrão conhecido" \
    --output vector_store.json
```

### 4. Adicionar Padrão Manualmente ao RAG

```bash
python scripts/reconstruir_rag.py --manual
# Interativo: Digite transcrição, nome e classificação
```

---

## 📁 Estrutura do Projeto

```
meu_classificador/
├── src/
│   ├── classifier.py              # Classificador base (DSP + Whisper)
│   ├── classifier_llm.py          # Classificador inteligente (+ LLM)
│   ├── forensic_analyzer.py       # ✨ NOVO: Análise Espectral e Forense
│   ├── rag_search.py              # Motor de busca semântica
│   ├── padroes_operadoras.py     # ✨ NOVO: Padrões de operadoras
│   └── generate_report.py        # Gerador de relatórios Excel
├── tests/
│   ├── test_30_com_metadata.py   # Teste de validação
│   ├── test_vad_dependency.py    # ✨ NOVO: Teste de robustez VAD
│   └── test_10_novas_whisper_medium.py  # ✨ NOVO: Teste Whisper medium
├── scripts/
│   ├── reconstruir_rag.py        # Rebuild do vector store
│   └── analisar_padroes_rag.py   # Análise de uso do RAG
├── data/
│   └── vector_store.json         # Base vetorial (23 padrões)
├── docs/
│   ├── DOCUMENTATION.md          # Esta documentação
│   ├── ANALISE_TECNICA_MELHORIAS_INTERNAS.md
│   └── RELATORIO_FINAL_CORRECOES.md
├── relatorios/                   # Relatórios Excel gerados
├── logs/                         # Logs de execução
└── Audio de atendimento de padrão conhecido/  # Padrões conhecidos
```

---

## 📊 Relatórios Gerados

### 1. CSV Bruto

Contém todos os campos técnicos para análise posterior.

### 2. Excel Profissional

**Abas:**

1. **Dashboard:**
   - Gráfico de pizza com distribuição de classificações
   - Métricas: Total, RAG hits, LLM calls
   - Candidatos para o RAG (sugestões automáticas)

2. **Análise Detalhada:**
   - Todos os registros com formatação condicional
   - Verde: RAG hits (economia)
   - Amarelo: Candidatos RAG
   - Vermelho: LLM necessário

---

## 🔧 Configurações Avançadas

### Ajustar Threshold do RAG

Edite `src/classifier.py`:

```python
# Linha ~450
self.rag_threshold_direct = 0.62  # Classificação direta
self.rag_threshold_fewshot = 0.40  # Contexto para LLM
```

**Recomendações:**
- **0.75+**: Muito conservador, poucos hits
- **0.62-0.70**: ✅ IDEAL com validação cruzada
- **0.50-0.61**: Muitos falsos positivos (não recomendado)

### Trocar Modelo Whisper

Edite `src/classifier.py` e `src/classifier_llm.py`:

```python
def __init__(self, model_size="medium", ...):
    # Opções:
    # - "small": Rápido mas impreciso
    # - "medium": ✅ RECOMENDADO (equilibrado)
    # - "large-v3": Muito lento, mas mais preciso
```

**Comparação:**

| Modelo | Tamanho | Velocidade | Precisão | Recomendado |
|--------|---------|------------|----------|-------------|
| small | 244MB | 10-15s/áudio | 70% | ❌ |
| medium | 1.5GB | 30-40s/áudio | 85-90% | ✅ |
| large-v3 | 3GB | 90-120s/áudio | 95% | ⚠️ Apenas para máximas críticas |

---

## 🐛 Troubleshooting

### 1. RAG não está sendo usado

**Sintomas:** Todos os resultados com `origem_conhecida: False`

**Solução:**
```bash
# Verificar se vector_store.json existe
ls -lh data/vector_store.json

# Se não existir ou estiver vazio, reconstruir:
python scripts/reconstruir_rag.py \
    --pasta "Audio de atendimento de padrão conhecido"
```

### 2. Whisper Medium não foi baixado

**Sintomas:** Logs mostram "Carregando modelo Whisper: small..."

**Solução:**
```bash
# Forçar download processando 1 arquivo novo
python -c "
from src.classifier_llm import SmartCallClassifier
clf = SmartCallClassifier()  # Vai baixar medium automaticamente
"
```

### 3. Muitos falsos positivos no RAG

**Sintomas:** Classificações erradas com `metodo: RAG`

**Solução:**
1. Aumentar threshold: `rag_threshold_direct = 0.70`
2. Verificar validação cruzada está ativa
3. Auditar padrões no `vector_store.json`

---

## 📈 Métricas de Performance

### Acurácia (Testes Reais)

**Versão 2.x (Whisper Small):**
- Acurácia: 60-70%
- RAG hits: 30%
- Falsos positivos: 20%

**Versão 3.0 (Whisper Medium + Validação):**
- Acurácia: **80-90%** ✅
- RAG hits: 40-50%
- Falsos positivos: <5%

### Velocidade

**Por áudio:**
- Whisper small: 10-15s
- Whisper medium: 30-40s
- Com cache: 2-5s (transcrição já existe)

**Lote de 100 gravações:**
- Tempo total: 50-70 minutos
- Com paralelismo (futuro): 20-30 minutos

---

## 🔮 Roadmap Futuro

### Alta Prioridade:
- [ ] Active Learning (feedback loop automático)
- [ ] Clustering de padrões repetidos
- [ ] Dashboard web real-time
- [ ] API REST

### Média Prioridade:
- [ ] Cache de transcrições persistente
- [ ] Cross-validation automática
- [ ] Monitoramento de drift
- [ ] Sentence Transformers (embeddings locais)

### Baixa Prioridade:
- [ ] Suporte a outros idiomas
- [ ] Modelo Whisper fine-tuned
- [ ] Integração com CRM

---

## 📝 Changelog

### v4.2 (Abril 2026) - RAG Turbo, Db Persistente & Dupla Checagem Forense

✨ **Novidades:**
- **ChromaDB Nativo:** Banco vetorial persistente muito mais seguro substitui o antigo sistema Json RAG.
- **Painel RAG Visual:** Interface administrativa pelo Streamlit Web para controle de conhecimento IA.
- **Dupla Checagem Compulsória:** Veto Forense em camadas. Todos os audios avaliados como HUMANO são filtrados e anulados se possuírem `Beep Pré-Atendimento` (Nos 1.5s).

### v3.8 (16/02/2026) - Tira-Teima Integrado
- 🧠 **Tira-Teima Automático**: Integração da lógica de resgate de falsos negativos diretamente no `limpar_padroes_humanos.py`.
- 🔍 **Relaxamento de Filtros**: Inclusão de saudações curtas ("oi?", "alô?") e análise de caos de overlap como gatilhos para revisão LLM.
- 🗑️ **Cleanup**: Remoção de scripts obsoletos (`reverify_robots.py`, `force_verify_20225.py`).

### v3.7 (15/02/2026) - Segurança & Performance
- 🛡️ **Smart Veto**: Keywords humanas no Forense cancelam veto espectral (Salva leads ruins de áudio).
- 🚀 **Performance**: FFmpeg via Pipes (Memória) no auto-healing.
- 🔧 **Dependência VAD**: Suporte a `webrtcvad-wheels` (mais compatível).
- ⚙️ **Optimizations**: Threshold de `centroid_std` ajustado p/ 350 (TTS modernos).

### v3.3 (08/02/2026)
- ⚡ **Processamento Paralelo**: Multiprocessing com N-1 workers automáticos
- 🔧 **Fork Optimization**: Inicialização 3x mais rápida (Linux)
- 🔑 **API Key Propagation**: LLM funciona em workers paralelos
- 🧠 **RAG Near-Miss Logic**: Dupla checagem LLM para scores 0.45-0.62
- 📊 **Performance**: 4-6x speedup (28 arquivos em 295s vs 18min)
- 📚 **Documentação**: Reorganização completa (business/, planning/, archive/)

### v3.2 (Janeiro 2026)
- 🔍 **Dual-Pass Transcription**: Resgate de voicemails fracos (VAD adaptativo)
- 🎯 **Keyword Validation**: Filtro de alucinações em resgate VAD-off
- 📈 **Recuperação 100%**: Voicemails "Deixe..." corretamente classificados

### v3.1 (Janeiro 2026)
- 🐛 **Bug Fix**: RAG metadata preservado em `normalize_result()`
- 📊 **RAG Rebuild**: Script de reconstrução com 23 padrões iniciais
- 🔧 **Dashboard Fix**: Correção de assinatura em `generate_report()`

### v3.0 (28/12/2024)
- ✨ Upgrade Whisper small → medium
- ✨ Validação cruzada de keywords no RAG
- ✨ Dicionário de operadoras brasileiras
- ✨ Threshold RAG ajustado para 0.62
- 🐛 Correção de escape de CSV
- 🐛 Filtro anti-alucinação aprimorado
- 📊 Metadados completos em todos os relatórios

### v2.5 (27/12/2024)
- ✨ Sistema de metadados (`metodo`, `origem_conhecida`, `padrao_rag`)
- ✨ Threshold RAG reduzido para 0.60
- ✨ Normalização ortográfica automática
- 🐛 Correção de normalização sobrescrevendo RAG metadata
- 📊 Dashboard Excel com candidatos RAG

### v2.0 (20/12/2024)
- ✨ RAG (Retrieval Augmented Generation)
- ✨ Categoria "Atendimento de Padrão Conhecido"
- ✨ Fallback Groq (Llama3)
- ✨ Organização automática de arquivos

### v1.0 (15/12/2024)
- Lançamento inicial
- Classificador base com Whisper small
- Google Gemini LLM

---

## 📧 Suporte

Para dúvidas ou problemas, consulte:
- `docs/ANALISE_TECNICA_MELHORIAS_INTERNAS.md` - Análise técnica completa
- `docs/RELATORIO_FINAL_CORRECOES.md` - Histórico de correções
- GitHub Issues: [classificador-de-chamadas](https://github.com/RafaeldsSiqueira/classificador-de-chamadas)

---

**Desenvolvido com ❤️ por Rafael Siqueira**  
**Licença:** MIT  
**Última atualização:** 28 de dezembro de 2024

## 📖 Documentação da API (Microserviços)

Para informações detalhadas sobre como usar a API, o Worker e o Cliente Inteligente, consulte o manual dedicado:
👉 **[Manual da API de Microserviços](plataforma_api/manual_api_microservicos.md)**

Lá você encontrará:
- Como subir o servidor (API + Redis + Worker).
- Como usar o `client_api.py` para processamento em lote.
- Detalhes sobre a arquitetura de microserviços.
