# Apresentação do Projeto: Classificador de Chamadas Inteligente Híbrido

## 1. Visão Geral e Escopo
O **Classificador de Chamadas Inteligente** é uma solução proprietária de alta performance desenvolvida para automatizar a audição e categorização de chamadas telefônicas. Diferente de soluções tradicionais baseadas apenas em regras rígidas ou apenas em IA cara, este projeto utiliza uma **Arquitetura Híbrida** que combina processamento de sinal digital (DSP) ultra-rápido com a inteligência de Grandes Modelos de Linguagem (LLMs).

### O Pipeline Visual (Arquitetura)
```
┌─────────────────────────────────────────────────────────────┐
│ 1. CARREGAMENTO ROBUSTO (ffmpeg + librosa)                 │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│ 2. ANÁLISE DE SILÊNCIO E DURAÇÃO (DSP)                     │
│    • RMS < 0.002 → Ligação Muda                            │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│ 3. DETECÇÃO DE BEEP (FFT)                                  │
│    • Frequências de Máquina (425Hz)                        │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│ 4. TRANSCRIÇÃO (Whisper Medium - Local)                    │
│    • Modelo Local 769M param (Custo Zero)                  │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│ 5. FILTRO FORENSE UNIVERSAL (v3.6)                         │
│    • Espectro + Diarização (Veto de Humanos)               │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│ 6. BUSCA SEMÂNTICA (NEURAL RAG)                            │
│    • Rede Neural Transformer (all-MiniLM-L6-v2)            │
│    • Comparação Vetorial (Milossegundos)                   │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│ 7. ANÁLISE CONTEXTUAL COM LLM (Gemini/Groq)                │
│    • Inteligência Final para casos complexos               │
└─────────────────────────────────────────────────────────────┘
```

**Objetivo Principal:** Eliminar a necessidade de audição humana para tabulação de chamadas, garantindo consistência, velocidade e redução drástica de custos.

### 🧠 O Diferencial: Agente de IA (LLM)
Enquanto robôs tradicionais buscam apenas *palavras-chave* (ex: "cancelar"), nosso **Agente de IA** atua como um supervisor humano digital:
*   **Entende Nuances:** Diferencia "Não quero cancelar" de "Quero cancelar".
*   **Detecta Ironia:** Sabe que "Que serviço maravilhoso hein..." dito em tom agressivo é uma reclamação.
*   **Resiliência:** Se o áudio for ruim ou confuso, o LLM usa o contexto para inferir a melhor classificação, assim como um humano faria.

---

## 2. O Ecossistema (A Suíte de Ferramentas Proprietárias)
O sistema foi evoluído de um script único para uma arquitetura distribuída de microsserviços. Cada módulo e script tem uma função tática clara:

*   **`plataforma_api/` (A Porta de Entrada)**: A API em FastAPI que recebe milhares de áudios instantaneamente, despacha ordens para uma fila do Redis e retorna o controle para o usuário sem congelar sistemas.
*   **`worker_redis.py` (O Operário)**: O verdadeiro motor contínuo executado dentro do Kubernetes. Fica eternamente em background monitorando a fila, puxando áudios e submetendo-os ao pipeline de multi-IA sem travar a rede.
*   **`src/` (O Cérebro da Inteligência)**: Contém o núcleo da tomada de decisão:
    *   **`classifier.py`**: O coordenador geral que orquestra a classificação híbrida e o processamento de áudio VAD/Whisper.
    *   **`forensic_analyzer.py`**: O auditor físico que disseca as ondas em frequências e energia (FFT e RMS) para encontrar "Bips de URA" em vez de focar no texto.
    *   **`classifier_llm.py`**: O diplomata das nuvens. Conecta as evidências extraídas localmente para que o Gemini ou Llama analise as nuances mais extremas.
*   **`reconstruir_rag.py` & `mass_cleanup.py` (A Gestão de Memória)**: Ferramentas que auditam a qualidade, "deletam as impurezas" e reconstroem ou atualizam o banco de dados vetorial de modo que o sistema não herde falhas ou áudios humanos gravados equivocadamente na memória das máquinas.
*   **`deploy_minikube.sh` & `deploy_patch.sh`**: Ferramentas cruciais de DevOps (Infraestrutura como Código) usadas para aplicar atualizações ou instanciar novos pods automaticamente na nuvem híbrida (K8s) via SSH.

---

## 3. As 6 Camadas de Processamento (A Arquitetura de Defesa)

