# Manual do Usuário - Classificador de Chamadas

Este documento explica como ler e interpretar os dados gerados pelo sistema de classificação de chamadas.

## Glossário das Colunas do Relatório (CSV e Excel)

Abaixo está o significado de cada coluna técnica que pode aparecer nos relatórios de auditoria:

| Coluna | Significado | Exemplo / Detalhe |
| :--- | :--- | :--- |
| **arquivo** | Nome do arquivo de áudio processado. | `gravacao_123.WAV` |
| **"CLIENTE MUDO"** | 🔇 **É HUMANO??** (Atendeu mas não falou. Tratar como mudo) |
| **"LIGAÇÃO MUDA"** | 🔇 **É ROBÔ** (Silêncio, Ruído ou Linha Travada) |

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

## ⚠️ Instalação e Migração para Novo Servidor

Se você precisar **reinstalar o sistema** ou **mudar de servidor**, siga o guia completo:

📖 **`plataforma_api/docs/GUIA_MIGRACAO_PRODUCAO.md`** — Passo a passo completo de instalação com Docker.

**Resumo rápido:**
1. Clone o repositório na nova máquina
2. Copie `.env.example` → `.env` e preencha suas chaves
3. `cd plataforma_api && docker compose up -d`
4. Aguarde o download dos modelos (~10-20 min no primeiro boot)

> **Token HuggingFace:** Obrigatório para diarização. Gere em [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens) e adicione ao `.env` como `HF_TOKEN=hf_...`

---

## 🖥️ Painel de Operação (Streamlit Dashboard) — v4.0+

A partir da **v4.0**, o sistema possui um **painel web** que substitui os scripts de terminal para operação diária.

### Como Acessar
```
http://IP_DO_SERVIDOR:8501
```

### O que você pode fazer no Painel

| Aba | O que faz |
|-----|----------|
| **📊 Dashboard** | Gráficos de distribuição por categoria, top padrões RAG |
| **⚡ Processamento** | Upload de lotes de áudios via interface web |
| **🎧 Auditoria** | Player de chamadas com transcrição e classificação |
| **📈 Relatórios** | Gerar e baixar Excel completo (`.xlsx`) com um clique |

### Quando usar o Painel vs Terminal

