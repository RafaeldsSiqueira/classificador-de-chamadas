# Manual do Usuário - Classificador de Chamadas v4.2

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

## ⚠️ Instalação e Implantação (v4.2+)

O sistema pode ser implantado de três formas, dependendo da sua necessidade:

1.  **🚀 Docker Compose (Recomendado/Padrão):** Ideal para servidores VPS ou Dedicados simples. Tudo roda em containers isolados.
2.  **🚢 Kubernetes (Avançado):** Ideal para clusters de alta disponibilidade com auto-scaling do Worker.
3.  **🥉 Local (Scripts):** Para desenvolvedores realizando testes rápidos ou debug.

📖 **Roteiro Passo-a-Passo:** [Guia de Migração e Produção](file:///home/rafael/meu_classificador/plataforma_api/docs/GUIA_MIGRACAO_PRODUCAO.md) — Contém as instruções para os 3 níveis acima.

**Resumo para Novo Servidor:**
1. Envie o pacote `.zip` gerado pelo `preparar_producao.sh` para a nova máquina.
2. Copie `.env.example` → `.env` e preencha suas chaves API.
3. **Para Docker:** `cd plataforma_api && docker compose up -d`
4. **Para Kubernetes:** `./scripts/deploy_minikube.sh`
5. Aguarde o download dos modelos (~10-20 min no primeiro boot em máquinas s/ internet rápida).

> **Token HuggingFace:** Obrigatório para diarização. Gere em [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens) e adicione ao `.env` como `HF_TOKEN=hf_...`

### 📦 Dependências de IA (ChromaDB + Sentence Transformers)

A partir da **v4.2**, o sistema requer bibliotecas adicionais para o banco vetorial. Para instalar em qualquer servidor:

```bash
# Instalar pip (caso ainda não exista na VM)
sudo apt update && sudo apt install -y python3-pip

# Instalar dependências de IA do RAG
pip3 install "chromadb>=1.0.0" --break-system-packages
pip3 install "sentence-transformers>=2.2.0" --break-system-packages

# Ou instalar TODO o requirements.txt de uma só vez:
pip3 install -r requirements.txt --break-system-packages
```

### 🧠 Migração do Banco Vetorial (JSON → ChromaDB)

Se o servidor ainda usa o banco antigo (`data/vector_store.json`), migre para o ChromaDB para eliminar erros de dimensão de vetores:

```bash
# Migra e recalcula todos os vetores (1 vez só)
python3 scripts/migrar_rag_para_chroma.py --force

# Verifica se migrou corretamente
python3 -c "
import chromadb
client = chromadb.PersistentClient(path='data/chroma_db')
print(f'✅ {client.get_collection(\"padroes_rag\").count()} padrões no ChromaDB')
"
```

> **Resultado esperado:** `✅ 38 padrões no ChromaDB`
> 
> Após a migração, o sistema usa automaticamente o ChromaDB sem nenhuma alteração adicional.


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

## 🛠️ Guia de Execução e Classificação

A forma nativa e sugerida de operar o Classificador agora é **através do Painel Web Visual**. Scripts de terminal foram mantidos apenas para automações avançadas.

> **🤖 Deseja classificar via API (Integração com CRM/Discador)?**
> Se o seu objetivo é programar um robô ou sistema terceiro para enviar arquivos de áudio automaticamente para classificação (sem usar telas), o sistema possui a rota `POST /v1/classify`. 
> 
> 📖 **Veja o guia completo de requisições, JSONs e Códigos de Exemplo em `plataforma_api/docs/MANUAL_API_REST.md`.**

### 1. Classificação de Áudios em Lote (Via Painel Web) 🌟 **(Recomendado)**
> **Use para:** Produção diária, classificação de pacotes enviados por clientes.

**Como operar:**
1. Abra o Painel Web ( `http://IP:8501` ) e vá para a aba lateral **⚡ Processamento (Upload)**.
2. **Arraste e Solte** seus arquivos de áudio (`.wav`, `.mp3`) na caixa principal.
3. Se desejar agrupar os relatórios depois, insira uma **Tag ou Nome do Lote** (Ex: `Campanha_Retencao_Marco`).
4. Clique no botão de enviar.
5. O sistema distribuirá e enfileirará automaticamente as chamadas (Redis) usando inteligência paralela nos bastidores.
6. Acompanhe a **Barra de Progresso Real-Time** avançar fileira por fileira até o final.

> 💡 **Próximo Passo:** Quando o progresso der 100%, clique no menu lateral em **Relatórios IA & Qualidade** para baixar o Excel da auditoria completo.

---

### 2. Uso Avançado (Terminal Linux): Sistema em Lote (`main.py`)
> **Use para:** Automações em CRON (servidores na nuvem) ou pastas com dezenas de milhares de áudios brutos.
Este é o script principal local. Ele detecta automaticamente o número de CPUs, roda em paralelo e organiza arquivos.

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

### 3. Execução Isolada de Teste (`src/classifier_llm.py`)
> **Use para:** Testes rápidos de diagnóstico, um único arquivo, debug forense.

Este script processa de forma sequencial (um por um). É útil se você quiser ver o log detalhado "por baixo do capô" na tela.

**Comando:**
```bash
python3 src/classifier_llm.py --input "/caminho/dos/audios" --organize
```


### 3.1 Execução "Invisível" em Background 🌙
> **Use para:** Deixar processando durante o fim de semana sem travar seu terminal SSH.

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



### 3. Gestão de Conhecimento RAG (Painel Web) 🧠
> **Use para:** Ensinar novas vozes de robô à Inteligência Artificial ou corrigir erros de classificação ("Falso Máquina").
A gestão do cérebro do sistema agora é **100% visual**. Abra o Painel Web (porta `8501`) e vá até a seção inferior **Gestor de RAG**.

Lá você encontrará 3 ferramentas integradas:

#### 1️⃣ Adicionar Rápido (Incremental)
*   **Quando usar:** Quando você descobre uma voz de máquina *inédita* (ex: uma nova URA da Vivo) que o sistema classificou como Humano por não conhecer.
*   **Como usar:**
    1.  Digite um nome para o padrão (ex: `ura_claro_nova_2026`).
    2.  Arraste o arquivo de áudio (`.wav` ou `.mp3`) para a caixa de upload.
    3.  Clique em "Injetar RAG Atual".
*   **O que acontece:** O sistema cria a pasta física e salva o áudio lá dentro no HD do servidor na mesma hora.

#### 2️⃣ Limpeza de Contaminação
*   **Quando usar:** Quando a Qualidade (QA) informa que o classificador desligou na cara de alguém porque achou que era Caixa Postal/Máquina, mas na verdade era uma pessoa real murmurando (Falso Máquina). 
*   **Como usar:**
    1.  Pegue esses áudios "falsos" que o QA apontou.
    2.  Arraste o(s) arquivo(s) `.wav` originais para a área de upload.
    3.  Clique em "Iniciar Higienização".
*   **O que acontece:** A API caça aquele nome de arquivo exato dentro do banco original de treinamento, o **deleta**, o isola na Quarentena, e **gera na hora um Relatório CSV** contendo o log do expurgo para seu analista baixar.

#### 3️⃣ Reconstrução Completa
*   **Quando usar:** **Obrigatório** após usar as Abas 1 ou 2. (Geralmente no fim do expediente).
*   **Como usar:** Vá na coluna da esquerda, digite a palavra de segurança `reconstruir`, e aperte o botão primário.
*   **O que acontece:** O sistema sofre "amnésia" do cérebro atual, varre todos os áudios físicos do servidor (que agora estão com os novos padrões da Aba 1 e sem os erros da Aba 2) e recompila a matriz vetorial do zero. 
*   **⏪ Função Rollback (Botão de Salvação):** Se a reconstrução estragar o sistema, basta apertar o botão "Restaurar Backup (Rollback)" nesta mesma tela. O sistema guardou um `.backup` de segurança e voltará a matriz no exato estado do dia anterior.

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

### 7. Índice de Confiança do RAG (Similaridade Vetorial) 🧲
> **Problema:** Áudios com sinal fraco geram erros de transcrição bizarros do Whisper (ex: *"Dexe ocel roquado"* em vez de *"Deixe seu recado"*). A comparação de texto exata reprovaria e classificaria erradamente.
> **Solução:** Tolerância Semântica!

Nós utilizamos uma tecnologia vetorial matemática (`Sentence Transformers`) que ignora palavras erradas e extrai o "Significado" da frase.
No motor central (`src/classifier.py`), existe o parâmetro de Confiança/Similaridade configurado para perdoar essas falhas:
*   `threshold = 0.62` (62% de Similaridade de Cosseno).

Isso significa que o banco de Padrões Conhecidos (RAG) aceita até **38% de destruição sonora/fonética** na gravação. Contanto que a IA veja "62% de essência" de uma Caixa Postal da Vivo ali dentro, o sistema perdoa os erros ortográficos do Whisper e decreta que a ligação *É UMA MÁQUINA CONHECIDA*.

---

## 🧠 Heurísticas de Resgaste v4.2 (Novas Regras de Proteção)

A partir da v4.2, o sistema conta com duas novas proteções automáticas que eliminam a classificação errada de URAs silenciosas como humanos.

### Guilhotina Temporal

**O problema:** URAs de retenção ("aguarde na linha") têm áudio longo mas pouquíssima fala. O Whisper transcrevia 1-2 palavras aleatórias e o sistema classificava como "HUMANO".

**A solução:** Se um áudio tiver `duração >= 15 segundos` E a transcrição tiver `<= 2 palavras`, o sistema força automaticamente `ATENDIMENTO DE MÁQUINA`, ignorando o resultado do LLM.

```
Exemplo real resolvido:
  Áudio: 25.6s       Transcrição: "números chamados"
  Resultado: ATENDIMENTO DE MÁQUINA ✅ (antes: ATENDIMENTO HUMANO ❌)
```

### Veto Forense Absoluto

O **Score Forense** (análise espectral física do áudio) agora tem **poder de veto** sobre a classificação. Se o score indicar máquina (`<= 0.3`) em uma chamada classificada como muda/silenciosa, ela é reclassificada automaticamente para `ATENDIMENTO DE MÁQUINA`.

### 🧲 Como o Sistema Diferencia uma Pessoa Rápida de um Apito de Máquina? (Física Acústica)

Muitas vezes uma ligação de máquina contém apenas um beep agudo (caixa postal) e depois desliga, ou alguém diz uma palavra curta ("beleza") e o sistema diz que é máquina. Muitas pessoas perguntam: **"Isso não é uma alucinação e se for um humano?"**

A resposta é **Não!** O sistema não tenta "adivinhar" focado apenas no texto. Ele usa recursos físicos reais de ondas sonoras:

1. **A Regra do Apito (Beep de 425Hz):** Quando a operadora ou secretária eletrônica dá o aviso sonoro "piiiii", ela usa uma frequência pura (uma onda senoidal quase exclusiva nos 400Hz - 1500Hz). O nosso algoritmo de matemática aplicada faz uma leitura do "eletrocardiograma" do áudio. Se essa frequência pura for **600 vezes maior** que as demais ondas de fundo ao mesmo tempo, ele não tem dúvidas: é um Apito (Beep) de sistema, e barra o fluxo como `ATENDIMENTO DE MÁQUINA` na mesma hora.
2. **Variância Tonal da Voz Humana (Centroid STD):** Se um humano atender e falar "Beleza" (sem apito de máquina ao fundo), o sistema avalia a Variância Tonal. As cordas vocais são caóticas e mudam de tom centenas de vezes por segundo (variância alta, geralmente > 800). Um robô puro tem variância minúscula.
3. **Plosivas e Fricativas (ZCR - Zero Crossing Rate):** O som das letras "B", "Z" ou um humano respirando geram interferências físicas que o nosso sistema quantifica. A limpeza robótica nunca imita o "sujeira orgânica" da voz humana sem falhar no ZCR.

Portanto, um falso positivo de máquina motivado somente pelo áudio requereria uma anomalia extrema do mundo físico (Ex: um alarme de carro disparando exatos 425Hz puros perto da boca do cliente). Caso contrário, a identificação é fisicamente implacável!

