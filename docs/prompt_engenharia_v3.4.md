# Prompt Técnico de Arquitetura de Software: Classificador Inteligente de Telefonia

**[INSTRUÇÃO PARA O ASSISTENTE IA]**
Assuma o papel de um Arquiteto de Software Especialista em Call Centers, Telecomunicações e Machine Learning. Estou apresentando a você a arquitetura técnica de uma plataforma SaaS corporativa, desenvolvida em microserviços, projetada para higienizar milhões de chamadas de Contact Centers lendo arquivos WAV/MP3 e classificando-os com margem de 100% de acurácia em 9 pilares (Ex: Humano, Ligação Muda, Caixa Postal). Receba este briefing e realize uma pesquisa de mercado contendo: concorrentes, potencial de venda (pricing model), dores reais dos Contact Centers que isso resolve e escalabilidade.

---

## 🏗️ 1. O Core Tech Stack
A plataforma não usa um serviço fechado, mas uma orquestração inteligente de modelos abertos e proprietários:
- **Linguagem / Infra:** Python 3.12, FastAPI, Celery, Redis e Docker. (Preparado para Deploy em Kubernetes com HPA).
- **Frontend:** Streamlit para leitura de métricas, upload e extração de Relatórios CSV de eficiência.
- **Transcrição Multilíngue (ASR):** Whisper Large-v3-Turbo da OpenAI (rodando em CTranslate2/Faster-Whisper para velocidade absurda).
- **Diarização (Turnos da Voz):** Pyannote Speaker Diarization Community-1 (Hugging Face) atuando em GPU/CPU para contagem de locutores e análise de sobreposição (overlap).
- **Decisão Final Generativa (LLM):** LLM Orchestrator alternando entre Groq (Llama 3 70B) por velocidade, e Google Gemini 2.5 Flash como juiz contextual secundário.

---

## ⚙️ 2. A Arquitetura das 7 Camadas (O Diferencial de Mercado)
Diferente de sistemas que apenas transcrevem áudios (gerando "Alucinações" em ruídos de linha), o nosso sistema afunila o áudio em uma cadeia de 7 proteções físicas e semânticas:

1. **Camada 1 (Dedução de Volume Base / Mudo):** Analisa O Root Mean Square (RMS) total do arquivo. Se a energia for infimamente baixa (RMS < 0.002), penaliza matematicamente como Ligação Muda instantaneamente, economizando 100% de processamento da IA.
2. **Camada 2 (Silero VAD - Voice Activity Detection):** Segmenta o áudio, joga fora ruídos mortos da linha telefônica e sinaliza "Cliente Mudo" (quando o cliente atende, mas há >3.0s de silêncio na linha sem voz útil).
3. **Camada 3 (Averiguação Acústica / Anti-Alucinação):** Identificação matemática de Bipes e Tons (Beep de caixa postal vs Beep de Call-Drop). Analisa a variação de tom (Pitch/F0 STD < 10) para abortar falsos-positivos na transcrição e proteger contra a "Falha de Sinal".
4. **Camada 4 (Whisper Transcriber Turbo):** O áudio remanescente e útil vira texto via rede neural.
5. **Camada 5 (Física Espectral + ZCR e RAG Knowledge):** Duas sub-rotinas operam juntas:
   - **Semântica (RAG):** Compara a transcrição usando Sentence-Transformers com +100 frases conhecidas pela Operadora. Se a Similaridade Vetorial cruzar 85%, o áudio é classificado via Cache bypassando processamento caro. 
   - **Física de Sussurro (ZCR):** Extraímos o `Zero Crossing Rate`. Se for um áudio suspeito `< 5s` com Pitch "enlatado/robótico", mas o ZCR for instável (`STD > 0.05`), a camada prova criminalmente que o som vem de "Atrito Fricativo Humano" (Sopros, Sussurros, Linha Ruidosa), suspendendo uma classificação falsa de MÁQUINA.
6. **Camada 6 (Diarização Híbrida Inteligente):** Confirmação Matemática. URAs gravadas falam por 40 segundos sozinhas (1 Locutor). Se houver 1 Locutor longo, o Pyannote acusa "Atendimento Robótico". Porém, injetou-se um "Smart Veto": se o RAG identificou expressões do lado de lá (ex: "Alô?!"), a regra estuda o overlap.
7. **Camada 7 (LLM / Generativo Final):** Se o áudio é inédito e ambíguo, ele sobe em Dossiê (Transcrição + Número de Falantes + Duração + RMS) via API para Llama/Gemini. A IA opera com instruções "Anti-TTS", ciente de que frases gramaticalmente perfeitas proferidas integralmente em 3.0s são biologicamente inviáveis em telefonemas reais, classificando URAs humanizadas de atrizes falsas em menos de um milissegundo.

---

### [PERGUNTA PÓS-BRIEFING]
Com base nessa arquitetura descrita acima, construa a sua resposta de market share focando em valor monetizado e dores resolvidas operacionais:
1. Como isso supera discadores tradicionais equipados com AMD (Answering Machine Detection)?
2. Como se formaria um modelo de precificação rentável de SaaS para esta ferramenta num nicho de Cobranças B2B ou Call Centers Tier 1?
