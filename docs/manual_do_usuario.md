# Manual do Usuário - Classificador de Chamadas

Este documento explica como ler e interpretar os dados gerados pelo sistema de classificação de chamadas.

## Glossário das Colunas do Relatório (CSV e Excel)

Abaixo está o significado de cada coluna técnica que pode aparecer nos relatórios de auditoria:

| Coluna | Significado | Exemplo / Detalhe |
| :--- | :--- | :--- |
| **arquivo** | Nome do arquivo de áudio processado. | `gravacao_123.WAV` |
| **classificacao** | A categoria final definida pelo sistema. | `CLIENTE MUDO`, `ATENDIMENTO HUMANO` |
| **is_beep** | Indica se foi detectado sinal de *bip* (caixa postal) no áudio. | `True` (Sim), `False` (Não) |
| **transcricao_original** | O texto exato que o sistema "ouviu" na gravação. | "Alô, quem fala?", "Deixe seu recado..." |
| **num_speakers** | Quantidade de vozes diferentes detectadas (Diarização). | `1` (só um falando), `2` (diálogo), `0` (silêncio) |
| **trocas_turno** | Quantas vezes a "vez de falar" alternou. | Um número alto indica conversa fluida/interativa. |
| **metodo** | Qual inteligência foi usada para classificar. | `RAG` (histórico), `LLM` (IA Generativa), `Regra` (Sinal) |
| **confianca_rag** | Grau de certeza da comparação com o histórico (0 a 1). | `0.95` (Certeza quase absoluta), `0.60` (Dúvida) |
| **padrao_identificado** | Qual padrão histórico foi reconhecido. | Se o sistema lembrou de um caso antigo igual. |
| **candidato_rag** | O texto do caso antigo que foi considerado similar. | Usado para auditoria de "por que o sistema decidiu isso?". |
| **duracao** | Tempo total da gravação em segundos. | `4.5` (4 segundos e meio) |
| **rms** | Volume médio do áudio. Ajuda a diferenciar mudo de fala. | Valores muito baixos (<0.01) indicam silêncio total. |

---

## Como Interpretar os Resultados

### 1. Classificação
É a coluna mais importante. Ela diz o resultado final. O sistema usa cores no Excel para facilitar:
- 🔴 **Problemas**: `LIGAÇÃO MUDA`, `FALHA DE SINAL`
- 🟡 **Máquina**: `ATENDIMENTO DE MÁQUINA`, `ANÚNCIO DE OPERADORA`
- 🟢 **Sucesso/Humano**: `ATENDIMENTO HUMANO`, `ATENDIMENTO DE PADRÃO CONHECIDO`

### 2. Por que foi classificado assim?
Se tiver dúvida, olhe a coluna **detalhes** ou **metodo**:
- Se for **RAG**, ele comparou com gravações antigas e achou algo igual.
- Se for **IA/LLM**, o "cérebro" do sistema analisou o contexto e decidiu.
- Se for **Regra**, foi baseada em duração ou silêncio (matemático).

### 3. Entendendo a "IA"
Se a coluna **metodo** mostrar `IA: ...`, significa que o áudio era complexo e o sistema usou inteligência artificial avançada para "ler" a transcrição e decidir, como um humano faria.

---

## ⚠️ Instalação e Migração (Nota Técnica)

Se você precisar **reinstalar o sistema** ou **mudar de servidor**, fique atento ao "Token da Hugging Face".

### O que é?
Para a funcionalidade de **Diarização** (saber quantas pessoas estão falando), o sistema baixa um modelo protegido chamado `pyannote`.

### Como configurar em novo servidor?
Você precisará adicionar seu token no arquivo `.env`:

1.  Crie uma conta gratuita em [huggingface.co](https://huggingface.co/settings/tokens).
2.  Gere um token do tipo "Read" (Leitura).
3.  Adicione no arquivo `.env`:
    ```bash
    HF_TOKEN=seu_token_que_começa_com_hf_...
    ```

> **Nota:** Se o sistema já está rodando, isso não é necessário, pois o modelo já está salvo no "cache" do computador.
