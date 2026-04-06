<analise_qa_interna>
A análise dos dados de classificação de chamadas revela uma série de perdas operacionais que podem ser atribuídas a falhas técnicas e estratégias de mailing inadequadas. Em primeiro lugar, é importante notar que as chamadas classificadas como "ATENDIMENTO DE MÁQUINA" representam 23,33% do total de chamadas, o que sugere que há uma grande quantidade de chamadas que não são atendidas por humanos.

Além disso, as chamadas classificadas como "LIGAÇÃO MUDA" representam 6,67% do total de chamadas, o que pode indicar que há problemas com a configuração técnica do sistema de discagem ou que os clientes estão desligando a ligação antes de serem atendidos.

A análise das amostras de áudio também revela que há uma grande quantidade de chamadas que são classificadas como "ATENDIMENTO DE MÁQUINA" mas que, na verdade, são mensagens de correio de voz ou secretária eletrônica. Isso sugere que o sistema de classificação de chamadas pode estar tendo dificuldades em distinguir entre chamadas de máquina e mensagens de correio de voz.

Em relação às perdas operacionais, é importante notar que as chamadas classificadas como "LIGAÇÃO MUDA" podem estar relacionadas a problemas com a configuração técnica do sistema de discagem, como um tempo de espera excessivo ou uma falta de sinalização de ocupado. Além disso, as chamadas classificadas como "ATENDIMENTO DE MÁQUINA" podem estar relacionadas a uma falta de higienização do mailing ou a uma estratégia de mailing inadequada.

Em resumo, as perdas operacionais podem ser atribuídas a uma combinação de falhas técnicas e estratégias de mailing inadequadas. É importante que sejam tomadas medidas para corrigir esses problemas e melhorar a eficiência do sistema de classificação de chamadas.
</analise_qa_interna>

# 🏆 Relatório Técnico de Qualidade e Performance - 06/04/2026

## 1. Executive KPI Summary 📉
| KPI | Valor |
| --- | --- |
| Taxa de Aproveitamento Líquido (Humanos) | 40% |
| Taxa de Desperdício (Mudos+Máquina) | 30% |
| Score Final de Qualidade do Banco Discado | 60 |

## 2. Diagnóstico do Desperdício Operacional 🗑️
A análise das amostras de áudio revela que as chamadas classificadas como "LIGAÇÃO MUDA" têm uma duração média de 30,6 segundos, o que sugere que os clientes estão desligando a ligação antes de serem atendidos. Além disso, as chamadas classificadas como "ATENDIMENTO DE MÁQUINA" têm uma duração média de 4,5 segundos, o que sugere que as mensagens de correio de voz ou secretária eletrônica estão sendo classificadas como chamadas de máquina.

* Duração média das chamadas classificadas como "LIGAÇÃO MUDA": 30,6 segundos
* Duração média das chamadas classificadas como "ATENDIMENTO DE MÁQUINA": 4,5 segundos

## 3. Sugestões de Correção Técnica (Plano de Ação de Engenharia) 📋
* Adicionar um arquivo de configuração para o sistema de discagem para reduzir o tempo de espera excessivo e evitar que os clientes desliguem a ligação antes de serem atendidos.
* Implementar uma solução de higienização do mailing para remover os prefixos de caixas postais e evitar que as mensagens de correio de voz ou secretária eletrônica sejam classificadas como chamadas de máquina.
* Parametrizar a queda do discador para antes de 10 segundos caso o RMS seja menor que 0,05 para evitar que as chamadas sejam classificadas como "LIGAÇÃO MUDA".

## 4. Auditoria de Precisão (Falsos Positivos do Motor) 🎯
* Arquivo 1: 1761828196.47205932.WAV - classificado como "ATENDIMENTO DE MÁQUINA" mas é uma mensagem de correio de voz.
* Arquivo 2: 1761822460.47131150.WAV - classificado como "ATENDIMENTO DE MÁQUINA" mas é uma mensagem de correio de voz.
* Arquivo 3: 1761829928.47230627.WAV - classificado como "ATENDIMENTO DE MÁQUINA" mas é uma mensagem de correio de voz.

Esses arquivos de áudio revelam que o sistema de classificação de chamadas está tendo dificuldades em distinguir entre chamadas de máquina e mensagens de correio de voz, o que pode levar a falsos positivos e reduzir a eficiência do sistema.