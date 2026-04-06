# 🛠️ Scripts Reference - v4.2 🚀

Este documento descreve todos os scripts utilitários disponíveis em `scripts/` e quando utilizá-los.

---

## 📊 Scripts de Processamento

### 1. `processamento_lote.py` ⭐ **PRINCIPAL**

**Propósito:** Processamento paralelo de múltiplos áudios (modo recomendado para produção)

**Quando usar:**
- Processar lotes de 10+ gravações
- Produção (6-10x mais rápido que serial)
- Relatórios completos com organização automática

**Uso básico:**
```bash
# Processamento automático (N-1 workers)
python3 scripts/processamento_lote.py --pasta "/caminho/para/audios"

# Com número específico de workers
python3 scripts/processamento_lote.py --pasta "/caminho/para/audios" --workers 4

# Retomar processamento interrompido
python3 scripts/processamento_lote.py --resume "relatorios/resultado_lote_2026..."
```

**Argumentos:**
- `--pasta`: Pasta com áudios para processar
- `--workers`: Número de processos paralelos (default: 70% das CPUs - Safe Limit)
- `--output`: Nome personalizado do relatório CSV
- `--organize`: Organiza áudios em pastas por classificação
- `--resume`: Retoma processamento a partir de relatório parcial

**Outputs:**
- CSV com resultados completos
- Excel com dashboard (se `generate_report` disponível)
- Pastas organizadas (se `--organize`)

> **Nota de Desenvolvimento:** Existe uma lógica "Interativa" (comentada no código) que permite perguntar ao usuário quantos workers usar a cada execução. Isso é útil para debugging, mas está desativado por padrão para facilitar a automação via cron/scripts.


---

## 🔧 Scripts de Manutenção RAG

### 2. `reconstruir_rag.py`

**Propósito:** Reconstrói a base vetorial RAG a partir de áudios conhecidos

**Quando usar:**
- Após adicionar novos padrões conhecidos
- Quando RAG está inconsistente
- Atualizar base após correções de transcrição

**Uso básico:**
```bash
# Modo automático (escaneia pasta de padrões)
python3 scripts/reconstruir_rag.py \
    --audio-dir "Audio de atendimento de padrão conhecido" \
    --output data/vector_store.json

# Modo manual (fornece CSV de padrões)
python3 scripts/reconstruir_rag.py --manual
```

**Argumentos:**
- `--audio-dir`: Pasta com áudios conhecidos
- `--output`: Arquivo de saída (vector_store.json)
- `--manual`: Modo manual (fornece CSV com padrões)

**Importante:**
- **Zero Custo:** Usa modelo local (não gasta API).
- Processo rápido (milissegundos por áudio).
- Faz backup automático do vector_store anterior.

---

### 3. `analisar_padroes_rag.py`

**Propósito:** Analisa estatísticas de uso dos padrões RAG em um lote

**Quando usar:**
- Verificar quais padrões estão sendo mais usados
- Identificar padrões obsoletos ou redundantes
- Auditoria de eficiência do RAG

**Uso:**
```bash
python3 scripts/analisar_padroes_rag.py relatorios/resultado_lote.csv
```

**Output:**
- Top 10 padrões mais usados
- Distribuição por classificação
- Exemplos de matches RAG

---

## 🧹 Scripts de Limpeza e Auditoria

### 4. `limpar_padroes_humanos.py` & `mass_cleanup.py`

**Propósito:** Remover áudios humanos "infiltrados" nos padrões de robô.

#### A. `limpar_padroes_humanos.py` (Cirúrgico)
**Quando usar:** Limpar **uma única pasta** específica que você desconfia.
```bash
python3 scripts/limpar_padroes_humanos.py padrao983 --dry-run
```

#### B. `mass_cleanup.py` (Arrastão - v3.6 🌪️)
**Quando usar:** Limpar **TODAS** as pastas identificadas como suspeitas na auditoria.
Este script é mais eficiente pois carrega a Inteligência Artificial uma única vez e processa dezenas de pastas em sequência.
```bash
python3 scripts/mass_cleanup.py --dry-run
```

