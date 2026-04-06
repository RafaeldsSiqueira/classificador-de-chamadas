# Documentacao Tecnica Unificada: Classificador de Chamadas (v4.2 Final)

## 1. Fluxo de Processamento (Pipeline)

Este diagrama ilustra a arvore de decisao do sistema, desde a entrada do audio ate o veredicto final.

```mermaid
flowchart TD
    Start([Inicio: Arquivo de Audio]) --> Whisper[Transcricao com VAD Leniente]
    Whisper --> HasText{Tem Texto?}

    %% Tratamento de audios sem transcricao (Ruido/Silencio/Beep isolado)
    Start -. "Duracao Minima & Beeps" .-> HeuristicasCurtas[Validacao Curta]
    HeuristicasCurtas -- "Beep -> Maquina | Silencio -> Muda" --> Silent[Tratar Silencio/Ruido]

    %% CAMADA 1: ANALISE SEMANTICA (Texto) - Rapida
    HasText -- Sim --> CheckPadrao[Verificar Padroes de Texto]
    subgraph "Camada 1: Texto (Rapida)"
        CheckPadrao -->|src/padroes_operadoras.py| IsOperator{E Padrao Operadora?}
        IsOperator -- "Sim (ex: numero inexistente)" --> ClassOperator([FIM: ANUNCIO DE OPERADORA])

        IsOperator -- Nao --> CheckRAG[Busca Semantica RAG - ChromaDB]
        CheckRAG -- "Sim (ex: deixe seu recado)" --> ClassMachine([FIM: ATENDIMENTO DE MAQUINA])
    end

    %% CAMADA 2: ANALISE FORENSE (Audio) - Profunda
    HasText -- "Nao (Mudo?)" --> Forensic
    Silent --> Forensic
    IsOperator -- Nao --> Forensic
    CheckRAG -- Nao --> Forensic

    subgraph "Camada 2: Forense (src/forensic_analyzer.py)"
        Forensic[Analise Forense] --> Spectral[Fisica: Espectrograma]
        Forensic --> Diarization[Comportamento: Diarizacao]

        Spectral -->|Centroid/Rolloff| Score
        Diarization -->|Overlap/Turnos| Score

        Score{Score Sintetico}
        Score -- "Score >= 0.0" --> RobotDefinite([FIM: ROBO/URA])
        Score -- "Score <= -0.7" --> HumanDefinite([FIM: HUMANO])

        Score -- "Zona Cinza (-0.7 a 0.0)" --> LLM[Juiz LLM - Gemini/Groq]
    end

    %% CAMADA 3: VETO ESPECTRAL POS-LLM (v4.2)
    LLM --> PostVeto{Veto Espectral Pos-LLM}
    PostVeto -- "Prob Maquina >= 0.30" --> PostFixedMachine([FIM: ROBO - Corrigido])
    PostVeto -- "Baixa Prob Maquina" --> Decision{Veredicto LLM}

    Decision -- Humano --> ClassHuman([FIM: HUMANO - Validado])
    Decision -- Robo --> ClassRobot([FIM: ROBO - Validado])

    classDef operator fill:#f9f,stroke:#333,stroke-width:2px;
    classDef machine fill:#ffcccc,stroke:#333,stroke-width:2px;
    classDef human fill:#ccffcc,stroke:#333,stroke-width:2px;

    class ClassOperator operator;
    class ClassMachine,ClassRobot,RobotDefinite,PostFixedMachine machine;
    class ClassHuman,HumanDefinite human;
```

---

## 2. Componentes Principais

Os componentes estao listados na ordem em que sao acionados durante o pipeline de classificacao.

### A. `src/classifier.py` (Orquestrador Central)

**Funcao**: Cerebro que coordena todas as camadas de classificacao.
- Responsavel pela logica de roteamento: decide quando acionar cada modulo.
- Executa as heuristicas rapidas (duracao, beep, RMS) antes de qualquer IA.
- Integra a decisao final usando a logica de pesos do Score Sintetico.
- Sequencia de execucao:
    1. Heuristicas Rapidas (duracao, beep, RMS)
    2. Padroes Operadora
    3. RAG ChromaDB
    4. Analise Forense (se necessario)
    5. LLM + Veto Espectral (se Zona Cinza)

### B. `src/padroes_operadoras.py` (Camada Semantica)

**Funcao**: Banco de dados estatico de frases de operadoras ("Hard Rules").
- **Tecnologia**: Python puro (Dicionarios + String Matching).
- **Relacao**: Executado antes de qualquer analise pesada. Nao depende de IA nem GPU.
- **Objetivo**: Eficiencia. Se o Whisper transcreve "numero inexistente", este modulo detecta instantaneamente e encerra o fluxo, economizando tempo e custo de GPU.

### C. `src/rag_builder.py` / `src/rag_search.py` (Busca Vetorial ChromaDB)

