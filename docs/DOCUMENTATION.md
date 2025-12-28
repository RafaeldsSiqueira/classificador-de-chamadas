<<<<<<< Current (Your changes)
=======
# Documentação do Classificador de Chamadas (v2.0 - Versão Avançada)

Este projeto implementa um sistema híbrido e robusto para classificação de chamadas telefônicas, combinando Processamento de Sinal (DSP), Inteligência Artificial Local (Whisper) e LLM em Nuvem (Google Gemini).

## 🧠 Arquitetura e Lógica do Sistema

O classificador funciona em um fluxo de decisão prioritária ("Funil Inteligente"):

### 1. Carregamento Robusto
*   Uso de `ffmpeg` via subprocess para garantir leitura de arquivos difíceis (ex: GSM WAV, codecs proprietários), com fallback para `librosa`.

### 2. Otimização VAD (Voice Activity Detection)
*   **Biblioteca:** `webrtcvad`
*   **Lógica:** Antes de qualquer processamento pesado, verifica se há voz humana no áudio. Se o áudio tiver menos de 0.5% de voz ativa, ele é pré-classificado como `MUDO` ou `RUÍDO` imediatamente, economizando tempo de transcrição.

### 3. Detecção de Silêncio e Duração (Lógica Temporal)
*   **Análise de RMS:** Se o volume for muito baixo (`RMS < 0.05`), é considerado silêncio.
*   **Regra de Negócio (Duração):**
    *   **0 - 2.9s:** `FALHA DE SINAL / REJEIÇÃO` (Queda imediata)
    *   **3.0 - 9.0s:** `CLIENTE MUDO / DELAY` (Silêncio de espera)
    *   **+9.0s:** `LINHA PRESA / PROBLEMA TÉCNICO` (Silêncio prolongado anormal)

### 4. Detecção de Tons e Beep (Refinada)
*   **Técnica:** FFT com limiares rígidos.
*   **Melhoria:** Exige picos espectrais 600x maiores que a média e magnitude absoluta > 15.0 para evitar confundir chiado de linha com sinais de máquina.

### 5. Transcrição e Padrões (Sistema Híbrido Avançado)
*   **Engine:** `faster-whisper` (Modelo `small`).
*   **Filtro de Alucinações (Blacklist):** Remove frases fantasmas geradas pelo Whisper em silêncio (ex: "Legendas pela comunidade..."), corrigindo falsos positivos de Máquina.
*   **Busca Semântica (RAG - Novo):**
    *   Utiliza um banco vetorial (`vector_store.json`) com embeddings de chamadas históricas.
    *   Se a transcrição atual tiver >90% de similaridade semântica com um padrão conhecido, classifica imediatamente como `ATENDIMENTO DE PADRÃO CONHECIDO`, dispensando a IA cara.
*   **Busca Exata:** Verifica se a transcrição bate com frases exatas (CSV).
*   **Palavras-Chave:** Busca gatilhos clássicos ("deixe seu recado").

### 6. Análise Contextual com LLM (Google Gemini) - *Opcional*
*   Se o sistema local (Sinal + RAG) não tiver certeza, envia para a IA.
### 7. Inteligência Avançada: Few-Shot RAG + Normalização
Para aumentar a precisão em casos ambíguos ("Limbo"), o sistema utiliza duas técnicas de estado da arte:

1.  **Few-Shot RAG (Contexto por Exemplo):**
    *   Antes de pedir para a IA classificar, o sistema consulta o banco vetorial (`vector_store.json`).
    *   Se encontrar chamadas históricas similares (ex: mesmo padrão de silêncio ou texto quebrado "..."), ele injeta esses exemplos no prompt do Gemini.
    *   *Exemplo de Prompt Gerado:* "IA, analise este áudio. Note que no passado, casos parecidos com este texto '...' foram classificados como LINHA PRESA. Use isso como guia."

2.  **RAG de Metadados (Metadata-Aware):**
    *   Além do texto, a IA agora recebe dados físicos do sinal: **Duração (segundos)**.
    *   Isso permite que a IA distinga, por exemplo, um "Silêncio de 3s" (Falha) de um "Silêncio de 40s" (Linha Presa), mesmo que a transcrição seja idêntica ("...").

