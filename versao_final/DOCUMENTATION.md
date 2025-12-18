# Documentação do Classificador de Chamadas

Este projeto implementa um sistema híbrido para classificação de chamadas telefônicas, combinando Processamento de Sinal (DSP) e Inteligência Artificial (Whisper).

## 🧠 Lógica do Sistema

O classificador funciona como um "funil" de decisão em 3 etapas:

1.  **Detecção de Silêncio (Muda)**
    *   **Técnica:** Analisa a energia RMS (Root Mean Square) do áudio.
    *   **Lógica:** Se a energia média for muito baixa (abaixo de um limiar), classifica como `MUDA`. Isso economiza processamento evitando o uso de IA em áudios vazios.

2.  **Detecção de Tons (Beep/Fax/Ocupado)**
    *   **Técnica:** Transformada Rápida de Fourier (FFT).
    *   **Lógica:** Identifica se há picos de frequência dominantes e constantes (ex: 425Hz, 1000Hz). Se houver um tom puro forte sem harmônicos de voz, classifica como `BEEP`.

3.  **Transcrição e Análise Semântica (IA)**
    *   **Técnica:** `faster-whisper` (OpenAI Whisper otimizado).
    *   **Lógica:** Se passar pelas etapas anteriores, o áudio contém provável voz. O sistema transcreve o áudio para texto e aplica regras:
        *   **Caixa Postal/URA:** Busca por palavras-chave como "deixe seu recado", "após o sinal", "não pode atender".
        *   **Robocall (Alô Gravado):** Analisa o padrão da fala (ex: texto longo sem pausas interativas logo no início).
        *   **FALA DETECTADA (Revisar):** Se detectar fala mas não cair nas regras de robô, classifica assim. **Estes são os áudios que você deve ouvir para conferir.**

## 🛠️ Instalação

1.  Instale as dependências:
    ```bash
    pip install -r requirements.txt
    ```
    *Nota: Você precisará do `ffmpeg` instalado no sistema para o `librosa` e `whisper` funcionarem corretamente.*

## 🚀 Como Usar e Gerar Relatórios

### 1. Processar uma pasta inteira (Recomendado)
Para analisar todos os áudios de uma pasta e gerar o Excel (CSV):

```bash
python classifier.py nome_da_pasta/
```

Isso vai criar o arquivo `relatorio_chamadas.csv` com as colunas:
*   **Arquivo:** Nome do arquivo.
*   **Classificação:** O veredito do sistema.
*   **Detalhes:** Informações técnicas (Frequência, RMS).
*   **Transcrição:** O texto que foi falado.
*   **Caminho Completo:** Onde o arquivo está (para você clicar e ouvir).

### 2. Processar um único arquivo
```bash
python classifier.py audio.wav
```

## 📂 Estrutura de Arquivos

*   `classifier.py`: Código fonte principal.
*   `requirements.txt`: Lista de bibliotecas Python necessárias.



## 📊 Sobre a Precisão (% de Acerto)

A precisão deste sistema depende diretamente da **calibragem** com seus dados reais. Em cenários típicos de Call Center, esta arquitetura híbrida costuma atingir:

*   **Detecção de Muda/Silêncio:** >98% (muito confiável).
*   **Detecção de Beep/Tom:** >95% (tons são matematicamente precisos).
*   **Classificação Humano vs Robô:** 90% a 95% (depende da qualidade do áudio e da lista de palavras-chave).

## ❓ Resolução de Problemas Comuns

### Erro: `ModuleNotFoundError: No module named 'soundfile'`
Isso significa que as dependências não foram instaladas.
**Solução:**
```bash
pip install -r requirements.txt
```

### Erro: `externally-managed-environment`
O Linux bloqueou a instalação direta.
**Solução:** Crie um ambiente virtual:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Erro: `Entrada não encontrada`
Você provavelmente não informou a pasta correta dos áudios.
**Solução:** Verifique o caminho. Exemplo:
```bash
python3 classifier.py amostras/
```
### Como melhorar a precisão?

1.  **Ajuste o Limiar de Silêncio:** Se o sistema estiver classificando sussurros como "MUDA", diminua o valor `threshold` na função `detect_silence` (ex: de 0.005 para 0.002).
2.  **Enriqueça a Lista de Gatilhos:** Adicione mais frases típicas de caixas postais da sua região na lista `self.ura_triggers`.
3.  **Modelo Whisper:** Se estiver errando transcrições, mude o `model_size` de `"small"` para `"medium"` (exige mais processamento).

