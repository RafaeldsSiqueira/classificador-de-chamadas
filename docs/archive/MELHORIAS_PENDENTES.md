# Plano de Melhorias - Classificador (Próximo Turno)

## 🚨 Problema Identificado
Algumas chamadas que deveriam ser **"Atendimento de Padrão Conhecido"** (ou Humano) estão sendo classificadas como **"Ligação Muda"** (ou Falha de Sinal).
**Causa Provável:** O sistema penaliza gravações muito curtas (< 3 segundos) ou com volume ligeiramente baixo, classificando-as como "Falha de Sinal" antes mesmo de tentar transcrever ou verificar o banco de dados (RAG).

## 📝 Tarefas para Amanhã

### 1. Ajuste de Ordem de Processamento (Crítico)
- [ ] **Deslocar a verificação de Duração (< 2.5s) para DEPOIS da transcrição.** 
    - Atualmente, se durar menos que 2.5s, ele assume "Falha" se o audio for considerado "silêncio" (RMS < 0.005) ou se não tiver texto "confiável".
    - Precisamos garantir que, se houver um **RAG MATCH** forte, ele ignore a regra de duração ou silêncio.

### 2. Refinamento de "Ligação Muda" vs "Humano"
- [ ] **Revisar Threshold de Silêncio:** O RMS de corte (0.005) pode estar ignorando vozes baixas.
- [ ] **Filtro de "Alucinação" do Whisper:**
    - O sistema apaga o texto se RMS < 0.05. Isso é muito alto para algumas linhas VoIP ruins.
    - Baixar esse threshold ou usar a confiança do Whisper (avg_logprob) em vez do volume bruto.

### 3. Validação
- [ ] Criar um script de teste específico com esses "áudios curtos problemáticos" para garantir que a correção funcione sem reintroduzir ruído/alucinações.

### 4. Auditoria Humana e Retroalimentação (Novo)
- [ ] **Coluna de Transcrição no Excel:** Garantir que a coluna `transcricao` esteja bem formatada e visível no relatório Excel final (já implementado no código, mas validar visibilidade).
- [ ] **Workflow de Novos Padrões:** Criar um processo simples para pegar as transcrições validadas pelos humanos (na coluna do Excel) e promovê-las para a base do RAG (`vector_store.json`).
    - *Objetivo:* Usar a auditoria humana para ensinar o sistema, transformando "Padrões Desconhecidos" em "Padrões Conhecidos" automaticamente.

### 5. Refinamento: Anúncio de Operadora vs Humano
- [ ] **Problema:** Mensagens de operadora (Early Media, antes do 200 OK) estão sendo confundidas com "Atendimento Humano".
- [ ] **Ação:** 
    - Revisar as heurísticas de "Humano" para garantir que saudações genéricas (ex: "Olá...") seguidas de mensagens de erro não sejam classificadas como humano.
    - Adicionar mais gatilhos de texto para "Anúncio de Operadora".
    - Garantir que a classificação "Anúncio de Operadora" tenha precedência sobre "Humano".

---
*Gerado automaticamente com base na análise do dia 24/12.*