3.  **Normalização de Saída (De-Para):**
    *   Independente se a detecção foi via Sinal, RAG ou IA, o resultado final é sempre mapeado para uma das **5 Categorias Canônicas**:
        1.  `ligação muda` (Inclui Falha de Sinal, Rejeição, RMS < 0.002)
        2.  `cliente mudo` (Inclui Delay, Linha Presa, RMS > 0.002 sem fala)
        3.  `atendimento de maquina` (Secretária, Correio de Voz)
        4.  `anúncio_da_operadora` (Num inexistente, Fora de área)
        5.  `atendimento de padrão conhecido` (Match exato com banco de dados) 

### 8. Resiliência e Alta Disponibilidade (Novo)
O sistema foi desenhado para operar 24/7 com custo zero, utilizando estratégias de tolerância a falhas:

*   **Rotação de Chaves Gemini:** O sistema alterna automaticamente entre múltiplas API Keys configuradas (`GEMINI_API_KEY`, `GEMINI_API_KEY_2`, etc.) se detectar erro de cota (429).
*   **Fallback Automático (Groq/Llama 3):** Se todas as chaves do Google falharem (congestionamento global), o sistema aciona automaticamente a API da **Groq** (usando o modelo `llama3-8b`) para garantir que a classificação não pare.
*   **Backoff Exponencial:** Em caso de erro, o sistema aguarda progressivamente (4s, 8s, 16s...) antes de tentar novamente ou trocar de provedor.

---

## 🛠️ Instalação e Dependências

Instale os pacotes necessários:
```bash
pip install -r requirements.txt
# Dependências chave: faster-whisper, numpy, librosa, google-genai, python-dotenv, tenacity, webrtcvad
```
*Nota: Requer `ffmpeg` instalado no sistema operacional.*

## 🚀 Como Usar

### Classificação Inteligente (Recomendado)
Usa o wrapper `SmartCallClassifier` que gerencia API e Retries.

```bash
python classifier_llm.py --input pastas/minhas_gravacoes --output relatorios/meu_relatorio.csv --organize
```
*   `--organize`: Move os arquivos processados para pastas separadas por categoria final.

### Relatórios de Auditoria
O sistema gera automaticamente dois tipos de saída na pasta `relatorios/`:
1.  **CSV Bruto:** Contém todos os dados técnicos para integração com outros sistemas.
2.  **Excel Profissional (.xlsx):** Relatório executivo com Dashboard Gráfico e formatação condicional (Verde/Vermelho), pronto para entrega ao cliente ou auditoria humana.
    *   **Dashboard:** Gráfico de distribuição e métricas de volume.
    *   **Análise Detalhada:** Justificativa da IA para cada decisão.

### Validação Rápida (Sem IA)
Para testar apenas lógica de sinal (Beep, Mudo, Duração):

```bash
python validate_base_only.py
```

## 📊 Categorias de Saída

| Categoria | Descrição |
| :--- | :--- |
| **LIGAÇÃO MUDA** | Silêncio absoluto (RMS baixo). |
| **FALHA DE SINAL** | Queda imediata (< 3s). |
| **CLIENTE MUDO / DELAY** | Silêncio de duração média (3-9s) ou áudio com som de fundo mas sem fala. |
| **LINHA PRESA** | Silêncio longo (> 9s). |
| **ATENDIMENTO DE MÁQUINA** | Secretária eletrônica, Beep detectado + Texto de recado. |
| **ANÚNCIO DE OPERADORA** | "Número inexistente", "Fora de área". |
| **ATENDIMENTO DE PADRÃO** | Reconhecido por base histórica (CSV). |
| **IA: HUMANO** | Validado pela IA como interação humana real. |

---

## 🔄 Manutenção da Base de Conhecimento (Padrões Conhecidos)

A "inteligência histórica" do sistema reside na pasta `Audio de atendimento de padrão conhecido`. Para adicionar novos padrões (ex: Nova mensagem de "Caixa Postal Cheia" da Claro), siga este processo:

### 1. Adicionando Novos Padrões
1.  Obtenha o áudio ou a transcrição do novo padrão.
2.  Adicione a transcrição em um **arquivo CSV** dentro da pasta:
    *   Caminho: `Audio de atendimento de padrão conhecido/NOVOS_PADROES/novo_padrao.csv`
    *   Formato (CSV):
        ```csv
        Sentença
        "sua mensagem foi encaminhada para a caixa postal"
        "bem vindo a caixa postal claro"
        ```
