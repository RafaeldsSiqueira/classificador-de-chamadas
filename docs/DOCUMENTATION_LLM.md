# Documentação do Classificador Inteligente (LLM)

Este documento descreve o funcionamento do script `classifier_llm.py`, uma evolução do classificador original que integra Inteligência Artificial Generativa (Google Gemini) para análise semântica de chamadas.

## 🧠 O que há de novo?

Enquanto o classificador original usa regras fixas (palavras-chave), esta versão **híbrida** adiciona uma camada de "raciocínio" final:

1.  **Filtro Rápido (DSP):** Detecta Silêncio e Beeps localmente (Custo Zero, Tempo Zero).
2.  **Transcrição (Whisper):** Converte áudio em texto localmente.
3.  **Análise de Contexto (LLM):** Envia o texto para o **Gemini 2.5 Flash** para entender a intenção.
    *   *Exemplo:* Diferencia um "Alô" robótico de um humano tímido, ou identifica uma caixa postal mesmo sem a frase "deixe seu recado".

---

## 💰 Custos e Limites (Google Gemini Free Tier)

O sistema está configurado para usar a **Camada Gratuita (Free Tier)** do Google AI Studio. Abaixo estão os detalhes operacionais para o modelo **Gemini 2.5 Flash**:

### Custo
*   **$0,00 (Gratuito)** para uso dentro dos limites abaixo.

### Limites de Requisição (Cotas)
*   **Por Minuto (RPM):** ~15 requisições por minuto.
    *   *Solução Implementada:* O script possui uma pausa automática de **4 segundos** após cada consulta à IA para garantir que você nunca exceda esse limite e receba erros 429.
*   **Por Dia (RPD):** ~1.500 requisições por dia.
    *   *Nota:* Apenas chamadas com **fala detectada** contam para esse limite. Chamadas mudas ou beeps não consomem cota.
*   **Tokens:** 1 Milhão de tokens por minuto (Virtualmente ilimitado para chamadas curtas).

---

## 🚀 Como Usar

### 1. Configuração da API Key
Você precisa de uma chave de API do Google AI Studio.
Crie um arquivo `.env` na pasta do projeto:

```bash
GEMINI_API_KEY=sua_chave_aqui_sem_aspas
```

### 2. Execução
O comando é similar ao original, mas chamando o script novo:

```bash
# Para analisar uma pasta
./venv/bin/python classifier_llm.py nome_da_pasta/

# Para analisar um arquivo
./venv/bin/python classifier_llm.py audio.wav
```

### 3. Resultado
O script gera um arquivo `relatorio_inteligente.csv` contendo:
*   Classificação Original (se for Muda/Beep).
*   **Classificação IA:** A categoria definida pelo Gemini (ex: `IA: CAIXA_POSTAL`).
*   **Detalhes:** A explicação/raciocínio da IA para aquela decisão.

---

## ⚙️ Fluxo de Decisão (Under the Hood)

1.  **Áudio Carregado** -> É Silêncio? (Sim -> Fim: MUDA)
2.  **Não** -> É Beep/Fax? (Sim -> Fim: BEEP)
3.  **Não** -> Whisper Transcreve.
4.  **Tem Texto?** -> Envia para API Gemini.
    *   *Prompt:* "Analise este texto e diga se é Humano, Robô ou Caixa Postal".
    *   *Sleep:* Aguarda 4s.
5.  **Salva no CSV.**