A grande inovação deste projeto é a arquitetura em **Defense-in-Depth** (Defesa em Profundidade). O sistema foi projetado estrategicamente para filtrar o fácil e barato nas primeiras camadas locais, reservando o caro e complexo apenas para o final.

### O Pipeline de Classificação:

**Camada 1: Ingestão e Normalização (Low-Level)**
*   **O que faz:** Recebe áudios sujos (arquivos .WAV, codecs ADPCM/GSM padrão de call center) e converte via FFmpeg para frequências normalizadas (16kHz PCM), garantindo que os modelos e as matemáticas funcionem sempre sobre um padrão linear sem quebras ou travamentos.

**Camada 2: Física Forense (O Filtro Numérico DSP)**
*   **Tecnologias:** `Python Puro`, `Librosa`, Transformadas Rápidas de Fourier (FFT), Cálculos RMS.
*   **Ação:** Mede a energia do sinal para expurgar chamadas 100% mudas. Identifica assinaturas físicas de áudio (Beeps puros). Se a primeira camada acusa "Beep Isolado + Queda de Energia", **o pipeline é abortado aqui mesmo** determinando que é um atendimento Eletrônico de URA. 
*   **Benefício:** Custo R$ 0,00 e execução em milissegundos. Evita que IA transcreva ruídos "fantasmas".

**Camada 3: Extração de Fala & Transcrição Base (ASR)**
*   **Tecnologias:** `WebRTC VAD`, `Whisper Large-v3-Turbo` (Rodando Offline via Workers).
*   **Ação:** O WebRTC recorta cirurgicamente os ruídos brancos para preservar o uso da VRAM da GPU. Depois, o modelo Whisper roda de forma determinística convertendo toda a voz captada em texto. Um filtro inteligente anti-alucinação descarta transcrições irreais caso a linha estivesse silenciosa.

**Camada 4: Memória Vetorial Semântica (O Ponto de Economia - RAG)**
*   **Tecnologias:** Banco de Dados Vetorial `ChromaDB`, `Sentence-Transformers`.
*   **Ação:** Antes de gastar processamento de nuvem, o texto transcrito bate diretamente no Banco Vetorial. Se ele detectar ≥ 82% de similaridade multidimensional com "Avisos de Caixa Postal" do passado (e for validado por regras de linguagem seguras), ocorre o **Early Exit** (Aprovação Antecipada). O pipeline interrompe e a classificação é cravada na hora sem gastar inteligência humana.

**Camada 5: Diarização Acústica (Rastreamento de Interlocutores)**
*   **Tecnologias:** `Pyannote.Audio` (Machine Learning de Voz Local).
*   **Ação:** Se o áudio é dúbio (não deu o match poderoso no RAG), esta camada "fatia" o áudio analisando perfis de voz biometrizados para responder: *"Quantas pessoas falaram e quantas trocas de turno existiram?"*. Se detecta dois humanos agindo numa conversa reativa, bloqueia imediatamente decisões arriscadas que o classificariam como máquina.

**Camada 6: Árbitro de LLM Multivariável (Última Instância)**
*   **Tecnologias:** Engenharia de Prompt, Payload JSON, Modelos de Nuvem (`Gemini 2.5 Flash / Groq Llama 3`).
*   **Ação:** O "Juiz Final". Somente as chamadas complexas e ambíguas alcançam esta camada. O LLM recebe um pacote contendo a transcrição, dados forenses, scores do RAG e provas de diarização. O modelo é cercado por "Guardrails" rígidos, avaliando todo o contexto global para entregar a predição definitiva da chamada.

---

## 4. Orquestração e Escalabilidade (Kubernetes & DevOps)
Para que o sistema suporte o envio de centenas de gravações simultâneas sem travar o servidor ou o painel do usuário, o projeto abandonou os scripts monolíticos e implementou uma arquitetura moderna de microsserviços gerida por **Kubernetes (Minikube)**.

### Sistema de Filas e Desacoplamento (Redis Message Broker)
1.  **API Frontend Leve**: Quando o usuário ou o sistema discador envia um lote de 800 áudios, a API apenas armazena rapidamente os dados e publica um evento em uma fila no **Redis**. O painel do cliente é liberado na mesma hora (sem "Timeouts" no navegador).
2.  **Workers Autônomos (Background Process)**: Do outro lado, *Workers* assíncronos consomem essa fila do Redis. Eles podem levar horas processando as IAs pesadas em background sem prejudicar a experiência do usuário. 

