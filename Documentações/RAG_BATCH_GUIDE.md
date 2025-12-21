
# Guia de Implementação: RAG e Batch Processing

## 1. RAG (Retrieval-Augmented Generation) para Padrões

O objetivo é substituir a busca exata de texto (que falha com "bom dia" vs "olá bom dia") por uma busca semântica.

### Passos Realizados:
1.  Criado script `rag_builder.py` que lê seus CSVs de padrões e gera embeddings usando a API do Google (`models/embedding-001`).
2.  O script salva um arquivo `vector_store.json` localmente.

### Como Implementar a Busca (Próximo Passo):
Quando você tiver o `vector_store.json` populado, adicione a seguinte função ao seu classificador:

```python
def find_similar_pattern(self, input_text, threshold=0.85):
    # Gera embedding do texto atual
    input_vec = get_embedding(input_text)
    
    best_match = None
    highest_score = 0
    
    for item in vector_store:
        # Calcula similaridade de cosseno (dot product para vetores normalizados)
        score = np.dot(input_vec, item['embedding'])
        if score > highest_score:
            highest_score = score
            best_match = item
            
    if highest_score >= threshold:
        return best_match['padrao'], highest_score
    return None, 0
```

Se o score for alto, você classifica direto como `ATENDIMENTO DE PADRÃO CONHECIDO`, sem gastar tokens caros da LLM de chat.

---

## 2. Batch Processing (Processamento em Lote)

Para processar milhares de arquivos sem erro de cota (429) e sem `time.sleep`, migre para a **Batch API** do Gemini.

### Mudança de Arquitetura:

**Atual (Síncrono):**
1. Ler Áudio -> 2. Transcrever -> 3. Chamar API (Espera) -> 4. Resultado -> 5. Próximo arquivo.

**Nova (Assíncrono em Lote):**
1. **Fase 1: Preparação**
    *   Processe *todos* os áudios localmente (VAD, Beep, Transcrição).
    *   Grave as transcrições duvidosas em um arquivo JSONL (`batch_requests.jsonl`).
    
    ```json
    {"custom_id": "arquivo1.wav", "body": {"contents": [{"parts": [{"text": "Analise: ..."}]}]}}
    {"custom_id": "arquivo2.wav", "body": {"contents": [{"parts": [{"text": "Analise: ..."}]}]}}
    ```

2. **Fase 2: Envio**
    *   Envie o arquivo para a Batch API.
    *   O Google processará em background (pode levar minutos ou horas, mas é 50% mais barato e sem rate limit estrito).

3. **Fase 3: Recuperação**
    *   Faça polling do status do job.
    *   Quando terminar, baixe o JSONL de resultados.
    *   Cruze os IDs (`custom_id`) para atualizar suas classificações finais.

### Bibliotecas Necessárias
Você precisará migrar para a biblioteca `google-genai` (v1.0+) pois a `google.generativeai` antiga não suporta Batch nativamente de forma fácil.

```bash
pip install google-genai
```

Doc Oficial: https://ai.google.dev/gemini-api/docs/batch