**Como funciona (Ambos):**
- Desativa RAG temporariamente
- Usa **Análise Forense Multi-Camadas** (v3.6 ✨)
  - Espectro de Frequências (Librosa)
  - Detecção de Overlap/Interrupções (Pyannote Community-1)
  - Score Sintético (-1.0 a +1.0)
  - Score Sintético (-1.0 a +1.0)
  - **Tira-Teima Integrado (v3.8):** Se classificado como Robô mas suspeito (diálogo ou saudação curta), consulta LLM automaticamente.
- Auto-Healing: Recuperação automática de arquivos ADPCM
- Move humanos para `quarentena_humanos/`
- Gera relatório CSV detalhado com scores forenses

**Output:**
- Áudios movidos para `quarentena_humanos/<nome_pasta>/`
- CSVs individuais em `relatorios/`

---

### 4.1 Nota sobre `src/rag_search.py` vs Scripts
Você pode ver arquivos em `src/` (como `rag_search.py`, `classifier_llm.py`).
- **`src/*.py`**: São **PEÇAS DO MOTOR**. Eles não são feitos para você rodar manualmente no dia a dia (embora tenham testes internos). Eles são importados pelos scripts acima.
- **`scripts/*.py`**: São as **FERRAMENTAS**. É aqui que você dá os comandos.

**Resumo da Hierarquia `src/` (Módulos Base):**
1. `mass_cleanup.py` (Gerente) -> Chama...
2. `limpar_padroes_humanos.py` (Operário) -> Usa...
3. `src/forensic_analyzer.py` (Especialista) -> Analisa o espectro de áudio.
4. `src/diarization.py` -> Analisa quem está falando (VAD/Speaker).
5. `src/generate_report.py` -> Cria as planilhas Excel avançadas.

> **Nota sobre `src/classifier_llm.py`:** O motor principal de classificação usando o Groq/Gemini recebe um pré-contexto forense avançado (diarização e score espectral) para evitar falsos positivos de HUMANO. O veto espectral entra em ação para preservar a classificação como MÁQUINA caso o áudio curto apresente características fortes de URA, mesmo que a transcrição falhe ou não bata no banco RAG.

---

### 5. `auditoria_mudos.py`

**Propósito:** Audita arquivos classificados como "LIGAÇÃO MUDA" para verificar falsos positivos

**Quando usar:**
- Investigar possíveis voicemails fracos não detectados
- Debugar filtro anti-alucinação
- Verificar threshold de silêncio

**Uso:**
```bash
python scripts/auditoria_mudos.py
```

**Nota:** Script hardcoded para pasta específica (modificar linha 25 no código)

**Output:**
- Tabela console com RMS, transcrição raw, status alucinação
- Identifica motivo da classificação "MUDA"

---

## 📈 Scripts de Análise

### 6. `ai_reviewer.py` 🧠

**Propósito:** Gera relatório executivo com insights gerenciais usando IA

**Quando usar:**
- Após processamento de lote grande (100+ chamadas)
- Apresentação para gestores
- Identificar anomalias e padrões novos

**Uso:**
```bash
# Gera relatório automático
python3 scripts/ai_reviewer.py relatorios/resultado_lote.csv

# Com nome personalizado
python3 scripts/ai_reviewer.py relatorios/resultado.csv --output relatorio_exec.md
```

**Output:** Markdown executivo com:
- Resumo da saúde do mailing (nota 0-10)
- Análise de anomalias
- Sugestões de ação imediata
- Auditoria de amostras prioritárias (quais áudios ouvir)
- **🔍 Seção 5 — Raio-X das Classificações HUMANO** *(v4.2)*: tabela completa com todos os casos classificados como HUMANO no lote, veredito individual (GENÚINO / SUSPEITO / FALSO POSITIVO PROVÁVEL) baseado em RMS, palavras e Score Forense, e diagnóstico forense de cada falso positivo detectado.

**Requer:** GEMINI_API_KEY (usa Gemini 2.5 Flash)