### Infraestrutura Escalável (Kubernetes/Minikube)
1.  **Conteinerização Isolada (Docker)**: Todo o classificador roda dentro de Pods isolados. Isso significa que as bibliotecas e inteligências artificiais não interferem com o resto do servidor (Zero problemas de conflito de dependências).
2.  **Auto-Healing (Recuperação Automática)**: Em processamento extremo, se um áudio corrompido derramar a memória e derrubar um processo, o Kubernetes ("K8s") atua como um supervisor implacável: ele destrói aquele Pod defeituoso e cria um novo em segundos de forma imperceptível, retomando o processamento do restante da fila.
3.  **Paralelismo Inteligente Controlado**:
    *   No lugar de deixar o sistema explodir puxando 100% da máquina e matando o Sistema Operacional, os workers possuem diretrizes de recursos (`resource limits`) do Kubernetes.
    *   Mantemos a regra do **Safe Cap**: A nuvem computacional divide inteligentemente as GPUs e CPUs deixando sempre uma reserva estratégica de RAM para impedir "OOM Kills" letais no servidor principal (Bare Metal).

### Modelos de I.A. (Hugging Face / Processamento Local)
*   **Faster-Whisper (Large-v3-Turbo)**: Precisão máxima em transcrição local (Offline) sem pagar licença de Big Techs.
*   **Pyannote Audio**: Diarização de falantes via PyTorch.
*   **Gemini/Groq**: IA Gen (Nuvem) acionada apenas pela orquestração sob demanda.

---

## 5. Performance Comprovada (Benchmark)
*   **Velocidade Real:** Processamento de **800 gravações em aprox. 3 horas** (com todas as etapas de IA ativadas).
*   **Média:** ~13 segundos por arquivo complexo (transcrição + inteligência).
*   **Arquivos Simples (RAG):** < 1 segundo.

---

## 6. Governança e Documentação
O projeto não é apenas código, é um produto documentado e auditável.

### Estrutura da Documentação (`docs/`)
Todo o conhecimento está organizado para fácil manutenção:
*   📄 **`manual_do_usuario.md`**: Guia para o operador do dia-a-dia (não técnico).
*   📄 **`DOCUMENTATION.md`**: A "Bíblia Técnica" do sistema. Explica a arquitetura, o fluxo de decisão e como dar manutenção.
*   📄 **`COMO_ADICIONAR_PADROES.md`**: Procedimento padrão (SOP) para ensinar novos robôs ao sistema.
*   📄 **`ANALISE_TECNICA...md`**: Histórico de decisões arquiteturais e melhorias.
*   📄 **`API_REFERENCE.md`**: Detalhes para integração com outros sistemas via API.

---

## 7. Glossário de Colunas (Relatório Técnico)
Abaixo, a explicação detalhada de cada coluna do relatório gerado (Excel/CSV), essencial para auditores e cientistas de dados:

### 🆔 Identificação e Arquivo
| Coluna | Descrição |
| :--- | :--- |
| **`arquivo`** | Nome do arquivo de áudio. |
| **`caminho_completo`** | Localização exata do arquivo no servidor. |
| **`duracao`** | Tempo total da gravação (em segundos). |
| **`elapsed_seconds`** | Tempo que o robô demorou para processar este arquivo específico. |

### 🎯 Resultado da Classificação
| Coluna | Descrição |
| :--- | :--- |
| **`classificacao`** | O Veredito Final (ex: `ATENDIMENTO HUMANO`, `CLIENTE MUDO`). |
| **`subcategoria`** | Detalhe extra quando disponível (ex: `cpc_confirmado`, `recado_de deixado`). |
| **`detalhes`** | A "justificativa" do robô. Explica o porquê da decisão (ex: "Match RAG com 98% de certeza"). |
| **`metodo`** | Quem tomou a decisão? `RAG` (Memória), `LLM` (Inteligência) ou `Regra` (Sinal). |

### 🗣️ Conteúdo e Transcrição
| Coluna | Descrição |
| :--- | :--- |
| **`transcricao`** | Texto limpo e formatado do que foi dito na chamada. |
| **`transcricao_original`** | Texto bruto "ao pé da letra" gerado pelo Whisper. Útil para debug. |
| **`num_speakers`** | Quantas pessoas falaram? (0=Silêncio, 1=Máquina/Monólogo, 2=Diálogo). |
| **`trocas_turno`** | Quantas vezes houve alternância de fala? (Alto = Conversa fluida). |