| Situação | Usar |
|----------|------|
| Operação diária, upload de lotes | **Painel Web** (:8501) |
| Manutenção RAG, limpeza de padrões | **Terminal** (scripts/*.py) |
| Integração com CRM/Discador | **API REST** (:8000/docs) |
| Relatório executivo | **Painel Web** → aba Relatórios |

> **Documentação da API REST:** `plataforma_api/docs/MANUAL_API_REST.md`

---

## 🛠️ Guia de Execução e Ferramentas

O sistema possui diferentes scripts para diferentes necessidades. Abaixo explicamos quando usar cada um.

### 1. Sistema Completo em Lote (`main.py`) **(Recomendado)**
> **Use para:** Produção, pastas grandes, uso diário.
Este é o script principal. Ele detecta automaticamente o número de CPUs, roda em paralelo (rápido), organiza arquivos e gera relatórios Excel com Dashboard.

**Comando:**
```bash
python3 main.py --pasta "/caminho/dos/audios" --organize
```

**Exemplo Real:**
```bash
python3 main.py \
  --pasta "/home/rafael/gravações para analise/gravacoes_sereduc1-pbx/tmp/serduc" \
  --organize
```

**Opções Úteis:**
*   `--pasta`: Caminho dos áudios.
*   `--organize`: Cria pastas separadas por classificação.
*   `--resume`: Continua de onde parou (se cair a luz/internet).

**Como Recuperar (Se der erro ou cair a luz):**
1.  Vá na pasta `relatorios/` e veja o arquivo CSV mais recente (ex: `resultado_lote_20260211.csv`).
2.  Rode de novo apontando para ele:
    ```bash
    python3 main.py \
      --pasta "/mesma/pasta/de/antes" \
      --resume "relatorios/resultado_lote_20260211.csv"
    ```

### 2. Execução Simples (`src/classifier_llm.py`)
> **Use para:** Testes rápidos, um único arquivo, debug.

Este script processa de forma sequencial (um por um). É útil se você quiser ver o log detalhado de cada arquivo na tela.

**Comando:**
```bash
python3 src/classifier_llm.py --input "/caminho/dos/audios" --organize
```


### 2.1 Execução em Background (Longo Período) 🌙
> **Use para:** Deixar rodando durante a noite ou fins de semana sem travar seu terminal.

Se você tem muitos arquivos (ex: +10.000), use o comando `nohup` para que o processo continue rodando mesmo se você fechar o terminal ou sua conexão cair.

**Como Rodar:**
```bash
nohup python3 src/classifier_llm.py \
  "/caminho/dos/audios" \
  --output "relatorios/relatorio_grande.csv" \
  > logs/processamento.log 2>&1 &
```

**Como Monitorar:**
Você não verá nada na tela. Para acompanhar o progresso, use o comando `tail` no arquivo de log criado:
```bash
tail -f logs/processamento.log | grep -v "RuntimeWarning"
```
*(Para sair do monitoramento, aperte `Ctrl + C`. O robô continuará rodando)*.

**Como Parar (Se precisar):**
1.  Descubra o ID do processo: `ps aux | grep classifier`
2.  Mate o processo: `kill -9 <NUMERO_DO_PID>`



### 3. Manutenção do RAG (`scripts/reconstruir_rag.py`)
> **Use para:** Atualizar a memória do sistema quando receber novos exemplos de anúncios de operadora.

**Como funciona a pasta de exemplos:**
Os áudios aprendidos ficam em: `Audio de atendimento de padrão conhecido/<nome_do_padrao>/`.
*   **Adicionar Novos:** Basta criar uma nova pasta lá (ex: `padrao_novo_vivo`) e colar os áudios `.wav` dentro dela. Não precisa apagar os antigos! O sistema vai ler **tudo** o que estiver lá (novos e antigos) e reconstruir a memória completa.

**Comando:**
```bash
python3 scripts/reconstruir_rag.py
```
*Isso atualiza o arquivo `vector_store.json`, que é o cérebro do sistema.*

### 4. Auditoria de Padrões (`scripts/limpar_padroes_humanos.py`)
> **Use para:** Faxina (Remover humanos infiltrados).

Se você desconfia que na pasta `Audio de atendimento de padrão conhecido` tem gravações de **pessoas reais** misturadas com robôs (o que estragaria a classificação), use esta ferramenta.

**Como funciona:**
1.  O script analisa os arquivos da pasta de padrão indicada.
2.  Se identificar um humano, **REMOVE** o arquivo da pasta original.
3.  **MOVE** para uma pasta de quarentena: `quarentena_humanos/<nome_do_padrao>/`.

**Comando:**
```bash
python3 scripts/limpar_padroes_humanos.py padrao983
```
*(Substitua `padrao983` pelo nome da pasta que você quer auditar)*.

*(Substitua `padrao983` pelo nome da pasta que você quer auditar)*.

### 5. Limpeza em Massa (`scripts/mass_cleanup.py`) 🌪️
> **Use para:** Fazer uma faxina geral em **todas** as pastas de robôs conhecidos de uma vez.

Esta é a ferramenta principal para limpeza periódica. Ela:
1.  Lê a lista de 30+ padrões que costumam ter ruído.
2.  Carrega a IA uma única vez (economia de tempo).
3.  Processa pasta por pasta automaticamente.
4.  Aplica o **Tira-Teima (v3.8)** para resgatar humanos falsamente classificados como robôs.

**Comando (Simulação):**
```bash
python3 scripts/mass_cleanup.py --dry-run
```
*Mostra o que seria feito sem mover nada.*

**Comando (Real):**
```bash
python3 scripts/mass_cleanup.py
```
*Move os arquivos humanos para a pasta `quarentena_humanos`.*

### 6. Recuperação de Chaves em Outro PC
> **Segurança:** As chaves API não estão visíveis no GitHub, mas enviamos um "cofre" criptografado.

Se você baixar este projeto em outro computador, rode:
```bash
./scripts/liberar_chaves.sh
```
Isso perguntará a senha e restaurará o arquivo `.env` com suas chaves.
*Senha Padrão:* `meu_classificador_recuperar_2026`

### 6. O Ciclo de Melhoria Contínua (Ouro) 💎
> **Frequência:** Semanal
> **Objetivo:** Ensinar o sistema a reconhecer novas vozes de operadoras.

O sistema não sabe tudo. Padrões novos surgem. **Os áudios mais valiosos são aqueles que ele ERROU ou ficou em dúvida.**

**O Processo:**

1.  **Auditoria:** Olhe o relatório da semana e filtre por:
    *   Arquivos "ATENDIMENTO HUMANO" muito curtos (< 4s).
    *   Classificações duvidosas.
2.  **Garimpo:** Escute alguns. Achou uma nova voz de operadora ("Sua chamada está sendo encaminhada...")?
3.  **Captura:**
    *   Copie esse arquivo para: `Audio de atendimento de padrão conhecido/nova_voz_tal/`
4.  **Treino:**
    *   Rode: `python scripts/reconstruir_rag.py`

Pronto! Na próxima, ele acerta. É assim que o sistema fica imbatível.

---

## ⚠️ Notas Técnicas e Atualizações (v3.5 - 07/02/2026)

Esta seção documenta as alterações recentes na lógica de detecção de "Ligação Muda" para recuperar atendimentos de máquina com baixo volume ou frases curtas.

### 1. Ajuste de Sensibilidade (Estratégia Dual-Pass)
Para equilibrar a detecção de vozes muito baixas sem aumentar alucinações de ruído, implementamos uma **Transcrição de Dupla Passagem** (Dual-Pass Strategy):

1.  **Passagem 1 (Segura):** O sistema tenta transcrever com o filtro de voz (VAD) **ATIVADO**. Isso funciona para 95% dos casos e previne que ruído vire texto falso ("Legenda por...").
2.  **Passagem 2 (Resgate):** Se a primeira tentativa não gerar nada (silêncio) e o áudio tiver características de "fala abafada" (baixo volume), o sistema tenta novamente com o filtro de voz **DESATIVADO**. Isso "salva" mensagens que o filtro cortou erroneamente (como "Boa noite... deixe seu recado").

Com isso, garantimos a segurança contra alucinações (Passagem 1) e a sensibilidade máxima de resgate (Passagem 2).

### 2. Filtro Anti-Alucinação Estrito
Com a maior sensibilidade, o Whisper pode "alucinar" (inventar frases) em áudios de ruído puro. Para combater isso:
*   **Lista de Bloqueio:** Frases como "Legenda por...", "Tchau tchau", "Obrigado por assistir" são bloqueadas imediatamente.
*   **Lista de Resgate (Whitelist):** Se a transcrição contiver palavras-chave vitais (`deixe`, `recado`, `mensagem`, `caixa postal`), ela é **salva** como "ATENDIMENTO DE MÁQUINA", mesmo que contenha trechos alucinados, pois a presença dessas palavras confirma a natureza da chamada.

### 3. Novos Padrões de Máquina (Regras de Dicionário)
Foram adicionadas regras para classificar como "ATENDIMENTO DE MÁQUINA":
*   **"Beleza":** Quando o áudio contém apenas essa palavra (comportamento comum de bots de teste/spam).
*   **"Deixe-se" / "Deixa só":** Variações comuns de transcrição incorreta para "Deixe seu recado".

> **⚠️ Importante:** Estas regras agora são **subordinadas** ao Filtro Forense. Se o sistema detectar voz humana (diálogos, sobreposição), ele **igora** a regra do "Beleza" e manda para a IA decidir.

### 4. Filtro Forense Universal (v3.6 - 15/02/2026) 🛡️
Para evitar que mensagens de robô "contaminadas" com fala humana (ex: atendente entra na linha depois do robô) sejam classificadas erroneamente como "Máquina", implementamos o **Filtro Forense Prioritário**:

1.  **Analisa Primeiro:** Antes de aceitar qualquer padrão conhecido (RAG) ou regra automática.
2.  **Critério:** Se o áudio tem mais de 10 segundos, o sistema roda uma análise de "Diarização" (separação de vozes).
3.  **Veto de Humano:** Se detectar características humanas fortes (múltiplos falantes, sobreposição de voz, tom emocional), o sistema **BLOQUEIA** a classificação automática de "Máquina" e força uma análise detalhada pela Inteligência Artificial.
    *   *Objetivo:* Garantir que nenhum humano seja descartado acidentalmente, mesmo que fale frases parecidas com robô ("Alô, quem fala?").

### 5. Reconstrução do RAG (Fase 4 - Pós-Limpeza) 🏗️
Após limpar os "Humanos Infiltrados" com o script `mass_cleanup.py`, é necessário **reconstruir o cérebro do sistema** para que ele esqueça os erros do passado.

**Passo a Passo:**
1.  Garanta que a limpeza terminou (verifique se os arquivos errados foram movidos para `quarentena_humanos`).
2.  Rode o reconstrutor:
    ```bash
    python3 scripts/reconstruir_rag.py
    ```
3.  **O que acontece:** O sistema lê apenas os arquivos que *sobraram* (os corretos) e cria um novo índice `vector_store.json`.
### 6. Refinamento Automático "Tira-Teima" (v3.8 - 16/02/2026) 🧠
O sistema agora possui uma etapa extra de inteligência para **resgatar humanos categorizados como robôs**.

**O Problema:** 
Robôs falam frases longas. Humanos às vezes também ("Oi, gostaria de falar com o fulano..."). A análise física (espectro) às vezes confunde os dois.

**A Solução (Tira-Teima Integrado):**
Ao limpar os padrões, se o sistema classifica algo como "ROBÔ" mas percebe características humanas suspeitas (perguntas curtas como "oi?", "alô?" ou diálogos longos), ele **PÁRA** e pede uma segunda opinião para a Inteligência Artificial (LLM).

**Resultado:**
Isso recupera cerca de **15-20%** de chamadas humanas que seriam descartadas incorretamente, sem que você precise fazer nada. O processo é automático dentro da limpeza em massa.
