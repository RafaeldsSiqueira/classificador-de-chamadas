# 🎯 Sistema de Classificação Inteligente de Chamadas Telefônicas

Sistema automatizado de análise e classificação de gravações de chamadas telefônicas usando IA, transcrição automática e RAG (Retrieval-Augmented Generation).

---

## 📋 Índice

- [Características](#-características)
- [Estrutura do Projeto](#-estrutura-do-projeto)
- [Instalação](#-instalação)
- [Uso Básico](#-uso-básico)
- [Classificações Suportadas](#-classificações-suportadas)
- [Arquitetura](#-arquitetura)
- [Documentação Técnica](#-documentação-técnica)
- [Contribuição](#-contribuição)

---

## ✨ Características

- **🤖 Classificação Automática com IA**: Usa LLM (Google Gemini / Groq Llama) para análise inteligente
- **🔍 RAG Dual**:
  - **Classificação Direta**: Busca rápida por padrões conhecidos (threshold 0.70)
  - **Few-Shot RAG**: Contexto por exemplos para o LLM (threshold 0.65)
- **🎙️ Transcrição Automática**: Whisper para converter áudio em texto
- **📊 Relatórios Profissionais**: CSV + Excel com dashboard interativo
- **📁 Organização Automática**: Separa gravações por classificação em pastas
- **🔧 Correção de Erros**: Normalização automática de transcrições
- **⚡ Alto Desempenho**: Processamento otimizado em lote

---

## 📂 Estrutura do Projeto

```
meu_classificador/
├── main.py                         # 🚀 Ponto de entrada principal
├── src/                            # 📦 Código fonte
│   ├── classifier.py               # Classificador base (regras + RAG direto)
│   ├── classifier_llm.py           # Classificador com LLM + Few-Shot RAG
│   ├── rag_search.py               # Motor de busca RAG
│   └── generate_report.py          # Gerador de relatórios
├── scripts/                        # 🛠️ Scripts utilitários
│   ├── rag_builder_from_audios.py  # Construtor RAG a partir de áudios
│   ├── rag_builder_from_resumo.py  # Construtor RAG a partir de CSV
│   └── benchmark_rapido.py         # Benchmarks de performance
├── tests/                          # 🧪 Testes e validações
├── docs/                           # 📚 Documentação completa
│   ├── MELHORIAS_*.md              # Histórico de melhorias
│   ├── CORRECAO_*.md               # Histórico de correções
│   └── ANALISE_*.md                # Análises técnicas
├── data/                           # 💾 Dados
│   └── vector_store.json           # Base vetorial do RAG
├── relatorios/                     # 📊 Relatórios gerados
├── requirements.txt                # 📋 Dependências
└── .env                            # 🔑 Variáveis de ambiente
```

---

## 🚀 Instalação

### Pré-requisitos

- Python 3.8+
- FFmpeg (para processamento de áudio)
- Chaves API:
  - Google Gemini API Key
  - Groq API Key (opcional, fallback)

### Passos

```bash
# Clone o repositório
git clone git@github.com:RafaeldsSiqueira/classificador-de-chamadas.git
cd meu_classificador

# Crie ambiente virtual
python -m venv venv
source venv/bin/activate  # Linux/Mac
# ou
venv\Scripts\activate     # Windows

# Instale dependências
pip install -r requirements.txt

# Configure variáveis de ambiente
cp .env.example .env
# Edite .env com suas chaves API
```

### Configuração do `.env`

```env
GOOGLE_API_KEY=sua_chave_google_gemini
GROQ_API_KEY=sua_chave_groq
```

---

## 💻 Uso Básico

### Comando Simples

```bash
python main.py /caminho/para/gravacoes --organize
```

### Com Relatório Customizado

```bash
python main.py /caminho/para/gravacoes \
    --output relatorios/analise_dezembro.csv \
    --organize
```

### Opções Disponíveis

```bash
python main.py --help
```

**Parâmetros:**
- `pasta_gravacoes`: Caminho para a pasta com os áudios
- `--output`: Nome/caminho do arquivo CSV de saída
- `--organize`: Organiza arquivos em pastas por classificação

### Exemplo de Saída

```
🎯 Processando gravações...
✅ 100/100 gravações processadas
📊 Relatório gerado: relatorios/analise_dezembro.csv
📊 Dashboard Excel: relatorios/analise_dezembro.xlsx
📁 Arquivos organizados em: arquivos_organizados/
```

---

## 🏷️ Classificações Suportadas

| Classificação | Descrição |
|--------------|-----------|
| **caixa postal** | Mensagem de caixa postal / voicemail |
| **atendimento eletrônico** | URA, menu eletrônico, robô |
| **atendimento humano** | Atendimento por pessoa real |
| **ligação muda** | Sem áudio útil, apenas silêncio |
| **cliente mudo** | Linha ativa mas cliente não fala |
| **não completada** | Sinal de ocupado, falha na chamada |

---

## 🏗️ Arquitetura

### Fluxo de Classificação

```
┌─────────────────┐
│  Áudio de       │
│  Entrada        │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Análise Base   │
│  (RMS, duração) │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Transcrição    │
│  (Whisper)      │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  RAG Direto     │◄─── Base Vetorial (vector_store.json)
│  (threshold 0.70)│
└────────┬────────┘
         │
         │ Se não encontrar...
         │
         ▼
┌─────────────────┐
│  Few-Shot RAG   │◄─── Contexto de exemplos
│  + LLM          │      (threshold 0.65)
│  (Gemini/Groq)  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Classificação  │
│  Final          │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Relatório +    │
│  Organização    │
└─────────────────┘
```

### Tecnologias Principais

- **LLM**: Google Gemini (primário), Groq Llama 3 (fallback)
- **Embeddings**: `text-embedding-004` (Google)
- **Transcrição**: OpenAI Whisper
- **Áudio**: Librosa + FFmpeg
- **Relatórios**: Pandas + XlsxWriter

---

## 📚 Documentação Técnica

Consulte a pasta `docs/` para documentação detalhada:

- **MELHORIAS_*.md**: Histórico de melhorias e features
- **CORRECAO_*.md**: Correções e bugfixes
- **ANALISE_*.md**: Análises técnicas e decisões arquiteturais
- **ESTRATEGIA_RAG_DUAL.md**: Explicação do sistema RAG dual
- **GUIA_RAG_BUILDER_AUDIOS.md**: Como reconstruir a base RAG

---

## 🔧 Scripts Utilitários

### Reconstruir Base RAG

```bash
# A partir de áudios conhecidos
python scripts/rag_builder_from_audios.py

# A partir de CSV com transcrições
python scripts/rag_builder_from_resumo.py
```

### Benchmark de Performance

```bash
python scripts/benchmark_rapido.py
```

---

## 📈 Performance

**Médias de Processamento:**
- 10 gravações: ~30-40 segundos
- 100 gravações: ~5-7 minutos
- 1.000 gravações: ~50-70 minutos

*Tempos variam com duração dos áudios e uso de cache do LLM*

---

## 🤝 Contribuição

Contribuições são bem-vindas! Para melhorias:

1. Fork o projeto
2. Crie uma branch (`git checkout -b feature/MinhaFeature`)
3. Commit suas mudanças (`git commit -m 'Adiciona MinhaFeature'`)
4. Push para a branch (`git push origin feature/MinhaFeature`)
5. Abra um Pull Request

---

## 📄 Licença

Este projeto é proprietário. Todos os direitos reservados.

---

## 👤 Autor

**Rafael Siqueira**
- GitHub: [@RafaeldsSiqueira](https://github.com/RafaeldsSiqueira)

---

## 🎯 Roadmap

Consulte `docs/MELHORIAS_FUTURAS.md` para melhorias planejadas:

- [ ] Cache de transcrições
- [ ] Processamento paralelo
- [ ] Logging estruturado
- [ ] Métricas e monitoring
- [ ] API REST
- [ ] Interface web

---

**Feito com ❤️ e IA**
