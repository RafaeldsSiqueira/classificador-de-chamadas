# Roadmap e Melhorias Futuras

Este documento descreve as próximas etapas sugeridas para evoluir o projeto do Classificador de Chamadas, visando escalabilidade, integração e riqueza de dados.

## 1. Otimização de Escala (Fim da "Fila de Espera")
Atualmente, o `time.sleep(4)` é um mal necessário para respeitar os limites de requisição (RPM) do plano gratuito.

*   **Melhoria:** Implementar a **Gemini Batch API**.
*   **Como funciona:** Em vez de enviar um por um e esperar, você envia um arquivo JSON com centenas de chamadas de uma vez para o Google (assincronamente). Eles processam tudo em paralelo e devolvem o resultado posteriormente.
*   **Ganho:** Processar milhares de chamadas em minutos, sem pagar nada e sem travar o terminal com pausas artificiais.

## 2. Extração de Dados (Data Mining)
Já que a IA está lendo e compreendendo a chamada, é possível extrair dados estruturados valiosos para o negócio além da simples classificação.

*   **Melhoria:** Alterar o prompt do LLM para retornar um JSON com campos adicionais.
*   **Exemplos de campos:**
    *   `"sentimento": "irritado/neutro/feliz"`
    *   `"promessa_pagamento": true/false` (Para cobrança)
    *   `"assunto_principal": "problema no cartão/cancelamento"`
    *   `"urgencia": "alta/baixa"`

## 3. Transformação em API (Microserviço)
Para permitir a integração com ferramentas de automação como **n8n**, Zapier ou CRMs (HubSpot, Salesforce).

*   **Melhoria:** Envolver o código `CallClassifier` em uma API web usando **FastAPI** ou **Flask**.
*   **Cenário:** O n8n detecta um novo áudio, envia para a sua API, recebe o JSON de classificação e atualiza o status do lead no CRM automaticamente, fechando o ciclo sem intervenção humana.

## 4. Interface Visual (Dashboard)
Facilitar o uso para usuários não técnicos que preferem não usar o terminal.

*   **Melhoria:** Criar uma interface simples com **Streamlit**.
*   **Funcionalidade:** O usuário arrasta arquivos de áudio para o navegador, acompanha uma barra de progresso visual e, ao final, visualiza gráficos (Humanos vs Robôs) e pode ouvir os áudios diretamente na tela.