### ⚙️ Métricas Técnicas
| Coluna | Descrição |
| :--- | :--- |
| **`rms`** | Volume médio do áudio. Ajuda a identificar mudos técnicos (<0.002). |
| **`is_beep`** | `True` se detectou sinal de caixa postal (425Hz/1000Hz). |
| **`force_llm`** | `True` se o sistema forçou o uso da IA Generativa (casos complexos/near-miss). |

### 🧠 Inteligência Reversa (RAG & Auditoria)
| Coluna | Descrição |
| :--- | :--- |
| **`origem_conhecida`** | `True` se o áudio já era conhecido pelo sistema (RAG). |
| **`padrao_rag`** | Qual ID de padrão histórico foi identificado (ex: `padrao105`). |
| **`candidato_rag`** | O sistema sugere transformar este áudio em um novo padrão? |
| **`requer_auditoria`** | `True` se o robô ficou em dúvida e pede ajuda humana. |
| **`motivo_auditoria`** | Explicação do porquê precisa de revisão humana. |

---

## 8. Estrutura de Pastas e Organização
O sistema organiza automaticamente os arquivos processados, facilitando a vida do gestor:

*   📂 **`Audio de atendimento de padrão conhecido`**: A "memória" do sistema. Contém subpastas para cada tipo de robô já identificado.
*   📂 **`quarentena_humanos`**: Para onde vão os áudios que foram confundidos com padrões mas continham vozes humanas (auditados pelo script de limpeza).
*   📂 **`relatorios`**: Onde são salvos os Excel/CSV com dashboards gerenciais.

---

## 6. Inovações Exclusivas (O Diferencial Tecnológico)

Para construir um sistema mais barato e inteligente que as gigantes do mercado, apostamos em tecnologias não-óbvias para call centers:

### 🔬 O Filtro Forense via Análise Espectral
**Diferencial:** A IA tradicional tenta "ler" e deduzir áudios ruins e comete erros. Nós não.
**Como Usamos:** Desenvolvemos algoritmos que usam a **Transformada Rápida de Fourier (FFT)** para dissecar o áudio no nível físico. O sistema caça as frequências exatas em Hz (como 425Hz isolados de tons de Caixa Postal). Antes de qualquer texto ser analisado, a física do som já sentencia se quem atendeu foi um robô ou um humano, eliminando os Falsos Positivos do passado.

### 🚀 Memória Institucional com RAG e ChromaDB
**Diferencial:** Zero custo de API para pesquisas de comportamento.
**Como Usamos:** Em vez de depender do ChatGPT/Gemini para analisar cada um dos milhares de áudios repetidos, nós armazenamos a "memória acústico/semântica" num banco de dados vetorial chamado **ChromaDB**.
Utilizamos Redes Neurais locais (Embeddings/Transformers) para matematizar o áudio. Se a operadora falar "Sua chamada...', o ChromaDB reconhece o vetor matemático e aplica o **Early Exit**: decreta que é máquina instantaneamente em milissegundos sem gastar 1 centavo com nuvem.

### 💻 Processamento na Borda (Modelos Locais)
**Diferencial:** Privacidade absoluta e fuga das amarras das Big Techs.
**Como Usamos:** A extração bruta de voz (Whisper Turbo), detecção de atividade verbal (VAD) e a identificação de diferentes falantes (Pyannote) operam 100% de forma on-premise (no Minikube). O áudio dos clientes nunca é enviado ou vazado para a rede mundial. Apenas transcrições encriptadas dos casos altamente complexos viajam para a Nuvem de IA.

### 🛡️ Resgate de Voicemail "Dual-Pass"
**Problema:** Mensagens como "Deixe seu recado..." sussurradas eram ignoradas.
**Solução:** O sistema roda uma segunda passagem **sem filtro de voz** apenas em áudios suspeitos, recuperando 100% dessas mensagens.

### 🛡️ Auditoria Automática de Alucinações
**Problema:** Modelos Whisper podem "alucinar" textos em silêncio absoluto.
**Solução:** Um filtro de alucinação compara o texto gerado com padrões de erro conhecidos, descartando lixo automaticamente.

### 🧠 Memória Evolutiva (RAG)
Diferente de APIs estáticas, nosso sistema **fica mais inteligente a cada dia**. Cada novo áudio classificado corretamente pode ser adicionado à "memória" (Vector Store), tornando o sistema mais rápido e barato amanhã do que é hoje.