> **Nota de Arquitetura:** A Seção 5 é calculada localmente *antes* de chamar a IA — a classificação de risco (ALTO/MÉDIO/BAIXO) já é resolvida em Python e enviada como contexto no prompt, sem custo extra de tokens.

---

### 7. `compare_classification_reports.py`

**Propósito:** Compara dois relatórios CSV de classificação (antes vs depois)

**Quando usar:**
- Validar melhorias de versão (v4.1 vs v4.2)
- Testar novos thresholds de SPECTRAL VETO (Scores de 0.30+)
- Verificar impacto de mudanças

**Uso:**
```bash
python3 scripts/compare_classification_reports.py \
    relatorios/antes.csv \
    relatorios/depois.csv
```

**Output:**
- Divergências de classificação
- Métricas de concordância
- Arquivos com mudanças

---

### 8. `stats_tempo.py`

**Propósito:** Estatísticas de tempo de processamento por arquivo

**Quando usar:**
- Benchmarking de performance
- Identificar gargalos
- Comparar workers vs serial

**Uso:**
```bash
python3 scripts/stats_tempo.py relatorios/resultado_lote.csv
```

**Output:**
- Tempo médio, mínimo, máximo, mediana
- Histograma de distribuição

---

## 🐛 Scripts de Debug

### 9. `debug_failures.py`

**Propósito:** Debug de falhas específicas de classificação

**Quando usar:**
- Investigar erro específico
- Reproduzir bug com arquivo isolado

**Nota:** Script utilitário para desenvolvimento

---

## 🔐 Scripts de Infraestrutura

### 10. `deploy_minikube.sh` 🚀

**Propósito:** Realiza o "Deploy Zero-Click" de todo o ambiente de microsserviços (API, Worker, Frontend, Redis) num cluster Kubernetes local/produção (Minikube).

**Quando usar:**
- Para aplicar qualquer mudança de código nos pods do cluster.
- Para subir o ambiente inteiro de uma vez do zero.

**Uso:**
```bash
bash scripts/deploy_minikube.sh
```

**O que ele faz:**
1. Valida Docker e chaves `.env`.
2. Inicia o Minikube (com 7 CPUs e 20GB RAM).
3. Sincroniza `src/` com o worker e faz build das 3 imagens nativamente no cluster.
4. Criptografa `.env` no cluster (Secrets).
5. Aplica todos os `.yaml` e reinicia os Pods afetados.

---

### 10.1 `liberar_chaves.sh` 🔑

**Propósito:** Decripta chaves API do `.env.enc` para `.env`

**Quando usar:**
- Configuração inicial do ambiente
- Após clonar repositório
- Restaurar chaves de backup

**Uso:**
```bash
bash scripts/liberar_chaves.sh
```

**Requer:** Senha de decriptação (solicitada interativamente)

---

## 📋 Fluxo de Trabalho Recomendado

### Processamento Normal (Diário):
```bash
python3 main.py --pasta "novos_audios/" --organize
# (Gera CSV, Excel e Relatório IA automaticamente)
# Revisar relatorios/REVIEW_IA_*.md e ajustar se necessário
```

### Manutenção RAG Completa (Trimestral):
**Workflow Completo:** Ver `.agent/workflows/manutencao_rag.md`

**Resumo:**
```bash
# 1. Identificar padrões suspeitos
python3 scripts/auditoria_rag.py

# 2. Limpar em massa (30 pastas identificadas)
python3 scripts/mass_cleanup.py --dry-run  # Simular primeiro
python3 scripts/mass_cleanup.py            # Executar

# 3. Reconstruir índice
python3 scripts/reconstruir_rag.py

# 4. Validar
python3 main.py --pasta "teste_validacao/" --organize
```

### Limpeza Manual (Pasta Única):
```bash
python3 scripts/limpar_padroes_humanos.py padrao983 --dry-run
python3 scripts/limpar_padroes_humanos.py padrao983
python3 scripts/reconstruir_rag.py
```

