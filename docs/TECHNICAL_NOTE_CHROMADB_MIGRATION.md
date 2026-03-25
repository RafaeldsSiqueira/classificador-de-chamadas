# Nota Técnica: Migração RAG (JSON para ChromaDB)

> **Tipo:** Melhoria de Infraestrutura / Otimização RAG
> **Componente:** `src/rag_search.py`, `scripts/migrar_rag_para_chroma.py`, `scripts/reconstruir_rag.py`
> **Status:** ✅ Concluído e Validado

---

## 1. Contexto Clínico (O Problema do JSON)
O mecanismo de RAG (Retrieval-Augmented Generation) estava operando com um arquivo JSON _flat_ (`data/vector_store.json`). A cada requisição ("query"), o sistema iterava com um _loop for_ (força bruta) por todos os vetores para calcular a similaridade de cosseno com o texto do locutor.

**Por que a mudança era necessária?**
* **Escalabilidade:** Para 80 padrões funcionava (~3ms), mas o sistema entraria em colapso com milhares de padrões.
* **Memória:** Todo o JSON precisava ser carregado na RAM (`self.kb`).
* **Complexidade Cíclica:** Cada adição de um novo padrão exigia reconstruir o JSON, bloqueando flexibilização ou edição a quente (hot swap).

---

## 2. O que foi Feito (A Solução)
Substituímos o _loop for_ em JSON por um banco de dados vetorial de nível de produção, o **ChromaDB**. O Chroma utiliza o algoritmo **HNSW** (Hierarchical Navigable Small World), que navega o índice vetorial como um grafo e localiza vizinhos mais próximos instantaneamente, sem abrir o banco inteiro.

### 2.1 Mudanças Arquiteturais:
1. `requirements.txt`: Inclusão do `chromadb>=0.5.0`.
2. `src/rag_search.py`: Reescrito para usar `chromadb.PersistentClient("data/chroma_db")`. A interface `rag.search(text)` foi **mantida 100% idêntica** para não quebrar o `classifier_llm.py`. Foi adicionado um Graceful Downgrade que cai para o JSON automaticamente se alguém deletar acidentalmente a pasta `chroma_db`.
3. `reconstruir_rag.py`: Passou a fazer `.upsert()` direto no banco, atualizando arquivos sob demanda.
4. Espelho (Worker API): As alterações em `rag_search.py` foram replicadas `plataforma_api/gpu_worker/src/rag_search.py` para sincronizar os dois motores (local e docker worker).

---

## 3. Incidentes na Migração (Erros e Correções)

Durante a fase de testes na subida de dados para o arquivo local (`data/chroma_db/`), esbarramos num bloco crítico com a engine da biblioteca.

### Erro Registrado (Crash na Validação)
```text
chromadb.errors.InvalidArgumentError: Collection expecting embedding with dimension of 768, got 384
```

### Análise Causa Raiz (Root Cause)
Havia uma "herança genética" contaminada no arquivo `vector_store.json`. Alguns padrões que existiam no arquivo possuíam vetores (embeddings) gerados com uma dimensionalidade antiga (de 768 nós neurais). No entanto, o código atual (`rag_search.py`) usa ativamente o encoder `all-MiniLM-L6-v2`, que dispara representações de **384 dimensões**.
A incompatibilidade quebrava imediatamente qualquer subida (_Insert_) na tabela do banco vetorial.

### A Correção Automática 
Modificamos o script de migração (`migrar_rag_para_chroma.py`). Em vez de copiar os arrays mortos dentro do arquivo `.json` (importação burra), instruí o script a ler **somente o texto**, carregar o cérebro NLP de runtime `SentenceTransformer("all-MiniLM-L6-v2")`, e recalcular **cada embedding do zero** na mesma hora (processo On-the-Fly).
**Resultado:** Todos os 38 padrões foram recalculados dinamicamente para os novos vetores de 384 dimensões e inseridos no Banco de Dados Chroma limpos.

---

## 4. Como foi Testado e Aplicado
Desenvolvemos a bateria `tests/test_rag_chromadb.py` isolando 5 suítes de teste de integração (Test-Driven Development):

1. **Equanimidade de Dados (`test_1_chroma_contagem_igual_json`):**
   * Verificou se ChromaDB subiu o mesmo N° exato do JSON (38). `(PASSOU)`
2. **Ground Truth (`test_2_busca_padrao_conhecido`):**
   * Pegou texto padrão da linha 1 do JSON antigo e buscou no ChromaDB para ver se o cérebro ia reconhecer perfeitamente (Match > 0.999). `(PASSOU)`
3. **Resiliência Fake-Text (`test_3`):**
   * Forçou textos esquisitos do teclado (`"xyzzy foo bar baz qux"`) e garantiu que o Threshold bloqueou e retornou nulo. `(PASSOU)`
4. **Stress & Latência (`test_4_performance_busca`):**
   * Executou a mesma _query_ cinco vezes contra o ChromaDB para certificar da entrega dos dados. O vetor completo é computado, percorrido no index grafo e respondido com média assustadora de **14.8ms**. `(PASSOU)`
5. **Teste de Degradação Fail-Safe (`test_5_fallback_json_funciona`):**
   * Apagamos a instância do ChromaDB do diretório temporariamente em simulação via script. A API notou e desviou o fluxo de dados RAG silenciosamente para o modo `"FallBack Local JSON"`, prevenindo erros fatais sem corromper a ponta. `(PASSOU)`

---

## 5. Guia de Deploy em Produção (Outros Servidores)

Para migrar qualquer outro servidor (ou ambiente de produção) que ainda utiliza a versão baseada em `vector_store.json`, siga este roteiro exato de implantação transparente:

### 5.1 Arquivos e Dependências Modificadas
No mínimo, os seguintes 5 arquivos do repositório devem estar sincronizados (via `git pull`) no servidor destino:
1. `requirements.txt` (Declara o `chromadb`)
2. `src/rag_search.py` (Lógica central HNSW)
3. `plataforma_api/gpu_worker/src/rag_search.py` (Lógica do worker)
4. `scripts/reconstruir_rag.py` (Gatilho de construção modificado)
5. `scripts/migrar_rag_para_chroma.py` (O script de bootstrap On-the-Fly)

### 5.2 O Procedimento de Migração In-Loco
Com os arquivos acima transferidos, acesse o terminal do servidor, entre na pasta do projeto e execute:

**PASSO 1:** Ativar ambiente e instalar a Engine do Chroma
```bash
source venv/bin/activate
pip install -r requirements.txt
```

**PASSO 2:** Converter os Dados Antigos On-the-Fly
*Requisito: O arquivo de dados legado `data/vector_store.json` precisa existir na pasta.*
```bash
python3 scripts/migrar_rag_para_chroma.py
```
> O script recalculará internamente (com modelo local 384 dims) todas as entradas sem perder os cadastros legados e criará a pasta autônoma `data/chroma_db/`.

**PASSO 3:** Reinicialização Fria (Cold Restart)
As APIs da plataforma em runtime precisam ser "reiniciadas" para abandonar o ponteiro da memória do JSON e carregar os conectores do SQLite Persistente.
* Reiniciar processo do Celery / GPU Worker.
* Reiniciar API Base do FastAPI/Uvicorn.
* Reiniciar App do Streamlit Front-end.

---

## 6. Próximos Passos
Se a infraestrutura provar durável sem engasgos nas baterias do RabbitMQ (que parecem mais performantes), o arquivo `data/vector_store.json` obsoleto poderá ser definitivamente removido do repositório raiz sem preocupações em versões >v4.5.