3.  **Importante:** O nome da pasta ou do arquivo CSV será usado como o "Nome do Padrão" no relatório (ex: `novo_padrao`).

### 2. Reconstruindo o Índice (RAG)
Sempre que você adicionar novos CSVs, precisa atualizar o `vector_store.json` para que o sistema "aprenda" os novos dados.

Execute:
```bash
python rag_builder.py
```
*Saída Esperada:* `Indexado com sucesso! Salvo em vector_store.json`.

### 3. Melhoria Contínua (Loop de Feedback)
1.  Analise o **Relatório Excel** semanalmente.
2.  Filtre por `IA: ATENDIMENTO_MAQUINA` ou `IA: OUTRO` que tenham alta confiança.
3.  Copie as transcrições recorrentes dessas chamadas.
4.  Cole-as num CSV de "Novos Padrões" e rode o `rag_builder.py`.
5.  **Resultado:** Na próxima vez, essas chamadas serão classificadas instantaneamente como `atendimento de padrão conhecido` (Custo Zero de IA e 100% de Precisão).

---

## 🏗️ Estrutura de Arquivos e Scripts (Microserviços)

Para quem for manter ou evoluir o código, aqui está o guia de cada componente:

### Núcleo do Sistema
*   **`classifier_llm.py` (O Maestro):** Script principal. Gerencia a fila de arquivos, orquestra a chamada para a IA (Gemini), implementa a lógica de "Few-Shot RAG" e cuida da organização final das pastas. É quem você chama no terminal.
*   **`classifier.py` (O Operário):** Classe base (`CallClassifier`). Contém toda a matemática pesada: leitura de áudio (`ffmpeg`), detecção de RMS/Silêncio, FFT para Beeps, VAD e integração com o Whisper.
*   **`vector_store.json` (A Memória):** Banco de dados vetorial local. Armazena os embeddings de todos os padrões conhecidos.

### Módulos de Inteligência (RAG)
*   **`rag_builder.py` (O Treinador):** Lê os CSVs de padrões, gera embeddings novos na API e salva no JSON. Deve ser rodado sempre que houver novos padrões.
*   **`rag_search.py` (O Bibliotecário):** Módulo importado pelo classificador. Carrega o JSON na memória RAM e realiza a busca por similaridade de cosseno extremamente rápida.

### Ferramentas de Análise
*   **`generate_report.py` (O Analista):** Transforma o CSV bruto em um Excel rico com dashboards e cores.
*   **`analyze_signal_signatures.py` (O Cientista):** Script auxiliar para ler pastas de áudio e calcular estatísticas de RMS/Duração para calibrar os limiares do sistema.

---

## 📂 Onde colocar os arquivos?

### 1. Gravações para Análise (Input)
*   Você pode apontar para **qualquer pasta** do seu computador usando o argumento `--input`.
*   *Recomendação:* Crie uma pasta `entrada/` ou `to_process/` para organização.
*   O sistema processa recursivamente (entra em subpastas).

### 2. Novos Padrões Conhecidos (Input)
*   **Local:** Pasta `Audio de atendimento de padrão conhecido/`.
*   **Formato:** Crie subpastas (ex: `Audio de atendimento de padrão conhecido/NOVOS_ERROS_CLARO/`) e coloque arquivos `.csv` dentro com as frases.
*   **Ação:** Rode `python rag_builder.py` para efetivar.

### 3. Resultados e Relatórios (Output)
Os resultados são salvos em `relatorios/` e classificados em 3 níveis:
1.  **Organizacional:** Se usar `--organize`, os áudios `.wav` são copiados para pastas: `relatorios/ligação_muda/`, `relatorios/cliente_mudo/`, etc.
2.  **Técnico (.csv):** Log completo de cada arquivo, tempos, RMS e texto bruto. Útil para importar em Banco de Dados SQL.
3.  **Gerencial (.xlsx):** O "Relatório de Auditoria".
    *   *Aba Dashboard:* Visão macro para diretoria.
    *   *Aba Detalhes:* Para o analista humano validar as decisões da IA (com células coloridas para facilitar a leitura visual).

---
*Atualizado em: 2025-12-21*
>>>>>>> Incoming (Background Agent changes)