### Auditoria de Qualidade:
```bash
1. python3 scripts/analisar_padroes_rag.py relatorios/resultado.csv
2. python3 scripts/auditoria_mudos.py  # Se houver muitos mudos
3. python3 scripts/ai_reviewer.py relatorios/resultado.csv
```

---

## 🧰 Utilitários Auxiliares (Debug & Infraestrutura)

Para não poluir o fluxo de trabalho principal, estes scripts menores são usados pontualmente durante desenvolvimento ou diagnóstico isolado:

- **`organizar_arquivos_por_csv.py`**: Lê um relatório gerado e fisicamente move/copia os `.WAV` para pastas separadas por classificação (útil se o `--organize` do processamento paralelo falhou ou foi esquecido).
- **`migrar_rag_para_chroma.py`**: Ferramenta de uso único para migrar padrões do antigo arquivo estático JSON para o banco de dados nativo do ChromaDB.
- **`auditar_arquivo.py` / `diagnose_audio.py` / `simple_diagnose.py` / `teste_forense.py`**: Pequenos scripts de linha de comando para testar rapidamente uma única gravação. Eles imprimem no terminal os dados brutos de espectro, RMS e a resposta crua do LLM/Whisper para fins de troubleshooting acústico.
- **`gerar_relatorio_final_humanos.py` / `listar_humanos_resgatados.py`**: Auxiliares voltados exclusivamente para extrair e compilar métricas dos áudios provenientes do fluxo da Quarentena de Humanos.
- **`test_problematic_audios.py` / `verify_universal_filter.py`**: Testes unitários para comprovar se um ajuste de filtro (como o Anti-Alucinação) resolve o problema das gravações de teste fornecidas.

---

## ⚙️ Configuração Necessária

**Variáveis de Ambiente (.env):**
```bash
GEMINI_API_KEY=...          # Para ai_reviewer, reconstruir_rag
GEMINI_API_KEY_2=...        # Rotação de chaves
GEMINI_API_KEY_3=...
GROQ_API_KEY=...            # Fallback LLM
HF_TOKEN=...                # Diarização (pyannote)
```

**Dependências:**
- Python 3.8+
- Pacotes: Ver `requirements.txt`
- ffmpeg (para processamento de áudio)

---

## 📊 Comparativo de Uso

| Script | Frequência | Propósito | Output |
|--------|-----------|-----------|--------|
| **processamento_lote.py** | 🔴 Diário | Processar lotes via terminal | CSV, Excel, pastas |
| **worker_redis.py** | 🔴 Contínuo | Processar lotes via API (Docker) | Redis → result |
| **ai_reviewer.py** | 🟡 Semanal | Insights gerenciais | Markdown executivo |
| **reconstruir_rag.py** | 🟢 Mensal | Atualizar RAG | ChromaDB / vector_store.json |
| **limpar_padroes_humanos.py** | 🟢 Trimestral | Limpeza qualidade | Quarentena + CSV |
| **analisar_padroes_rag.py** | 🟡 Semanal | Auditoria RAG | Console stats |
| **audit_cleanup.py** | 🟡 Semanal | Auditoria + limpeza integrada | CSV + quarentena |
| **deploy_minikube.sh** | 🔵 Ad-hoc | Atualizar K8s / Deploy | Container Rollouts |
| **stress_test.py** | 🔵 Ad-hoc | Teste de carga da API | Console stats |
| **preparar_producao.sh** | 🔵 Release | Empacotar para produção | .zip limpo |
| **auditoria_mudos.py** | 🔵 Ad-hoc | Debug mudos | Console table |
| **compare_classification_reports.py** | 🔵 Ad-hoc | A/B testing | Console diff |
| **stats_tempo.py** | 🔵 Ad-hoc | Benchmarking | Console stats |

---

## 🐳 Scripts da Plataforma API (Docker)

### 11. `scripts/worker_redis.py` 🔄

**Propósito:** Worker que consome jobs da fila Redis e processa áudios via API.

