# 🏆 Relatório de Qualidade e Performance - 18/02/2026

## 1. Executive KPI Summary 📉

| KPI                                 | Valor | Status     |
| :---------------------------------- | :---- | :--------- |
| Taxa de Aproveitamento (Humanos/Úteis) | 15.4% | Ruim       |
| Taxa de Desperdício (Mudos/Máquinas) | 76.9% | Crítico    |
| Score de Qualidade do Mailing (0-10) | 2.0   | -          |

**Observação:** O cálculo da "Taxa de Aproveitamento" foi realizado como (Chamadas Humanas / Total de Chamadas) * 100. O cálculo da "Taxa de Desperdício" foi realizado como ((Chamadas de Máquina + Chamadas de Padrão Conhecido) / Total de Chamadas) * 100. A atribuição do "Score de Qualidade do Mailing" é uma avaliação qualitativa baseada na alta incidência de chamadas de máquina e falhas na classificação.

## 2. Análise de Desperdício Operacional 🗑️

A campanha apresentou um expressivo **76.9% de desperdício operacional**, composto por 10 chamadas classificadas como "ATENDIMENTO DE MÁQUINA" e 1 chamada como "ATENDIMENTO DE PADRÃO CONHECIDO". Este volume de chamadas improdutivas impacta diretamente a eficiência da operação, gerando custos desnecessários de telefonia e tempo ocioso dos agentes.

A diversidade nas transcrições das chamadas de máquina, como "alô", "alô? alô? alô, por gentileza", "nan", "amor?" e frases desconexas como "para a gente fazer fazer bem, fazer bem feito ficar na mão do mundo", sugere que a causa primária do desperdício **não é uma falha técnica nos troncos de telefonia**. Em um cenário de falha de tronco, esperaríamos um padrão mais consistente de ruído ou silêncio total, ou uma mensagem de erro específica da operadora.

Portanto, a hipótese mais provável é que o problema reside na **qualidade do mailing utilizado**. Um mailing com alta incidência de números inativos, caixas postais, ou até mesmo respostas automatizadas de serviços que não correspondem ao objetivo da campanha (como números de atendimento de bancos ou outras empresas que respondem automaticamente), resultam nesta alta taxa de chamadas classificadas como máquina. A baixa taxa de chamadas efetivamente atendidas por humanos (2 de 13, ou 15.4%) reforça essa conclusão.

## 3. Auditoria de Precisão (Falsos Positivos) 🎯

A análise das amostras guiadas com a classificação "HUMANO" revela uma preocupação significativa com a precisão do discador automático e/ou do sistema de classificação. Ambas as amostras marcadas como "HUMANO" demonstram características que podem ser questionadas em termos de eficiência e até mesmo em sua real classificação:

*   **Arquivo: 80004_01140241323_2025_10_27_12_21_10_244931636.WAV**
    *   **Transcrição:** "alô? alô? pois não? oi, tudo bem? oi, boa tarde, eu gostaria de te falar com o anderson pela milésima vez, não existe anderson nesse telefone, por favor, cancele isso eu vou solicitar a retirada do número"
    *   **Método:** Heurística
    *   **Análise:** A transcrição indica uma interação com um tom de frustração ("pela milésima vez", "cancele isso"). Embora pareça ser uma voz humana, a **repetitividade da mesma tentativa de contato e a negativa explícita do interlocutor em relação à existência do contato** levantam a questão: essa chamada foi efetivamente um contato produtivo? Ou foi mais uma tentativa de um número que não deveria mais ser discado? Se o discador automático classificou isso como "HUMANO" e atendeu o agente com essa expectativa, a eficiência foi comprometida. A insistência em um número onde o contato não existe é um desperdício.

*   **Arquivo: 60062_017996252397_2025_11_3_14_10_59_245845950.WAV**
    *   **Transcrição:** "alô. boa tarde, thiago alessandro se encontra? pode falar. contato é referente a essa parcela atrasada do seu veículo. consegue estar regularizando o pagamento hoje? moça, a quinta dia útil vai cair agora na quarta-feira, vou pagar na quarta. ok, vou estar colocando para o seu sistema, tá? obrigada. tá, no quinto dia útil agora já acerto essa parcela atrasada. ok, obrigada."
    *   **Método:** Heurística
    *   **Análise:** Esta chamada parece mais produtiva. No entanto, o **tom da resposta "moça, a quinta dia útil vai cair agora na quarta-feira, vou pagar na quarta" pode indicar uma resposta mais protocolar e menos engajada**, o que, em cenários de alta pressão, poderia ser similar a uma resposta automática, embora neste caso pareça ser uma confirmação de pagamento. A preocupação aqui é garantir que a classificação como "HUMANO" seja robusta e não classifique respostas padronizadas como engajamento genuíno, o que ainda assim pode levar a expectativas erradas.

