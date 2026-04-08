# Especificação Técnica: Módulo Forense de Análise de Áudio (v4.5) 🕵️‍♂️

**Versão:** 4.5 (Produção)
**Data:** 08/04/2026
**Autor:** Antigravity (Google Deepmind)

> 📄 **Nota técnica detalhada das mudanças v4.5:** [`TECHNICAL_NOTE_FORENSIC_BARRIERS_v4.5.md`](./TECHNICAL_NOTE_FORENSIC_BARRIERS_v4.5.md)

## 1. Visão Geral
O Módulo Forense (agora **Universal**) atua como a primeira linha de defesa para qualquer áudio acima de 10 segundos. Seu objetivo é **VETAR** classificações automáticas de robô caso detecte características humanas inegáveis (ex: diálogo, interrupções, espectro rico), garantindo que o RAG ou regras simples não descartem leads valiosos.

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

### 3.3 `scripts/limpar_padroes_humanos.py` & `mass_cleanup.py`
Scripts de execução em lote.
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

## 5. Fluxo de Decisão e Veto (v3.7 - Smart Veto)

A lógica prioriza a detecção humana, com mecanismos de segurança contra falsos negativos em robôs:

1.  **Pré-Análise:** Todo áudio > 10s passa pelo Forense *antes* do RAG.
2.  **Mecanismo de Veto (Forensic Veto e Double-Check):**
    - **Early Beep (v4.2):** Se um tom 100% puro for detectado nos primeiros 1.5s, o score forense ignora o resto e aplica logo de cara o **VETO SINTÉTICO ABSOLUTO (+1.0)**.
    - Se **Score ≤ -0.15**: O sistema aciona o **VETO FORENSE** (Humano).
    - **Smart Veto Cancellation (Novo):**
        - Se o áudio tem características espectrais de Robô ("Baixa Variância Tonal"), o sistema tentaria vetar.
        - **PORÉM**, se forem detectadas **Keywords Humanas** ("quem fala", "alô", "quitar", "cpf"), esse veto espectral é **CANCELADO**.
        - Isso impede que humanos gravados com baixa qualidade (codec ruim) sejam classificados como robôs.
    - **Efeito do Veto Ativo:**
        - Ignora Match do RAG.
        - Força envio para LLM com alerta "SUSPEITA DE HUMANO".

3.  **LLM com Dossiê:** O LLM recebe a transcrição + dados forenses + aviso de veto para decisão final.

4.  **Segurança Pós-LLM e Dupla Checagem (v4.2):**
    - Se o sistema ou o LLM retornarem "HUMANO":
    - O sistema SEMPRE realiza um "Double-Check" Espectral (independente do tamanho do áudio).
    - Se um `has_early_beep` for verdadeiro, ou se `spectral_machine_prob >= 0.30`, o veredicto humano é explicitamente **ANULADO** e corrigido para **ATENDIMENTO_MAQUINA**.
    - Isso protege contra alucinações de modelos de linguagem e RAGs fáceis em URAs avançadas.

### Scores de Referência (v4.5 — atualizados):
- **Score ≤ -0.15**: HUMANO (Gatilho de Veto Humano).
- **Score +0.05 a +0.35**: SUSPEITA DE MÁQUINA — Veto Combinado/Físico pós-LLM ativado.
- **Score ≥ +0.35**: ROBÔ (Veto Forte — bypass LLM).
- **Entre -0.15 e +0.05**: Zona Neutra — decisão via LLM com dossiê forense completo.

## 6. Otimizações de Performance (v3.7)
1. **FFmpeg Pipes:** Conversão de áudio via memória (stdout), eliminando I/O de disco para arquivos ADPCM.
2. **Robustez:** Proteção contra transcrições nulas.
3. **Thresholds:** `centroid_std` ajustado para **350** (era 250) para detectar TTS neurais modernos.

## 6. Recuperação de Falhas (Resumo)
1. **Arquivo Curto (<10s):** Ignorado (Warning).
2. **Arquivo ADPCM:** Auto-convertido via ffmpeg e reprocessado.
3. **Arquivo Corrompido (0kb/Header Inválido):** Movido para `quarentena_erros`.