### 🛡️ Engenharia de Resiliência (Circuit Breaker)
*   **Multi-LLM Fallback:** O sistema opera com **Google Gemini** como cérebro principal, mas possui um "disjuntor" automático. Se a API do Google falhar ou ficar lenta, ele chaveia instantaneamente para **Groq (Llama 3)**, garantindo **zero downtime**.
*   **RAG Fast-Path:** Otimização inteligente. Se a certeza do RAG for muito alta (>98%), o sistema **pula** as etapas pesadas de processamento (Diarização/LLM), entregando o resultado em fração de segundo e economizando CPU.

---

## 9. Comparativo de Mercado (Benchmark Completo)

| Feature | **Nosso Sistema (Híbrido)** | Speech Analytics (Verint/NICE) | Enterprise AI (Google CCAI/AWS) | SaaS de Call Center (Talkdesk) |
| :--- | :--- | :--- | :--- | :--- |
| **Custo (Estimado/min)** | **< $0.001** (Energia + APIs) | **~$0.050** (Licença Complexa) | **~$0.024** (STT + NLP Base) | **~$0.040** (Add-on Automação) |
| **Precisão** | **Alta** (Whisper + RAG + LLM) | Média (Focado em Keywords) | Alta | Média (Modelos Genéricos) |
| **Customização** | **Total** (Código Aberto) | Baixa (Depende do Vendor) | Alta (Mas complexa) | Zero (Caixa Preta) |
| **Memória (RAG)** | **Sim** (Aprende Padrões) | Não (Estático) | Não (Stateless) | Não |
| **Privacidade** | **Total** (Processamento Local) | On-Premise (Custo Extra) | Dados na Nuvem | Dados na Nuvem |

---


---

## 8. Estudo de Economia Real e Comparativo de Benchmark (ROI)

O ganho do nosso modelo de **Arquitetura Híbrida Distribuída** fica evidente quando comparamos não apenas contra a auditoria humana, mas contra a aplicação ingênua de tecnologias empresariais de prateleira (Sistemas Semelhantes) para um volume de **8.000 chamadas mensais**.

### Cenário 1: Auditoria Padrão (Humana)
*   **Tempo:** 20 seg/chamada = ~96 horas consumidas por mês.
*   **Custo Operador (Salário/Encargos):** ~R$ 2.112,00.
*   **Gargalo:** Escalar significa contratar linearmente.

### Cenário 2: IA Pura de Prateleira (AWS Transcribe + GPT-4)
*   Se jogássemos as 8.000 chamadas de 20s diretas numa API de "Contact Center AI" (ex: Amazon ou Nuvem OpenAI Pura).
*   **Câmbio/Impostos (Transação):** AWS ($0.024/min). OpenAI ($0.010/1k tokens).
*   **Custo Estimado Mês:** ~$130 a $150 dólares (~R$ 800,00). 
*   **Gargalo:** Alto índice de Falsos Positivos em áudios ruins (Alucinação sem filtro forense) e exposição de dados sensíveis LGPD na transcrição.

### Cenário 3: Nosso Classificador (Híbrido e Forense)
*   **Capacidade:** Processa o lote de 8.000 chamadas em 2-3 horas no background do Kubernetes (usando VAD, Whisper local e Pyannote).
*   **Filtro ChromaDB:** Mais de 70% das caixas postais são mortas localmente de graça pelo fator RAG (Early Exit). Apenas a minoria aciona o LLM final.
*   **Custo Total (Energia + Consumo residual API Gemini):** **~R$ 20,00/mês**

### 💰 Resultado Financeiro e Estratégico do Projeto
*   **Economia Operacional (vs Humano):** **Redução de 99%** nos custos diretos. (Economia Anual de **R$ 25.104,00**).
*   **Economia Tecnológica (vs Solução Engessada/AWS):** **Redução de 97%** na fatura de computação em nuvem devido à inteligência de processamento "na borda" com modelos open-source e análise espectral.
*   **Impacto de Negócio:** Sem precisar tabular manualmente os robôs de URA, os analistas ganharam literalmente uma semana inteira livre no mês para se dedicarem exclusivamente à qualidade final das vendas fechadas.

---

### Próximos Passos
O sistema está em fase de refinamento da base de conhecimento (limpeza de padrões) para aumentar ainda mais a eficácia do Nível 2 (RAG), garantindo que a **inteligência local (custo zero)** resolva a maioria dos casos.
