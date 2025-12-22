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

## 5. Infraestrutura e Observabilidade

### 5.1. Sistema de Logging Estruturado
**Status Atual:** O sistema utiliza apenas `print()` statements para logging, o que dificulta rastreamento e debugging em ambientes de produção.

**Melhoria:** Implementar logging estruturado usando o módulo `logging` do Python.

**Benefícios:**
*   Níveis de log apropriados (DEBUG, INFO, WARNING, ERROR, CRITICAL)
*   Rotação automática de arquivos de log (evita crescimento infinito)
*   Formato estruturado (JSON) para fácil integração com ferramentas de análise
*   Request IDs para rastreamento de requisições individuais
*   Separação de logs por módulo/componente
*   Integração com serviços de log cloud (CloudWatch, Datadog, etc.)

**Implementação Sugerida:**
```python
import logging
from logging.handlers import RotatingFileHandler
import json
from datetime import datetime

class StructuredLogger:
    def __init__(self, name, log_file='classifier.log', max_bytes=10*1024*1024, backup_count=5):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.INFO)
        
        # Handler com rotação automática
        handler = RotatingFileHandler(log_file, maxBytes=max_bytes, backupCount=backup_count)
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        handler.setFormatter(formatter)
        self.logger.addHandler(handler)
        
        # Handler para console (opcional)
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)
    
    def log_classification(self, file_path, classification, duration, rms, metadata=None):
        """Log estruturado para classificações"""
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'event': 'classification',
            'file': file_path,
            'classification': classification,
            'duration': duration,
            'rms': rms,
            'metadata': metadata or {}
        }
        self.logger.info(json.dumps(log_entry))
    
    def log_api_call(self, provider, endpoint, status_code, duration, request_id=None):
        """Log estruturado para chamadas de API"""
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'event': 'api_call',
            'provider': provider,
            'endpoint': endpoint,
            'status_code': status_code,
            'duration': duration,
            'request_id': request_id
        }
        self.logger.info(json.dumps(log_entry))
```

**Prioridade:** 🔴 Alta - Essencial para produção e debugging

---

### 5.2. Processamento Paralelo
**Status Atual:** O processamento de áudios é sequencial, o que pode ser lento para grandes lotes.

**Melhoria:** Implementar processamento paralelo usando `multiprocessing` para processamento local e `ThreadPoolExecutor` para chamadas de API.

**Benefícios:**
*   Redução significativa no tempo de processamento de lotes grandes
*   Melhor aproveitamento de recursos (CPU multi-core)
*   Escalabilidade para processar centenas/milhares de arquivos simultaneamente
*   Isolamento de processos (um erro não derruba todo o lote)

**Implementação Sugerida:**
```python
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from multiprocessing import cpu_count
import os

class ParallelClassifier:
    def __init__(self, max_workers=None):
        # ProcessPoolExecutor para processamento CPU-intensivo (Whisper, FFT, RMS)
        # ThreadPoolExecutor para chamadas de API (I/O-bound)
        self.max_workers = max_workers or min(cpu_count(), 8)
        self.process_pool = ProcessPoolExecutor(max_workers=self.max_workers)
        self.api_pool = ThreadPoolExecutor(max_workers=10)  # Mais threads para I/O
    
    def process_batch_parallel(self, file_paths, output_csv):
        """Processa múltiplos arquivos em paralelo"""
        results = []
        
        # Submit todos os arquivos para processamento
        future_to_file = {
            self.process_pool.submit(self._classify_file, path): path
            for path in file_paths
        }
        
        # Coleta resultados conforme completam
        for future in as_completed(future_to_file):
            file_path = future_to_file[future]
            try:
                result = future.result(timeout=300)  # 5 min timeout por arquivo
                results.append(result)
            except Exception as e:
                logger.error(f"Erro ao processar {file_path}: {e}")
                results.append({
                    'arquivo': os.basename(file_path),
                    'classificacao': 'ERRO',
                    'detalhes': str(e)
                })
        
        # Salva resultados em CSV
        self._save_results(results, output_csv)
        return results
    
    def _classify_file(self, file_path):
        """Wrapper para classificação em processo separado"""
        classifier = CallClassifier()
        return classifier.classify(file_path)
```

**Considerações:**
*   **Whisper:** Modelos podem consumir bastante memória - considerar limitação de workers
*   **API Rate Limits:** Implementar throttling/rate limiting para evitar exceder limites
*   **Memória:** Monitorar uso de memória em lotes muito grandes
*   **Código:** Garantir que `CallClassifier` seja "pickleable" para multiprocessing

**Prioridade:** 🟡 Média-Alta - Importante para escalabilidade, mas não bloqueador para uso atual

---

### 5.3. Monitoramento e Métricas
**Melhoria Complementar:** Adicionar coleta de métricas de performance e qualidade.

**Métricas Sugeridas:**
*   Tempo médio de processamento por arquivo
*   Taxa de sucesso/falha
*   Distribuição de classificações
*   Taxa de uso do RAG vs LLM
*   Custos estimados de API por classificação
*   Uso de memória e CPU

**Ferramentas:**
*   Prometheus + Grafana para métricas
*   Sentry para rastreamento de erros
*   CloudWatch/Datadog para observabilidade cloud

**Prioridade:** 🟢 Média - Melhora visibilidade, mas não essencial para funcionalidade básica

---

## Resumo de Prioridades

| Melhoria | Prioridade | Impacto | Complexidade |
|----------|-----------|---------|--------------|
| Logging Estruturado | 🔴 Alta | Alto | Baixa-Média |
| Processamento Paralelo | 🟡 Média-Alta | Alto | Média-Alta |
| Gemini Batch API | 🟡 Média | Alto | Baixa |
| Monitoramento/Métricas | 🟢 Média | Médio | Média |
| Interface Visual | 🟢 Baixa | Médio | Média-Alta |
| Transformação em API | 🟢 Baixa | Alto | Alta |

**Legenda:**
*   🔴 Alta: Bloqueador ou essencial para produção em escala
*   🟡 Média: Importante mas não bloqueador
*   🟢 Baixa: Melhoria incremental ou nice-to-have

---

## Notas de Implementação

**Ordem Recomendada:**
1. **Fase 1 (Fundação):** Logging Estruturado - Base para todas as outras melhorias
2. **Fase 2 (Performance):** Processamento Paralelo + Gemini Batch API
3. **Fase 3 (Observabilidade):** Monitoramento e Métricas
4. **Fase 4 (Interface):** API e Dashboard Visual

**Estimativas de Esforço:**
*   Logging Estruturado: 2-3 dias
*   Processamento Paralelo: 1-2 semanas
*   Gemini Batch API: 3-5 dias
*   Monitoramento: 1 semana
*   API (FastAPI/Flask): 2-3 semanas
*   Dashboard (Streamlit): 1-2 semanas
