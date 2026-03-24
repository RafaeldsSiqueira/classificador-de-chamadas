# Melhorias do Classificador de Chamadas

## Fase 1: Correções Críticas ✅
- [x] Melhorar detecção de voicemail para não confundir com humano
- [x] Fortalecer filtro anti-alucinação para áudios com baixo RMS
- [x] Adicionar breakdown de padrões RAG no relatório

## Fase 1.5: Melhorias Baseadas em Auditoria ✅
- [x] Filtro de texto repetido para alucinações ("e aí e aí e aí")
- [x] Expandir padrões de Anúncio de Operadora (50+ novos padrões)
- [x] Filtro de frase curta + RMS baixo ("graças a deus")
- [x] Proteção de voicemail (não filtrar transcrições com keywords)
- [x] Correção de filtro alucinação agressivo ("obrigado" deletando texto válido)

## Fase 2: Otimizações de Performance ✅
- [x] Trocar whisper-medium por large-v3-turbo ✅
- [x] Implementar cache de embeddings local ✅
- [x] Flag para auditoria humana (RMS baixo + duração) ✅

## Fase 3: Validação v3.2 ✅
- [x] Validar Ligação Muda: 100% (91/91) ✅
- [x] Validar Cliente Mudo: 96% (48/50) ✅
- [x] Implementar lógica de conexão estabelecida (Dur ≥3s + Beep/RMS >0.002)
- [x] Estratégia para edge cases (LLM + flag auditoria)
- [x] Implementar escalação LLM para RAG Near-Miss (0.50-0.62)

## Fase 4: Melhorias Avançadas (Futuro)
- [x] Rodar validação final dessas categorias `tests/revalidate_25_files.py` (Fixed: Hallucination Bug)
- [x] Investigar "Padrões Poluídos" (Humanos em pastas de Robô) `tests/clean_pattern_folders_llm.py`
- [x] Recriar Banco Vetorial Limpo (`vector_store.json`)

## Fase 7: Revalidação Final e Otimização ⚡
- [x] Rodar teste de 25 arquivos com RAG Limpo `tests/revalidate_25_files.py`
- [x] Otimizar performance (Cache de embeddings e redução de chamadas LLM)
- [ ] Migrar para FAISS para busca vetorial
- [ ] Implementar threshold adaptativo por categoria
- [ ] Paralelização com threading

## Fase 8: Execução em Produção 🏭
- [x] Preparar script de execução em lote (`batch_processor.py`)
- [/] Executar na pasta principal de Gravações (Em andamento: 45% - 370 arquivos)
- [ ] Monitorar métricas de falha/humano

## Fase 5: Identificação de Falantes (Novo)
- [x] Implementar Diarização (Diferenciar Agente vs Operador) (Pyannote v3.1 + Patches)
- [x] Contagem de falantes (1 = Máquina/Monólogo, 2+ = Diálogo)
- [x] Análise de Turn-Taking

## Fase 9: API Service & Frontend (Futuro) 🚀
- [ ] Criar API com FastAPI (Backend)
- [ ] Implementar fila de processamento (RabbitMQ/Redis)
- [ ] Criar Dashboard Executivo (Streamlit/React)
