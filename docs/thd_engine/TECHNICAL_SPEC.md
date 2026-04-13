# TECHNICAL SPECIFICATION: THD ENGINE
*(Manual Deep-Dive - Engenheiros e Arquitetos de Telecom)*

Esta especificação é restrita ao conhecimento tático usado para blindagem cibernética do pipeline contra G.I.L (Global Interpreter Lock) Thrashing em ambientes unificados de PABX, e a documentação dos pesos Espectrais de Inferência.

---

## 1. Topologia de Motor e Multiproc. (Anti-Thrashing)
Processamento em Real-Time requer extrema sanidade na arquitetura MLOps de subida, já que o processamento esbarra no calcanhar de aquiles em Multi-Threading do Python.

**Parametros Críticos Contemplados:**
- **Inibição de Threads ONNX:** Em `src/thd/thd_engine.py`, o objeto `ort.SessionOptions()` esmaga propositalmente o `intra_op_num_threads` para `1`, de modo a não criar ramificações espúrias que roubem o Kernel CPU, já que o chunk isolado processado é de fáceis 32 milissegundos.
- **Token Limiter Pool:** O FastAPI invocou via framework `anyio` a inibição dura limitando a `4 total_tokens`.
- **Gunicorn Front-Tier:** O finalizador do Dockerfile invoca multi-processamentos separados e clonados gerenciados inteligentemente via socket em substituição do Uvicorn genérico.

**Estratégia Definitiva de Warm-Up (Cold-Start Killer):**
Foi implementado na inicialização assíncrona do FastAPI uma função no bloco de **Lifespan** para forçar um "falso-positivo" binário gerador de Numba JIT Compiling. O motor já roda, transpila as bibliotecas `.C` e sobe integralmente na memória, impedindo que uma real chamada telefônica fique engargalada com uma latência liminar > 14s do Linux na prateleira.

---

## 2. Anatomia de Classificação Espectral e Pesos

As 4 camadas ativas em RAM. Limite Global: `4.0`. Critério Drop Máquina: `>= 2.5` Score.

### A. Matemática Reversa Calibrada (Camada 4)
Após o rodízio na telemetria dos dados orgânicos da Operação através das malhas limitrofes, concluiu-se cientificamente que as "Interjeições de Máquinas/Robô (TTS + Hold-Music)" superam vastamente a monotonia real de fala ruidosa limpa do cliente final. Toda a arquitetura foi Invertida e Hard-Coded para:

1. **Centroid de Variância (`centroid_std > 250.0`)**: Soma do Score com Instabilidades artificiais harmônicas agressivas da Música de Fundo. (+0.5 Pontos)
2. **Wiener Entropy (`flatness_mean > 0.035`)**: Soma o achatamento devido a compressões em gravações robóticas. (+0.5 Pontos)
3. **Passagem de Zero (`zcr_std > 0.065`)**: Monotonicidade alterada de vozes sintéticas em ruído branco natural do IVR. (+0.5 Pontos)

### B. Voice Onset Time Neural (Camada 3)
Injetada através da topologia lite do SileroVAD. 
Recebe amostras cruas sem espectralidade picotadas nativamente a cada 32ms. Um pulso cognitivo temporal é marcado se a probabilidade `> 0.5`. 
Se a URA detectada ou a Gravação emitir voz fonêmica em `ms < 400.0`, isso pontua imediatamente como Comportamento não natural (+1.5 Pontos), dado que um Humano absorve a chamada sempre através de injeções de retardo por surpresa temporal.

---

## 3. Disparador Asterisk 13.35.0 Constraint 

Para discadores congelados no framework v13.x sem bibliotecas exóticas (ausência do utilitário core JSON() parsing block).

### Mecanismo de Interceptação Bypass (Pipeline OS Shell):
Em vez de AGI/ARI complexos que aumentam latência de IPC, foi adotada a captura pura:
1. PABX atende efetivamente: `Answer()` disparado.
2. Motor de Gravação Limpa: `Record(/tmp/sample:sln,,,2)`. Um áudio `.sln` possui o corpo binômio exato que a API FastAPI recebe no corpo cru da request (Linear PCM).
3. Requisição Bash Pipeline:
```asterisk
same => n,Set(THD_RESULT=${SHELL(curl -s -X POST "http://127.0.0.1:8000/v1/thd" -H "Content-Type: application/octet-stream" --data-binary @/tmp/sample.sln | jq -r '.classification')})
```
O JQ extrai puramente a propriedade `"MAQUINA"` validando-a em sequência com o `GotoIf() / Hangup()`. O lixo transacional IOPS é removido preventivamente (`rm -f sample.sln`).
