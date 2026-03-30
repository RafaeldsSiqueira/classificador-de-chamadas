# Documentação Técnica Unificada: Classificador de Chamadas

## 1. Fluxo de Processamento (Pipeline)

Este diagrama ilustra a árvore de decisão do sistema, desde a entrada do áudio até o veredicto final.

```mermaid
flowchart TD
    Start([Início: Arquivo de Áudio]) --> Whisper[Transcrição com VAD Leniente]
    Whisper --> HasText{Tem Texto?}
    
    %% Tratamento de áudios sem transcrição (Ruído/Silêncio/Beep isolado)
    Start -. "Seuração Mínima & Beeps" .-> HeuristicasCurtas[Validação Curta]
    HeuristicasCurtas -- "Beep -> Máquina | Silêncio -> Muda" --> Silent[Tratar Silêncio/Ruído]
    
    %% CAMADA 1: ANÁLISE SEMÂNTICA (Texto) - Rápida
    HasText -- Sim --> CheckPadrao[Verificar Padrões de Texto]
    subgraph "Camada 1: Texto (Rápida)"
        CheckPadrao -->|src/padroes_operadoras.py| IsOperator{É Padrão Operadora?}
        IsOperator -- Sim (ex: 'número inexistente') --> ClassOperator([FIM: ANÚNCIO DE OPERADORA])
        
        IsOperator -- Não --> CheckRAG[Busca Semântica RAG]
        CheckRAG -- Sim (ex: 'deixe seu recado') --> ClassMachine([FIM: ATENDIMENTO DE MÁQUINA])
    end
    
    %% CAMADA 2: ANÁLISE FORENSE (Áudio) - Profunda
    HasText -- Não (Mudo?) --> Forensic
    Silent --> Forensic
    IsOperator -- Não --> Forensic
    CheckRAG -- Não --> Forensic
    
    subgraph "Camada 2: Forense (src/forensic_analyzer.py)"
        Forensic[Análise Forense] --> Spectral[Física: Espectrograma]
        Forensic --> Diarization[Comportamento: Diarização]
        
        Spectral -->|Centroid/Rolloff| Score
        Diarization -->|Overlap/Turnos| Score
        
        Score{Score Sintético}
        Score -- "Score >= 0.0" --> RobotDefinite([FIM: ROBÔ/URA])
        Score -- "Score <= -0.7" --> HumanDefinite([FIM: HUMANO])
        
        Score -- "Zona Cinza (-0.7 a 0.0)" --> LLM[Juiz LLM (Gemini/Groq)]
    end
    
    LLM --> Decision{Veredicto LLM}
    Decision -- Humano --> ClassHuman([FIM: HUMANO (Validado)])
    Decision -- Robô --> ClassRobot([FIM: ROBÔ (Validado)])
    
    classDef operator fill:#f9f,stroke:#333,stroke-width:2px;
    classDef machine fill:#ffcccc,stroke:#333,stroke-width:2px;
    classDef human fill:#ccffcc,stroke:#333,stroke-width:2px;
    
    class ClassOperator operator;
    class ClassMachine,ClassRobot,RobotDefinite machine;
    class ClassHuman,HumanDefinite human;
```

---

## 2. Componentes Principais

### A. `src/padroes_operadoras.py` (Camada Semântica)
**Função**: Banco de dados estático de frases de operadoras ("Hard Rules").
- **Tecnologia**: Python puro (Dicionários + String Matching).
- **Relação**: Utilizado pelo orquestrador (`classifier.py`) **antes** de qualquer análise pesada. Não depende de IA nem de análise forense.
- **Objetivo**: Eficiência. Se o Whisper transcreve "número inexistente", este módulo detecta instantaneamente e encerra o fluxo, economizando tempo e custo.

### B. `src/forensic_analyzer.py` (Camada Física)
**Função**: Análise profunda do sinal de áudio e comportamento de falantes.
- **Tecnologia**: `Librosa` (Processamento de Sinal) e `Pyannote` (Diarização).
- **Relação**: Acionado apenas se a camada semântica falhar ou for inconclusiva.
- **Objetivo**: Segurança. Detecta robôs que não falam frases óbvias (ex: URAs conversacionais) através de:
    - **Física**: Robôs têm frequências vocais mais estáticas (baixo desvio padrão de centroide espectral).
    - **Comportamento**: Robôs não costumam falar simultaneamente (overlap) de forma caótica como humanos.

### D. Pré-Processamento VAD (Detector de Atividade de Voz)
**Função**: Opcional - Limpeza pré-transcrição.
- **Tecnologia**: Funcionalidade nativa `vad_filter` do *faster-whisper* (baseada no Silero VAD).
- **Status (v4.2)**: **Ativado com Leniente Tolerante** no fluxo principal (`use_vad=True`).
- **Motivo Arquitetural**: Operadoras robóticas rápidas e mal gravadas estavam sendo apagadas por VADs muito agressivos. Alteramos os parâmetros de silêncio para `min_silence_duration_ms=2000` (tolerância de 2 segundos) e `speech_pad_ms=400` (margem de segurança). 
- **Estratégia Atual**: Essa calibração oferece o equilíbrio perfeito: corta buracos gigantescos de zero absoluto da linha telefônica (poupando cálculo de GPU valioso), mas não destrói o espaçamento vocal compassado e sintético das secretárias e URAs ("Sua chamada... está sendo...").

### E. Filtro Anti-Alucinação e Resgate (Pós-Processamento)
**Função**: Limpeza de texto espúrio e categorização inteligente.
- **Tecnologia**: Dicionários de Bloqueio e Regras de Limiar (RMS / Duration / Beep).
- **Funcionamento**: 
    - O Whisper tenta ler ruídos elétricos remanescentes se não barrados. Isso gera alucinações (ex: "Graças a Deus", "Amara.org", "Legendas").
    - O sistema verifica essas anomalias. Se encontrar, zera o texto.
    - **Lógica de Resgate de Máquina Curta (v4.2)**: Se o áudio é muito curto (< 3s) e a transcrição foi zerada por alucinação ou inexistência, ele cairia para "LIGAÇÃO MUDA". Criamos uma rota de escape: **Se houver um 'Beep Eletrônico' detectado nos canais isolados, a chamada é instantaneamente convertida para 'ATENDIMENTO DE MÁQUINA'**, poupando falsos negativos de secretárias breves. Caso contrário, caindo para RMS < 0.05 puro, consolida-se Ligação Muda.

### C. `src/classifier.py` (Orquestrador)
**Função**: Cérebro que coordena todas as camadas.
- Decide quando chamar cada módulo.
- Gerencia o fluxo mostrado no diagrama acima.
- Integra a decisão final usando lógica de pesos (Score Sintético).