A questão crucial é que **ambas as chamadas classificadas como "HUMANO" são de curta duração (0s), o que é altamente atípico para uma interação humana genuína**, mesmo que seja curta. Essa coincidência, aliada à natureza das transcrições, levanta uma forte suspeita de que o sistema de classificação pode estar **classificando incorretamente chamadas que deveriam ser tratadas como máquinas, inválidas ou que deveriam ter sido descartadas antes mesmo de serem atribuídas a um agente**. Isso destrói a eficiência do discador, pois o agente é apresentado a interações que não são produtivas.

## 4. Plano de Ação de Qualidade 📋

*   **[Ação 1 - Dados/Ingenharia] Revisar e Refinar Algoritmo de Classificação:** Priorizar a análise das chamadas classificadas como "HUMANO" com duração de 0s. É fundamental entender por que essas chamadas foram consideradas humanas e se há um padrão que indica um *bug* ou uma *heurística* inadequada no sistema de classificação. Investigar se a duração zero é uma falha de medição ou se as interações realmente foram instantâneas após a detecção de voz.
*   **[Ação 2 - Dados/Ingenharia] Implementar "Watchlist" para Números de Alto Desperdício:** Criar mecanismos para identificar e marcar números que consistentemente resultam em chamadas de máquina, caixas postais ou recusas explícitas. Estes números devem ser removidos do mailing em tempo real ou em bateladas frequentes.
*   **[Ação 3 - Dados/Operações] Validação Humana e Refinamento do Mailing:** Realizar uma auditoria manual extensiva em uma amostra maior de chamadas classificadas como "MÁQUINA" e "PADRÃO CONHECIDO" para identificar padrões que possam ser corrigidos no mailing (ex: prefixos de empresas, números de serviços automatizados).
*   **[Ação 4 - Operações/Dados] Definir Critérios de Produtividade Clara:** Reforçar com os agentes e a equipe de operações o que constitui uma "chamada útil" e uma "chamada desperdiçada" em termos de tempo de interação, engajamento e resultado. Avaliar se as chamadas classificadas como "HUMANO" estão realmente entregando o objetivo da campanha.

## 5. Auditoria de Amostras Específicas 🎧

Recomendo a audição imediata das seguintes amostras para validar falhas sistêmicas com impacto no negócio:

1.  **Arquivo: 80004_01140241323_2025_10_27_12_21_10_244931636.WAV**
    *   **Justificativa:** Classificada como HUMANO, mas com 0s de duração e transcrição indicando recusa explícita e frustração. Este caso é crítico para entender falhas no discador/classificador que podem estar gerando falsos positivos, consumindo tempo de agente em interações inúteis e desalinhadas com a eficiência operacional. Se o sistema não detecta que um contato não existe ou recusa ativamente, ele falha em proteger o agente.

2.  **Arquivo: 70074_011983123095_2025_10_27_12_59_23_244968130.WAV**
    *   **Justificativa:** Classificada como MÁQUINA (Beep), mas com transcrição "alô". É importante verificar se a heurística de "Beep" é suficientemente robusta. Se uma chamada apenas com "alô" está sendo descartada como máquina, pode ser um indicativo de que a sensibilidade para detecção de voz humana é baixa, potencialmente descartando contatos válidos e curtos que poderiam ser de interesse.

3.  **Arquivo: 70012_011914138801_2025_11_7_15_28_59_246496391.WAV**
    *   **Justificativa:** Classificada como MÁQUINA (Beep), com transcrição "nan". Este é um exemplo de "ruído" ou falha na transcrição que foi classificado como máquina. Se o sistema não consegue transcrever algo simples como "nan", pode haver problemas na qualidade do áudio de entrada ou no motor de Speech-to-Text, impactando a acurácia da classificação e a análise posterior.

4.  **Arquivo: 21305_082988333237_2026_2_2_15_35_42_145480885.WAV**
    *   **Justificativa:** Classificada como MÁQUINA (Heurística), com transcrição "amor?". Esta transcrição, embora curta, pode indicar uma resposta inadequada para o contexto da campanha ou uma resposta de um serviço que não é o alvo. O impacto aqui é duplo: o sistema pode ter descartado um contato humano real (se a resposta for genuína e aplicável) ou o mailing contém números que respondem de forma não produtiva, caracterizando desperdício.

A audição destas amostras fornecerá insights cruciais para a tomada de decisões sobre a melhoria do processo de discagem, a qualidade do mailing e a precisão do sistema de classificação.