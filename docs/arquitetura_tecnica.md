# Documentação Técnica Unificada: Classificador de Chamadas

## 1. Fluxo de Processamento (Pipeline)

Este diagrama ilustra a árvore de decisão do sistema, desde a entrada do áudio até o veredicto final.

```mermaid
flowchart TD
    Start([Início: Arquivo de Áudio]) --> VAD{Tem Voz? (WebRTCVAD)}
    
    VAD -- Não (Silêncio Puro) --> Silent[Tratar Silêncio/Ruído]
    VAD -- Sim --> Whisper[Transcrição (Whisper)]
    Whisper --> HasText{Tem Texto?}
    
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

### D. `webrtcvad` (Pré-Processamento)
**Função**: Detector de Atividade de Voz (VAD - Voice Activity Detection).
- **Tecnologia**: `webrtcvad-wheels` (Versão moderna do VAD do Google WebRTC).
- **Posição**: atua **antes** do Whisper (`src/classifier.py` -> `transcribe`).
- **Objetivo**: Filtro de Eficiência.
    1.  Analisa millissegundos do áudio para saber se existe voz humana ou apenas ruído/silêncio.
    2.  Ajuda a decidir se vale a pena transcrever ou se deve tratar como "Ligação Muda" logo de início.
    3.  Evita que o Whisper alucine tentando transcrever ruído de ventilador ou estática (gerando textos como "Obrigado por assistir").

### E. Filtro Anti-Alucinação (Pós-Processamento)
**Função**: Limpeza de texto espúrio gerado pelo Whisper em silêncio.
- **Tecnologia**: Dicionário de Bloqueio (`self.hallucinations` em `src/classifier.py`).
- **Origem**: Implementado para resolver o problema de "Ligação Muda" que gerava textos aleatórios.
- **Funcionamento**: 
    - Mesmo com VAD, o Whisper às vezes tenta "adivinhar" palavras em ruídos baixos.
    - O sistema verifica se o texto gerado contém frases proibidas (ex: "Amara.org", "Se inscreva no canal", "Obrigado").
    - Se encontrar, descarta o texto e classifica como **LIGAÇÃO MUDA**, garantindo zero falsos positivos.

### C. `src/classifier.py` (Orquestrador)
**Função**: Cérebro que coordena todas as camadas.
- Decide quando chamar cada módulo.
- Gerencia o fluxo mostrado no diagrama acima.
- Integra a decisão final usando lógica de pesos (Score Sintético).
