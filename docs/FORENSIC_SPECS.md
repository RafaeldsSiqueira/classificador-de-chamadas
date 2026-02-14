# Especificação Técnica: Módulo Forense de Análise de Áudio 🕵️‍♂️

**Versão:** 1.0
**Data:** 14/02/2026
**Autor:** Antigravity (Google Deepmind)

## 1. Visão Geral
O Módulo Forense tem como objetivo distinguir com alta precisão chamadas atendidas por **Humanos** de chamadas atendidas por **Robôs (URAs/Caixas Postais)**, superando as limitações da detecção baseada apenas em contagem de falantes ou detecção de silêncio.

## 2. Arquitetura em 6 Camadas
O sistema utiliza uma abordagem de "Score Sintético" acumulativo, onde múltiplas evidências são somadas para formar um veredicto. Nenhuma métrica isolada tem poder de veto absoluto.

| Camada | Tecnologia | Descrição | Evidência Robô (+) | Evidência Humano (-) |
| :--- | :--- | :--- | :--- | :--- |
| **1. Física** | `Librosa` | Análise Espectral (Rolloff, Flatness, Centroid) | Codec telefônico, ruído plano | Voz rica, dinâmica |
| **2. Comportamento** | `Pyannote Community-1` | Diarização e Sobreposição (Overlap) | Turnos perfeitos (<0.5%) | Interrupções naturais (>3%) |
| **3. Contagem** | `Pyannote Community-1` | Número de Falantes Únicos | 0 ou 1 | 2 ou mais |
| **4. Semântica** | `Whisper v3` | Transcrição de Texto | "Menu", "Tecle", "Opção" | "Alô", "Quem fala?" |
| **5. Fusão** | Algoritmo | Combinação de Probabilidades | Score > 0.4 | Score < -0.2 |
| **6. Tira-Teima** | `LLM` | IA Generativa (Gemini/Groq) | Classificação Contextual | Classificação Contextual |

## 3. Componentes do Sistema

### 3.1 `src/forensic_analyzer.py`
Módulo central que orquestra a análise.
- **Função Principal:** `compute_forensic_score(...)`
- **Responsabilidade:** Receber métricas de todos os sensores, calcular o score final e decidir se aciona o LLM (Zona Cinza).

### 3.2 `src/diarization.py`
Wrapper robusto sobre o `pyannote.audio`.
- **Funcionalidades:**
    - **Hardening:** Verifica duração do áudio antes de processar. Ignora arquivos < 10s.
    - **Auto-Healing (ADPCM):** Detecta falhas de leitura ("seek error") em arquivos comprimidos e converte automaticamente para PCM WAV usando `ffmpeg` em tempo de execução.
    - **Overlap Inteligente:** Calcula taxa de sobreposição baseada no tempo de fala efetivo, não na duração total.

### 3.3 `scripts/limpar_padroes_humanos.py`
Script de execução em lote.
- **Funcionalidades:**
    - Processamento de pastas recursivo.
    - Integração com `ForensicAnalyzer`.
    - **Quarentena de Erros:** Move arquivos corrompidos irrecuperáveis para `quarentena_erros`.
    - **Salvamento Parcial:** Salva CSV a cada 10 arquivos.

## 4. Configuração e Dependências

### Variáveis de Ambiente (.env)
- `GEMINI_API_KEY`: Para o modelo principal (Google Gemini Flash).
- `GROQ_API_KEY`: Para o modelo de fallback/sticky (Llama 3 via Groq).
- `HF_TOKEN`: Token HuggingFace (Opcional, mas recomendado para evitar rate limits no download de modelos).
- `PYANNOTE_MODEL`: `pyannote/speaker-diarization-3.1` (Padrão) ou `community`.

### Dependências Críticas
- `pyannote.audio >= 3.1`
- `librosa`
- `faster-whisper`
- `ffmpeg` (Sistema Operacional)

## 5. Fluxo de Decisão (Score System)

O score varia tipicamente de -1.0 (Humano Puro) a +1.0 (Robô Puro).

- **Score ≤ -0.2**: Classificado como **HUMANO**.
- **Score ≥ 0.4**: Classificado como **ROBÔ**.
- **Entre -0.2 e 0.4**: Zona de Incerteza -> Aciona **LLM Forense**.

## 6. Recuperação de Falhas (Resumo)
1. **Arquivo Curto (<10s):** Ignorado (Warning).
2. **Arquivo ADPCM:** Auto-convertido via ffmpeg e reprocessado.
3. **Arquivo Corrompido (0kb/Header Inválido):** Movido para `quarentena_erros`.
