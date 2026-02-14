# Guia de Integração: Classificador Inteligente + Módulo Forense 🧠🕵️‍♂️

**Data:** 14/02/2026
**Módulo Principal:** `src/classifier_llm.py`

## 1. Visão Geral
O `SmartCallClassifier` foi atualizado para integrar nativamente o Módulo Forense (`ForensicAnalyzer`). Isso permite que o classificador não apenas transcreva, mas "ouça" características não-verbais (tom, interrupções, espectro) para distinguir Humanos de Robôs.

## 2. Lógica de Ativação
A análise forense é pesada (diarização leva 2-3s). Por isso, ela é ativada **sob demanda**:

1. **Gatilho:** A classificação preliminar (baseada em regras/texto) detecta indícios de **"HUMANO"** ou a flag `force_llm` está ativa.
2. **Execução:** O `SpeakerDiarizer` e análise espectral são executados.
3. **Curto-Circuito (Otimização):**
    - Se **Score Sintético > 0.4** (Forense diz: É ROBÔ com certeza):
      - O sistema **ignora** a classificação preliminar de Humano.
      - Classifica imediatamente como `ATENDIMENTO DE MÁQUINA`.
      - **Economia:** Não chama a API do LLM (Gemini/Groq), economizando tokens e tempo.
4. **Enriquecimento de Contexto:**
    - Se **Score < -0.2** (Confirma Humano) ou **Incerto**:
      - Os dados forenses (Score, Overlap, Espectro) são injetados no prompt do LLM.
      - O LLM recebe: *"Score Sintético: -0.8 (Humano), Overlap: 12% (Alto)"*.
      - Isso dá ao LLM a "audição" necessária para confirmar a classificação.

## 3. Como Usar

### No Código
```python
from src.classifier_llm import SmartCallClassifier

# A integração é automática se os módulos estiverem presentes
classifier = SmartCallClassifier()

# Classificar arquivo
result = classifier.classify("caminho/do/audio.wav")

# O resultado terá detalhes forenses se a análise foi acionada
print(result["classificacao"]) # ex: "ATENDIMENTO DE MÁQUINA"
print(result["detalhes"])      # ex: "... [Forense: Robô Score=0.85]"
```

### Flags de Controle
- `self.forensic_enabled`: Ativado automaticamente se `src/forensic_analyzer.py` e `src/diarization.py` forem importáveis.
- `force_llm`: Pode ser setado manualmente em regras específicas para forçar a verificação forense + LLM.

## 4. Benefícios
- **Redução de Falsos Positivos:** Robôs que falam "Alô" (ex: URAs interativas) agora são desmascarados pelo espectro e falta de overlap.
- **Economia de API:** Casos óbvios de robô detectados pela forense não gastam quota do Gemini/Groq.
- **Resiliência:** Arquivos ADPCM (telefonia) são corrigidos automaticamente (Auto-Healing) antes da análise.

## 5. Seleção de Modelo de Diarização 🎛️

O sistema agora utiliza por padrão o modelo **Community-1**, que é muito superior em detectar falas sobrepostas ("Conferência Real" vs "Walkie-Talkie").

### Modelos Disponíveis
1. **Community-1 (Padrão/Recomendado):** 
    - **Vantagem:** Entende muito melhor quando duas pessoas falam juntas (Overlap) e conta falantes com maior precisão.
    - **Ideal para:** Detecção de Liveness (Humano interrompendo robô).
    - **Uso:** Automático (não precisa configurar nada).

2. **Legacy (Oficial 3.1):** 
    - **Características:** Mais conservador, evita marcar overlap a menos que tenha certeza absoluta. Pode falhar em debates acalorados.
    - **Uso:** Caso queira voltar ao comportamento antigo.
    - **Ativação:** Defina a variável de ambiente  no arquivo .

```bash
# Exemplo .env para usar modelo antigo
PYANNOTE_MODEL=official
```