**Quando usar:**
- Quando o sistema está rodando em **modo API** (Docker)
- É iniciado automaticamente pelo `docker compose up`
- **Não rodar manualmente** — gerenciado pelo container `call-classifier-worker`

**Como monitorar:**
```bash
docker logs -f call-classifier-worker
```

**Fluxo:**
```
API recebe áudio → Redis enfileira → worker_redis.py processa → Redis salva resultado
```

---

### 12. `scripts/stress_test.py` 🔥

**Propósito:** Envia N áudios simultaneamente para a API para testar carga e estabilidade.

**Quando usar:**
- Antes de colocar em produção
- Verificar se o Redis e o Worker aguentam pico de chamadas
- Medir latência média de processamento

**Uso:**
```bash
# Teste com múltiplos arquivos de uma pasta usando 5 conexões simultâneas (máximo 50 requisições)
python3 scripts/stress_test.py --input /caminho/para/pasta_audios --users 5 --requests 50 --url http://localhost:8000

# Teste com autenticação
python3 scripts/stress_test.py --input /caminho/para/pasta_audios --users 10 --requests 100 \
    --url http://IP_SERVIDOR:8000 \
    --api-key cct-api-bc777078e8eb1e43704a6a2000ac44cf
```

**Output:**
- Jobs enviados/concluídos
- Taxa de sucesso (%)
- Tempo médio de processamento por áudio

---

### 13. `plataforma_api/scripts/preparar_producao.sh` 📦

**Propósito:** Empacota apenas os arquivos essenciais do projeto para distribuição limpa.

**Quando usar:**
- Antes de migrar para um novo servidor
- Criar um release para distribuição
- Evitar que caches pesados (modelos HuggingFace, pastas temporárias) vão junto

**Uso:**
```bash
# Rodar da RAIZ do projeto
bash plataforma_api/scripts/preparar_producao.sh
```

**Output:**
- Arquivo `classificador_producao_YYYYMMDD.zip` na raiz do projeto
- Contém: `src/`, `scripts/`, `data/`, `plataforma_api/`, `.env.example`, `requirements.txt`
- **Exclui:** `venv/`, caches HuggingFace, `.git/`, logs, áudios temporários

> **Ver também:** `plataforma_api/docs/GUIA_MIGRACAO_PRODUCAO.md` para o passo a passo completo de migração.

---

### 14. `scripts/limpeza_automatica.sh` 🧹

**Propósito:** Garbage Collector (Rotina de Limpeza Automática). Previne a superlotação do disco da máquina excluindo áudios temporários e relatórios antigos.

**Quando usar:**
- Idealmente em ambiente de Produção ou Testes contínuos.
- Deve ser configurado no Crontab da VM (`crontab -e`).

**Limites de Execução:**
- Áudios temporários (`/tmp/uploads`): Exclui arquivos com MAIS de **2 dias**
- Relatórios gerados (`relatorios/`): Exclui arquivos com MAIS de **30 dias**
- Logs textuais (`logs/` e `*.log` raiz): Exclui arquivos com MAIS de **15 dias**

**Exemplo de agendamento no Crontab (Todos os dias às 03h00):**
```bash
0 3 * * * /bin/bash /caminho/para/meu_classificador/scripts/limpeza_automatica.sh >> /tmp/limpeza_classificador.log 2>&1
```

---

## ⚙️ Configuração Necessária

**Variáveis de Ambiente (.env):**
```bash
GEMINI_API_KEY=...          # Para ai_reviewer, reconstruir_rag, classificação LLM
GEMINI_API_KEY_2=...        # Rotação de chaves
GEMINI_API_KEY_3=...
GROQ_API_KEY=...            # Fallback LLM
HF_TOKEN=...                # Diarização (pyannote)
API_SECRET_KEY=...          # Autenticação da API REST (X-API-Key)
```

**Dependências:**
- Python 3.10+
- Pacotes: Ver `requirements.txt`
- ffmpeg (para processamento de áudio)
- Docker + Docker Compose (para modo API)

---

**Última atualização:** 06/04/2026 (v4.2)  
**Scripts documentados:** 13