**Funcao**: Memoria de Longo Prazo baseada em embeddings para reconhecimento semantico de padroes.
- **Tecnologia**: `chromadb` (Banco Vetorial Persistente) com modelo `all-MiniLM-L6-v2` (384 dimensoes).
- **Algoritmo**: HNSW (Hierarchical Navigable Small World) — latencia < 50ms por busca.
- **Threshold de Match**: 0.85 (cosine similarity). Abaixo disso, encaminha para analise forense/LLM.
- **Fallback**: `data/vector_store.json` (JSON legado), carregado automaticamente se ChromaDB nao existir.
- **Vantagem (v4.2)**: Encontra padroes mesmo com pequenas variacoes de transcricao do Whisper, sem centenas de Regex manuais.

### D. `src/forensic_analyzer.py` (Camada Fisica — Espectrograma)

**Funcao**: Analise profunda do sinal de audio para extrair "impressoes digitais" acusticas.
- **Tecnologia**: `Librosa` (Processamento de Sinal).
- **Metricas extraidas**: Centroide Espectral, Spectral Rolloff, Spectral Flatness, ZCR.
- **Relacao**: Acionado apenas se a camada semantica (RAG) for inconclusiva.
- **Logica**:
    - **Robo**: frequencias vocais estaticas (baixo desvio padrao de centroide espectral).
    - **Humano**: espectro rico e dinamico, tipico de voz humana com variacao tonal.

### E. `src/diarization.py` (Camada Comportamental — Diarizacao)

**Funcao**: Identificacao de quantos falantes estao presentes e como eles interagem.
- **Tecnologia**: `pyannote.audio 3.3.1` (fixado nesta versao para compatibilidade com Docker slim).
- **Metricas produzidas**:
    - `num_speakers`: Numero de locutores detectados. Robos tendem a 0 ou 1.
    - `overlap_ratio`: Proporcao de vozes sobrepostas. Humanos tem sobreposicao caótica (> 3%).
    - `turns`: Numero de trocas de turno. Alternancia compassada indica robo.
- **Hardening**: Ignora audios < 10s. Auto-converte ADPCM corrompido via `ffmpeg` em runtime.

### F. `src/classifier_llm.py` (Orquestrador LLM e Veto Espectral)

**Funcao**: Modulo responsavel pela camada de inteligencia artificial generativa e decisao final.
- **Tecnologia**: Google Gemini Flash (principal) com fallback automatico para Groq/Llama.
- **Entrada**: Transcricao do Whisper + Score Sintetico do Forense + metricas de diarizacao.
- **Saida**: Veredicto com justificativa textual + nivel de confianca.
- **Veto Espectral Pos-LLM (v4.2)**: Se o LLM classificar como HUMANO mas `spectral_machine_prob >= 0.30`, o veredicto e automaticamente corrigido para MAQUINA. Protege contra alucinacoes do LLM em audios de robos com voz sintetica muito rica.

### G. VAD — Pre-Processamento (Detector de Atividade de Voz)

**Funcao**: Limpeza pre-transcricao para remover silencio absoluto sem destruir pausas de URA.
- **Tecnologia**: `vad_filter` nativo do *faster-whisper* (baseado no Silero VAD).
- **Status (v4.2)**: `use_vad=True` com parametros lenientes:
    - `min_silence_duration_ms=2000` (tolerancia de 2 segundos entre segmentos)
    - `speech_pad_ms=400` (margem de seguranca nas bordas de cada segmento)
- **Motivo Arquitetural**: URAs robóticas falam pausadamente ("Sua chamada... esta sendo..."). Um VAD agressivo cortava essas pausas e destruia a transcricao, gerando falsos negativos.

### H. Filtro Anti-Alucinacao e Resgate (Pos-Processamento Whisper)

**Funcao**: Limpeza de texto espurio e categorizacao inteligente de audios ambiguos.
- **Tecnologia**: Dicionarios de Bloqueio e Regras de Limiar (RMS / Duration / Beep).
- **Funcionamento**:
    - O Whisper gera alucinacoes em ruidos eletricos (ex: "Gracas a Deus", "Amara.org"). O sistema detecta e zera o texto.
    - **Resgate de Maquina Curta (v4.2)**: Se o audio tem < 3s, a transcricao foi zerada, e existir um **Beep Eletronico** detectado nos canais, a chamada e convertida para **ATENDIMENTO DE MAQUINA** em vez de "LIGACAO MUDA".
    - **Veto Espectral (v4.2)**: Descrito no componente F (`classifier_llm.py`).

---

## 3. Pontos de Atencao (Producao)

> [!WARNING]
> O `src/` da raiz e `plataforma_api/gpu_worker/src/` sao **copias espelhadas**. O `deploy_minikube.sh` sincroniza automaticamente via `rsync`, mas edicoes manuais devem ser feitas **sempre no `src/` da raiz**.

> [!NOTE]
> O ChromaDB fica em `data/chroma_db/` — este diretorio **nao vai para o git**. Em uma nova VM, e obrigatorio executar `python3 scripts/migrar_rag_para_chroma.py` para reconstruir o banco vetorial.

> [!TIP]
> Para reiniciar o worker apos mudancas no RAG:
> ```bash
> kubectl rollout restart deployment/classificador-worker -n classificador
> ```

