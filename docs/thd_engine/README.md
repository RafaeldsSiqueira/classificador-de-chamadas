# T.H.D. Engine (True Human Detection)

## Visão Geral
O **T.H.D. Engine** é um microsserviço acústico de latência ultrabaixa focado estritamente em Discadores Preditivos e fluxos telefônicos agressivos. O objetivo do motor é erradicar os custos gerados pela bilhetagem PSTN inútil rastreando as chamadas improdutivas (Caixas Postais clássicas, URAs ativas de resposta rápida ou interjeições mortas) durante os primeiros milissegundos da interação de ponta a ponta.

### Doutrina "In Dubio Pro Humano"
Todo o modelo matemático foi modelado sob essa doutrina. Num cenário Call Center, "Dropar um humano achando ser máquina" (Falso Positivo) tem um impacto inaceitavelmente alto sobre as metas e ROI de mailing orgânico. Se no decorrer do funil o algoritmo ficar sem evidências estatísticas contundentes que isolem o robô, o Score retrocede silenciosamente, permitindo a transposição até o Agente Humano da fila de atendimento.

---

## Stack e Arquitetura do Microsserviço
Nenhum I/O de disco ocorre à quente: Todo o ecossistema é calculado alocado em memória RAM `O(N)`.
- Base Micro-Service: **Python 3.11** + **FastAPI** (Pydantic V2)
- Server & Multiprocessing: **Gunicorn** atuando em frente de orquestração delegando aos threads Uvicorn.
- Bibliotecas Core Matemáticas: **NumPy**, **Librosa**, **SciPy**
- Redes Neurais C-Compiled: **ONNX Runtime** rodando Inferência VAD (`CPUExecutionProvider`)

---

## Estrutura do Funil do Motor Espectral  

- **Camada 1 (RMS Early Exit):** Detecção de Vazio Absoluto baseada em Mean Square `(< 0.005)`. Ejeta instataneamente.
- **Camada 2 (Filtro de Goertzel Rápido):** Frequencial direcionado capaz de extrair tons de BEEP de caixas postais do Brasil, escapando do uso extenuante da Transformação de Fourier Rápida (FFT).
- **Camada 3 (Rede Neural de Voice Onset):** Malha SileroVAD lite, monitorando latência de fala humana natural.
- **Camada 4 (Metamática Variacional):** Análises pontuais de distúrbio usando Wiener Entropy e ZCRs cravadas nativamente na telemetria laboratorial invertida do cenário onde URAs são acusticamente "Mais complexas" que os humanos normais do tráfego.

Para especificidades arquiteturais densas (Dialplan Específico e Estratégia de MLOps), consulte obrigatoriamente a [Especificação Técnica](TECHNICAL_SPEC.md).

---

## Hands On: Deploy da Solução

### Subindo via Docker
Toda a complexidade de compilação C (`libsndfile`, ONNX) foi unificada no Dockerfile.

```bash
# 1. Realizar Build Imagem
docker build -t thd-engine:v1 -f Dockerfile.thd .

# 2. Start Isolado (Na mesmá máquina hospedeira / Asterisk) 
docker run -d -p 8000:8000 --name thd-server thd-engine:v1
```

### Manutenção e Testes de Analistas de QA
O arsenal THD acompanha scripts para o time de suporte investigar as acurácias da engine conforme a Operação avança no tempo:

1. **`python3 scripts/thd_calibration.py`**: Laboratório que recalibra o algoritmo caso os SIPs Trunk ou rotas se modernizem. Consome pastas de humanos e máquinas locais pra gerar os limites do Score.
2. **`python3 scripts/stress_test.py`**: Emulador multi-conn de Carga Maciça para testar engasgos de processamento do ThreadPool, confirmando os limitadores da sua própria máquina.
3. **`test_functional.py`**: Unit Test em lotes a fim de descobrir razões pontuais de erro caso a equipe flagre bilhetagens anómalas.
