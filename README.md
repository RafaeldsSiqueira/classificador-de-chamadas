# 🎯 Classificador de Chamadas v4.2 (Plataforma Web & API)

Sistema inteligente de roteamento e auditoria automática de chamadas telefônicas usando **Whisper Large-v3-Turbo**, **RAG semântico** e **Agentes LLM** (Google Gemini 2.5 Flash / Groq).

[![Python](https://img.shields.io/badge/Python-3.12+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-API_REST-009688.svg)](https://fastapi.tiangolo.com)
[![Streamlit](https://img.shields.io/badge/Streamlit-Web_Panel-FF4B4B.svg)](https://streamlit.io)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## ✨ Novidades v4.2 (Abril 2026)

🧠 **ChromaDB Nativo** - Banco vetorial persistente substitui o JSON legado (10x mais robusto e preciso)
🛡️ **Guilhotina Temporal** - Áudios >= 15s com < 2 palavras transcritas são classificados como MÁQUINA automaticamente
🚨 **Dupla Checagem Forense** - Toda transcrição avaliada como HUMANA passa por uma auditagem rígida e pode sofrer VETO MÁQUINA.
🔊 **Beep Pré-Atendimento (Early Beep)** - Captura de tons sintéticos isolados nos primeiros 1.5s bloqueando falsos-positivos humanos.
⚖️ **Veto Forense Absoluto** - Score Forense tem poder de veto sobre a transcrição em casos ambíguos
⚡ **Nivelamento de Embeddings** - Dimensões padronizadas para 384 (MiniLM-L6-v2), eliminando Shape Mismatch
🔧 **Smart RAG Guard** - Try/Except protege o worker contra falhas de dimensão do banco vetorial
📦 **Dependências Explícitas** - `chromadb>=1.0.0` e `pandas`, `openpyxl` oficializados no requirements
🎛️ **Painel de Gestão RAG** - Nova interface no Streamlit com Busca Sandbox e afinamento de Threshold visual
📈 **Monitoramento LRU Cache** - Métricas de Cache Hits, Misses, Taxa de Acerto e TTL exibidos em tempo real para auditoria de economia de GPU/CPU
📑 **Relatório Excel Avançado** - Suporte completo à exportação via `generate_report.py` no Backend do Kubernetes

### Novidades v4.1 (Março 2026):

🌐 **Painel de Operação Web** - Streamlit completo com upload drag-and-drop e Player Visual
🔌 **API REST Assíncrona** - Endpoints FastAPI para disparo de triagem via CRM (`/v1/classify`)
🧠 **Gestão Visual do Conhecimento (RAG)** - Injeção e purgação de áudios em quarentena com 1 clique
⚡ **Triagem Síncrona** - Rota para URAs de Tempo Real (`/v1/audio/triage`) respondendo em 2s
📊 **Relatório Dinâmico de IA** - Baixe o Excel massivo e Markdown interpretativo direto do Dashboard

### Novidades v3.3 / v3.4 (Fevereiro 2026):

⚡ **Processamento Paralelo** - N-1 workers automáticos (Rule of 70%)  
🧠 **RAG Turbo Mode** - Pula diarização se confiança > 60% (2x mais rápido)  
� **RAG Near-Miss (Double Check)** - Se confiança baixa (45-60%), LLM revalida para evitar erro.  
�🚀 **Fork Otimizado** - Inicialização rápida em Linux  
🔄 **Dual Reports** - Relatórios Técnicos e Executivos (QA) separados  
📊 **Performance 6-8x** - 5 horas -> ~1.5 horas (Estimado)

### Novidades v3.4 (Março 2026):
🔔 **Detecção de Tipo de Beep** - Distingue automaticamente beep de **toque** (ring) vs. beep de **caixa postal** usando duração do áudio  
🤐 **Prioridade de Mute Refinada** - "Ligação Muda" e "Cliente Mudo" agora têm prioridade sobre a regra de Beep, evitando classificação incorreta como máquina  
📏 **Limiares de RMS/Silêncio** - "Cliente Mudo" exige RMS > 0.005 e silêncio > 3s para classificação correta  
🧠 **LLM para Casos Ambíguos** - Beep de toque sem fala é delegado ao LLM + Forense apenas quando RMS não é conclusivo  
📋 **Campos de Auditoria** - `rms`, `silence_duration` e `beep_type` salvos no resultado para rastreabilidade  
🧪 **Testes Unitários** - Suite de 6 cenários cobrindo todos os casos de beep/mute em `tests/test_beep_mute_logic.py`
🌊 **Heurística de ZCR (Zero-Crossing Rate)** - Extração matemática para diferenciar o atrito caótico de sussurros humanos/fricativas da calmaria estabilizada de URAs, absolvendo áudios super curtos com extrema precisão na Análise Forense.

### Destaques v3.2:
🚀 **Whisper Large-v3-Turbo** - 5.8x mais rápido que Medium, qualidade superior  
🎯 **Filtros de Alucinação** - 100% de acurácia em "ligação muda" (91/91)  
📻 **Detecção de Beep Isolado** - Identifica tons sem fala (corrige 10% dos erros)  
🧪 **Validação Científica** - Framework completo com ground truth  
⚡ **Normalização Inteligente** - Remove pontuação e espaços para matching robusto  

### 🎯 Resultados Comprovados (Validação com 91 arquivos):
- **Ligação Muda**: 100% de acurácia (23% → 67% → 100%)
- **Filtros**: 100% das alucinações do large-v3-turbo eliminadas
- **Beep Detection**: Identifica corretamente chamadas apenas com tom
- **Diarização (Novo)**: Identifica número de falantes (Agente vs Máquina) 🗣️
- **Relatórios Executivos**: Geração automática de Gráficos e CSV refinado 📊
- **Organização de Arquivos**: Separa áudios em pastas (Humano/Máquina/Mudo) automaticamente 📂
  

---

## 🎯 O que ele faz?

Classifica automaticamente gravações de chamadas em **6 categorias**:

| Categoria | Descrição | Exemplo |
|-----------|-----------|---------|
| 🙋 **Humano** | Pessoa real atendeu | "Alô, bom dia!" |
| 🤖 **Atendimento de Máquina** | Secretária eletrônica, URA | "Deixe seu recado após o sinal" |
| 📵 **Ligação Muda** | Sem áudio ou falha | Silêncio total, RMS < 0.002 |
| 🤐 **Cliente Mudo** | Cliente não fala | Áudio de fundo mas sem fala |
| 📢 **Anúncio de Operadora** | Mensagens da operadora | "Número inexistente" |
| ✅ **Atendimento de Padrão Conhecido** | Match com RAG | Padrões já aprendidos |

**Novas Métricas (v3.3):**
- **Falantes**: Identifica quantos participan da chamada.
- **Turnos**: Conta as trocas de turno (quem fala).
- **Auditabilidade**: Salva transcrição bruta (`transcricao_original`).

---

## 🧠 Como funciona?

```
┌─────────────┐
│ Áudio WAV   │
└──────┬──────┘
       │
       ▼
┌─────────────────┐     ┌──────────────────┐
│ Whisper Turbo   │────▶│ Transcrição      │
│ (Large-v3)      │     │ "sua ligação..." │
└────────┬────────┘     └──────────────────┘
       │
       ▼
┌─────────────────┐
│ RAG Search      │
│ (Cache Local)   │
└────────┬────────┘
       │  (Vetorização Semântica)
       ├────▶ Confiança (SCORE) > 63%? ────▶ ✅ Padrão Conhecido (PULA DIARIZAÇÃO)
       │      (Perdoa até 37% de erros       (Economia máxima de tempo e CPU)
       │       de transcrição do Whisper)
       │
       │ (Não bateu o RAG)
       ▼
┌─────────────────┐     ┌──────────────────┐
│ Diarização      │────▶│ Contagem Falantes│
│ (Pyannote Com-1)│     │ 1 = Máq / 2 = Hum│
└────────┬────────┘     └──────────────────┘
       │
       ▼
┌─────────────────┐     ┌──────────────────┐
│ Google Gemini   │────▶│ Classificação    │
│ 2.5/Groq (Llama)│     │ Final            │
└─────────────────┘     └──────────────────┘
```

### 🔬 Lentes de Foco (Avanços em Casos Críticos)

Para lidarmos com Falsos Positivos de altíssima complexidade (URAs que usam vozes humanas de atrizes de estúdio dizendo frases curtas), o motor foi cirurgicamente melhorado nas seguintes camadas vitais:

**1. Melhoria na Física (Camada 5 - Espectral e ZCR):**
Áudios de URA muito curtos (< 10s) não dão margem para Diarização de Falantes, portanto a "Verificação Espectral Curta" entra em campo avaliando apenas o Pitch (Tom). O risco era punir "Humanos Sussurrando ou Falando Baixo" na linha como se fossem máquina pela baixeza e monotonia do tom. **A Solução:** Implementamos a extração matemática do **ZCR (Zero Crossing Rate)**. O ZCR escuta a "Instabilidade" do ar. Se o sistema notar que o aúdio parece uma máquina, mas o atrito vocal do ZCR for altamente errático (STD > 0.05), ele saca que é um Humano raspando cordas vocais fricativas (sussurro/ruído) e absolve o Score aplicando um benefício da dúvida à Gravação.

**2. Melhoria na Semântica (Camada 7 - LLM Anti-TTS):**
URAs que rodam mensagens perfeitamente idênticas a uma pessoa, como _"se você está aqui, senhor, aguarde."_ costumavam hackear o LLM, que aprovava a frase considerando-a super orgânica. **A Solução:** Injetamos um ceticismo temporal no modelo Cognitivo. O LLM agora carrega um forte alerta cravado: _"Frases complexas, cortadas ou bem articuladas em menos de 5 segundos SÃO típicos recortes de URA/TTS. Humanos raramente desenrolam o idioma rápido assim no primeiro segundo da ligação."_ Com isso, URAs curtas geniais são imediatamente bloqueadas como **ATENDIMENTO_MÁQUINA**.

## 🏭 Processamento em Lote (Produção)

### ⚡ Novo: Processamento Paralelo Automático (v3.3)

O sistema agora usa **TODOS os núcleos da CPU** alocando N-1 Workers automaticamente, processando múltiplos áudios em paralelo de forma transparente.

### 3. Executando o Classificador 

O método recomendado agora é usar o **Painel Web (Streamlit)** para subir arquivos ou usar a integração de **API REST**.

**Para operar manualmente no Terminal (Avançado):**
```bash
# Processar uma pasta inteira (Python detecta workers automaticamente)
python3 main.py --pasta "/caminho/para/audios" --organize
```

**Performance Real:**
- 28 arquivos processados em **295 segundos** (4 workers)
- Média: **10.5s por arquivo** (vs ~40-60s sequencial)
- Speedup: **4-6x mais rápido**
- Sistema permanece responsivo (usa N-1 núcleos)

### 4. Triagem Rápida via API (Novo na v4.1)

Para integração com discadores PABX que precisam de resposta em tempo real, use a rota síncrona de triagem:

```bash
curl -X POST "http://localhost:8000/v1/audio/triage" \
  -H "X-API-Key: sua-chave-aqui" \
  -F "file=@/caminho/do/audio.wav"
```

**Retorno imediato (2-15s):**
```json
{
  "status": "success",
  "id": "e4b2d1c9...",
  "arquivo": "audio.wav",
  "resultado": "ROBÔ/URA",
  "score": 1.7,
  "transcricao": "se você está aqui...",
  "motivo": "VETO: Variância Tonal Extremamente Baixa..."
}
```

**💡 Casos de Uso Estratégicos:**
1. **Integração com Asterisk/FreePBX:** O discador liga para o cliente. Assim que atende, grava 4 segundos de áudio e envia para a API. Se retornar `HUMANO`, a chamada é transferida para a fila de telemarketing. Se retornar `ROBÔ`, o discador desliga e higieniza o mailing, poupando tempo humano.
2. **Higienização de Mailing On-the-Fly:** Enviar rajadas de áudios curtos para limpar bases de "caixa postal" antes de subir campanhas ativas.
3. **Auditoria de Qualidade em Linha:** Confirmar se o "Alô" gravado pelo sistema bate com o que o operador relatou em tempo real.

### 5. Documentação Interativa da API e Sandbox (Swagger UI)

A API fornece uma interface web inteligente (Swagger UI) construída sobre o FastAPI. Lá você pode ler a documentação técnica oficial de cada rota e **testar requisições diretamente do seu navegador** clicando no botão "Try it Out", sem precisar de terminal ou programas como Postman.

Nessa tela você encontra inclusive os métodos de administração interna (`/v1/admin/rag/*`) que alimentam a Gestão de Conhecimento e as lógicas de Cache.

Para abrir esta documentação, bastar acessar a raiz da API com o sufixo `/docs`:
👉 `http://localhost:8000/docs` (ou use o IP correspondente fornecido na instalação do Kubernetes)


## 🚀 Opções de Deploy e Instalação

Escolha a forma que melhor se adapta à sua infraestrutura:

### 🥉 Nível 1: Instalação Manual (Desenvolvimento / Debug)
Ideal para desenvolvedores que querem rodar scripts diretamente no terminal Python.
1.  `python3 -m venv venv && source venv/bin/activate`
2.  `pip install -r requirements.txt`
3.  `cp .env.example .env` (preencha suas chaves)
4.  Execute: `python src/classifier_llm.py --input amostras/`

### 🥈 Nível 2: Docker Compose (Servidor Único / Produção Simples)
**Recomendado para VPS ou Servidor Dedicado.** Isola o sistema e gerencia dependências (Redis, API, Worker, Frontend) sozinho.
1.  `cd plataforma_api`
2.  `docker-compose up --build -d`
3.  Acesse: `http://localhost:8501` (Painel) | `http://localhost:8000/docs` (API)

### 🥇 Nível 3: Kubernetes (Escalabilidade Enterprise / Clusters)
**v4.1+** — Ideal para clusters com auto-scaling e alta disponibilidade. O script "Zero-Click" derruba a barreira do "na minha máquina funciona".
1.  `chmod +x scripts/deploy_minikube.sh`
2.  `./scripts/deploy_minikube.sh`
3.  **Benefícios:** Auto-scaling dos Workers Whisper (CPU/RAM) e roteamento via Ingress.

> [!TIP]
> **Acesso Remoto (VM):** Se estiver rodando o Minikube em uma VM remota, torne o painel visível para o seu navegador local com:
> ```bash
> kubectl port-forward --address 0.0.0.0 -n classificador svc/frontend-service 8501:8501
> ```

---

## 🖥️ Dimensionamento e Escalabilidade (Hardware)

Para que o sistema opere com estabilidade, é vital respeitar a **Regra de Memória do Whisper Large**:

| Perfil | RAM Mínima | Workers (Max) | Sugestão de Uso |
|--------|------------|---------------|-----------------|
| **Light** | 8 GB | 1 | Uso pontual, API + 1 Worker |
| **Standard** | 16-18 GB | **2 (Recomendado)** | Produção estável com Minikube |
| **High** | 32 GB | 4+ | Grandes volumes / Campanhas massivas |

> [!CAUTION]
> **RISCO DE OOM (Out Of Memory):** Cada Worker pode chegar a usar **6.5 GB**. Se você colocar `maxReplicas: 4` em uma máquina de 16 GB, o Kubernetes terá que "derrubar" processos para o sistema não travar. Sempre deixe pelo menos **4 GB livres** para o Sistema Operacional e Redis.

---

---

## 🛠️ Guia de Migração para Novo Servidor
Se você estiver mudando de máquina, use nosso script de empacotamento que limpa o lixo e leva apenas o essencial:
```bash
# Na máquina de origem:
bash plataforma_api/scripts/preparar_producao.sh
# Isso gera um .zip pronto para o novo servidor.
```
📖 Leia mais no: [Guia de Migração e Produção](file:///home/rafael/meu_classificador/plataforma_api/docs/GUIA_MIGRACAO_PRODUCAO.md)

---

## 📊 Resultados Esperados

### Acurácia

| Métrica | v2.x (Small) | v3.0 (Medium) | Melhoria |
|---------|--------------|---------------|----------|
| Acurácia Geral | 60-70% | **80-90%** | +30% |
| RAG Hits | 30% | **40-50%** | +50% |
| Falsos Positivos | 20% | **<5%** | -75% |
| Transcrição Correta | 65% | **90%** | +38% |

### Performance

| Operação | Tempo | Observação |
|----------|-------|------------|
| 1 áudio (primeira vez) | 30-40s | Download do modelo |
| 1 áudio (cache) | 2-5s | Transcrição já existe |
| 100 áudios | 50-70 min | ~40s/áudio |
| RAG hit (sem LLM) | 5-10s | **Economia de API** |

### Economia

```
Exemplo real com 100 gravações:

SEM RAG (v1.0):
  • 100 chamadas LLM × $0.002 = $0.20
  • Tempo: 90 minutos

COM RAG (v3.0):
  • 50 RAG hits (grátis) = $0.00
  • 50 chamadas LLM × $0.002 = $0.10
  • Economia: 50% ($0.10)
  • Tempo: 50 minutos (45% mais rápido)
```

---

## 📁 Estrutura do Projeto

```
meu_classificador/
├── src/                    # Código fonte
│   ├── classifier.py       # Classificador base (DSP + Whisper)
│   ├── classifier_llm.py   # + LLM (Gemini/Groq) + Heurísticas v4.2
│   ├── rag_search.py       # Motor RAG (suporte ChromaDB + JSON fallback)
│   ├── padroes_operadoras.py  # ✨ Padrões brasileiros
│   └── generate_report.py  # Relatórios Excel
├── tests/                  # Testes e validação
├── scripts/                # Utilitários
│   ├── migrar_rag_para_chroma.py  # ✨ Migração JSON → ChromaDB
│   ├── reconstruir_rag.py         # Reconstrói base vetorial
│   └── test_problematic_audios.py # Validação em lote (A/B Test)
├── data/
│   ├── vector_store.json   # Base vetorial RAG legada (backup)
│   └── chroma_db/          # ✨ Banco vetorial ChromaDB (38 padrões, 384 dims)
├── docs/                   # Documentação técnica
│   └── DOCUMENTATION.md    # Documentação completa
├── relatorios/             # Relatórios Excel gerados
└── README.md               # Este arquivo
```

---

## 🔧 Uso Avançado

### Reconstruir o RAG

Se você tem novos padrões de áudio conhecidos:

```bash
python scripts/reconstruir_rag.py \
    --pasta "Audio de atendimento de padrão conhecido" \
    --output data/vector_store.json
```

### Adicionar Padrão Manualmente

```bash
python scripts/reconstruir_rag.py --manual

# Interativo:
# 1. Digite a transcrição
# 2. Nome do padrão
# 3. Classificação
```

### Analisar Uso do RAG

```bash
python scripts/analisar_padroes_rag.py resultados.csv

# Mostra:
# - Quais padrões RAG são mais usados
# - Taxa de acerto
# - Sugestões de novos padrões
```

### Processar com Metadados

```bash
python tests/test_30_com_metadata.py

# Gera CSV com campos extras:
# - metodo: Como foi classificado (RAG/LLM/Regra)
# - origem_conhecida: Veio do RAG?
# - padrao_rag: Qual padrão específico?
# - confianca_rag: Score de similaridade
```

---

### 5. Customização de Prompts (IA)
Para mudar as instruções enviadas ao Gemini/Groq, consulte a nossa nova seção:
👉 **[Guia de Alteração de Prompts](docs/DOCUMENTATION.md#🎨-customização-de-prompts-ia)**

---

## 📊 Relatórios Excel

O sistema gera automaticamente relatórios profissionais:

### Dashboard (Aba 1)

![Dashboard](docs/images/dashboard_example.png)

- 📊 Gráfico de pizza com distribuição
- 📈 Métricas: Total, RAG hits, LLM calls
- 🎯 Candidatos para o RAG (sugestões automáticas)

### Análise Detalhada (Aba 2)

- ✅ Verde: RAG hits (economia!)
- 🟡 Amarelo: Candidatos para adicionar ao RAG
- 🔴 Vermelho: LLM necessário
- 📝 Transcrição completa
- 🔍 Justificativa detalhada

---

## 🐛 Troubleshooting

### RAG não está sendo usado / Erros de Shape Mismatch

```bash
# Verificar se o ChromaDB existe
ls -lh data/chroma_db/

# Se não existir ou Der erro de shape (384 vs 768 dims), migrar:
python3 scripts/migrar_rag_para_chroma.py --force

# Verificar integridade após migração:
python3 -c "
import chromadb
client = chromadb.PersistentClient(path='data/chroma_db')
col = client.get_collection('padroes_rag')
print(f'✅ {col.count()} padrões no ChromaDB')
"

# Fallback: se chroma_db não existir, o sistema usa JSON legado automaticamente
ls -lh data/vector_store.json
```

### ChromaDB não instalado

```bash
# Instalar pip primeiro (se necessário)
sudo apt update && sudo apt install -y python3-pip

# Instalar dependências de IA
pip3 install "chromadb>=1.0.0" --break-system-packages
pip3 install "sentence-transformers>=2.2.0" --break-system-packages

# Ou instalar tudo de uma vez
pip3 install -r requirements.txt --break-system-packages
```

### Whisper Medium não baixou

```bash
# Forçar download
python -c "
from src.classifier_llm import SmartCallClassifier
clf = SmartCallClassifier()  # Download automático
"
```

### Muitos falsos positivos

```bash
# Aumentar threshold em src/classifier.py:
self.rag_threshold_direct = 0.70  # De 0.62 para 0.70
```

---

## 🔮 Roadmap Futuro

### v4.2+ (Q2 2026)
- [x] ChromaDB nativo como backend vetorial
- [x] Guilhotina temporal para URAs silenciosas longas
- [x] Veto forense absoluto sobre a transcrição
- [ ] Active Learning (feedback loop orgânico das classificações)
- [ ] Clustering Automático de Padrões Acústicos
- [ ] Fine-tuning Lora do Whisper-Turbo para sotaques regionais extremos

---

## 📚 Documentação Completa

- [Documentação Técnica Completa](docs/DOCUMENTATION.md)
- [Análise Técnica e Melhorias](docs/ANALISE_TECNICA_MELHORIAS_INTERNAS.md)
- [Relatório Final de Correções](docs/RELATORIO_FINAL_CORRECOES.md)

---

## 🤝 Contribuindo

Contribuições são bem-vindas! Por favor:

1. Fork o projeto
2. Crie uma branch: `git checkout -b feature/minha-feature`
3. Commit suas mudanças: `git commit -m 'Adiciona minha feature'`
4. Push para a branch: `git push origin feature/minha-feature`
5. Abra um Pull Request

---

## 📝 Changelog

### v3.4 (10/02/2026) - Turbo Mode & Dual Reporting

✨ **Novidades:**
- **RAG Turbo Mode:** Pula diarização se confiança > 60% (Drástico ganho de performance em caixas postais).
- **Dual Reporting:** Gera `REVIEW_IA_QA.md` (Executivo) e `REVIEW_IA_TECNICO.md` (Debug).
- **Smart Worker Allocation:** Usa 70% dos núcleos da CPU por padrão para evitar travamentos.
- **Relatórios Organizados:** Copia automaticamente todos os relatórios para a pasta do lote.

### v3.3 (08/02/2026) - Processamento Paralelo + RAG Near-Miss

✨ **Novidades:**
- Processamento paralelo automático (N-1 workers)
- RAG Near-Miss LLM Double-Check (scores 0.45-0.62)
- Fork optimization para Linux (3x faster startup)
- API key propagation para workers paralelos

📊 **Performance:**
- Speedup: 4-6x mais rápido
- 28 arquivos: 295s (10.5s/arquivo)
- Sistema responsivo durante processamento

🎯 **Acurácia:**
- Redução de falsos positivos em casos borderline RAG
- LLM analisa automaticamente scores próximos ao threshold

### v3.2 (31/01/2026) - Dual-Pass Transcription + Whisper Large-v3-Turbo

✨ **Novidades:**
- Sistema Dual-Pass para áudios fracos (VAD desligado em segunda tentativa)
- Upgrade Whisper medium → **large-v3-turbo** (3x mais rápido)
- Validação cruzada de keywords em resgate de voicemail
- Filtro anti-alucinação expandido

🐛 **Correções Críticas:**
- Voicemails fracos agora detectados (resolvido problema de 4 áudios críticos)
- Alucinações mistas bloqueadas (ex: "Obrigado" + nonsense)
- RMS adaptativo para detecção de voicemail fraco

📊 **Performance:**
- Velocidade: 3x mais rápido que medium
- Taxa de resgate: 4/4 voicemails fracos recuperados (100%)

### v3.1 (15/01/2026) - Padrões Expandidos + RAG Threshold

✨ **Novidades:**
- Padrões de operadoras: 60 → **227+ padrões** (ANATEL)
- 10 categorias: voicemail, bloqueio, falha_rede, fora_de_area, etc
- 65+ padrões específicos de voicemail
- RAG threshold: 0.60 → **0.62** (menos falsos positivos)

🔧 **Melhorias:**
- Detecção de anúncios de operadora (SIP antes do 200 OK)
- Classificação granular (bloqueio vs falha de rede)
- Normalização de texto para RAG (corrige erros de transcrição)

### v3.0 (28/12/2024) - Whisper Medium + Validação

✨ **Novidades:**
- Upgrade Whisper small → medium (769M parâmetros)
- Validação cruzada de keywords no RAG
- Dicionário de 60+ padrões de operadoras brasileiras
- Threshold RAG ajustado para 0.62
- Metadados completos em todos os relatórios

🐛 **Correções:**
- Filtro anti-alucinação aprimorado
- Escape correto de CSV (vírgulas na transcrição)
- Normalização não sobrescreve mais metadados RAG

📊 **Performance:**
- Acurácia: 60-70% → **80-90%** (+30%)
- RAG hits: 30% → **40-50%** (+50%)
- Falsos positivos: 20% → **<5%** (-75%)

### v2.5 (27/12/2024)
- Sistema de metadados (`metodo`, `origem_conhecida`, `padrao_rag`)
- Dashboard Excel com candidatos RAG
- Threshold RAG reduzido para 0.60

### v2.0 (20/12/2024)
- RAG (Retrieval Augmented Generation)
- Categoria "Atendimento de Padrão Conhecido"
- Fallback Groq (Llama3)

### v1.0 (15/12/2024)
- Lançamento inicial

---

## 🧼 Higienização e Manutenção (Cleanup)

Para manter o sistema rápido e o disco da VM saudável, siga estas rotinas:

### 1. Limpeza de Espaço em Disco (Gravações Antigas)
As gravações enviadas para análise ficam em um volume persistente. Para apagar áudios com mais de **15 dias** e liberar espaço:
```bash
# Execute na máquina onde o Minikube está rodando
minikube ssh "find /tmp/hostpath-provisioner/classificador/uploads-pvc -type f -mtime +15 -name '*.WAV' -delete"
```

### 2. Manutenção do RAG (Cura da Inteligência)
Se o sistema começar a errar padrões conhecidos, use o Workflow de Manutenção:
1.  **Auditoria**: `python3 scripts/auditoria_rag.py` (Gera relatório de suspeitos).
2.  **Limpeza**: `python3 scripts/mass_cleanup.py` (Move "humanos" para quarentena).
3.  **Reconstrução**: `python3 scripts/reconstruir_rag.py` (Atualiza a memória do sistema).

---

## 🛡️ Cyber-Forensics & Precisão (v4.1.2)

O sistema agora conta com proteção especial para **Robôs Curtos (5s - 10s)**:
- **Threshold Forense**: Ajustado para **5.0s**. Qualquer áudio acima disso dispara a análise espectral completa.
- **Proteção de Silêncio**: Chamadas identificadas como "Ligação Muda" (RMS < 0.002) ignoram o veto forense para evitar falsos positivos de Máquina.
- **LLM Suspicious Mode**: A IA foi treinada para ser agressiva com áudios de até **12s** que não tenham interação humana clara.
- **Peso de Monólogo**: Chamadas com apenas 1 falante em menos de 8s são penalizados no Score Forense.

---

## 📂 Localização e Acesso aos Dados (VM)

Como o sistema roda em Kubernetes (Minikube), os arquivos físicos ficam armazenados em volumes persistentes dentro da VM:

| Tipo de Dado | Caminho no Container | Caminho na VM (Acesso via SSH) |
| :--- | :--- | :--- |
| 🎙️ **Gravações (WAV)** | `/tmp/uploads` | `/tmp/hostpath-provisioner/classificador/uploads-pvc` |
| 📊 **Relatórios (CSV/XLSX)** | `/app/relatorios` | `/tmp/hostpath-provisioner/classificador/relatorios-pvc` |
| 🧠 **Dados RAG (JSON)** | `/app/data` | `/tmp/hostpath-provisioner/classificador/rag-data-pvc` |

### Comandos de Acesso:

*   **Verificar Gravações:**  
    `minikube ssh "ls -lh /tmp/hostpath-provisioner/classificador/uploads-pvc"`
*   **Verificar Relatórios Gerados:**  
    `minikube ssh "ls -lh /tmp/hostpath-provisioner/classificador/relatorios-pvc"`
*   **Baixar um Relatório para sua máquina local:**  
    `minikube cp minikube:/tmp/hostpath-provisioner/classificador/relatorios-pvc/NOME_DO_ARQUIVO.csv ./`

---

## 📄 Licença

Este projeto está licenciado sob a Licença MIT - veja o arquivo [LICENSE](LICENSE) para detalhes.

---

## 👨‍💻 Autor

**Rafael Siqueira**  
📧 Email: [contato](mailto:rafaelsiqueira@example.com)  
🔗 GitHub: [@RafaeldsSiqueira](https://github.com/RafaeldsSiqueira)

---

## ⭐ Apoie o Projeto

Se este projeto te ajudou, considere dar uma ⭐ no GitHub!

[![GitHub stars](https://img.shields.io/github/stars/RafaeldsSiqueira/classificador-de-chamadas?style=social)](https://github.com/RafaeldsSiqueira/classificador-de-chamadas)

---

**Desenvolvido com ❤️ usando Python, Whisper e muita ☕**
