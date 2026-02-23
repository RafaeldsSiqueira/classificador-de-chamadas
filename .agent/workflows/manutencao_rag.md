---
description: Manutenção Completa do RAG (Auditoria → Limpeza → Reconstrução)
---

# Workflow: Manutenção do RAG (Trimestral)

## Objetivo
Limpar áudios humanos que foram misturados acidentalmente nos padrões de robô, garantindo que o RAG (memória do sistema) permaneça preciso.

## Quando Executar
- **Frequência:** A cada 3-6 meses
- **Indicadores:** 
  - Classificações erradas aumentando
  - Suspeita de contaminação humana em padrões conhecidos
  - Após adicionar muitos novos padrões manualmente

---

## Passo 1: Auditoria (Identificar Suspeitos)

**Objetivo:** Escanear todos os 84 padrões e identificar quais têm "cheiro" de humano.

```bash
python3 scripts/auditoria_rag.py
```

**Output:** `relatorios/auditoria_rag_padroes.csv`

**O que procurar:**
- Coluna `veredicto`: Filtrar por `HUMANO` ou `INCERTO`
- Coluna `score_medio`: Scores negativos (< -0.15) indicam forte suspeita

**Resultado Esperado:** Lista de ~20-40 pastas suspeitas.

---

## Passo 2: Limpeza em Massa (Dry-Run Primeiro!)

**Objetivo:** Auditar TODOS os arquivos das pastas suspeitas e mover humanos para quarentena.

### 2.1 Simulação (Dry-Run)
```bash
python3 scripts/mass_cleanup.py --dry-run
```

**O que acontece:**
- Processa as 30 pastas identificadas no Passo 1
- Gera CSVs em `relatorios/` com os resultados
- **NÃO move arquivos** (apenas simula)

**Tempo estimado:** 2-4 horas (depende da CPU)

### 2.2 Revisão dos Relatórios
Confira os CSVs gerados:
```bash
ls -lh relatorios/limpeza_espectral_padrao*
```

**Verifique:**
- Quantos arquivos foram marcados como `HUMANO`
- Se faz sentido (ouça alguns se tiver dúvida)

### 2.3 Execução Real
Se estiver satisfeito com o dry-run:
```bash
python3 scripts/mass_cleanup.py
```

**O que acontece:**
- Move arquivos humanos para `quarentena_humanos/<padrao>/`
- Pastas de padrão ficam apenas com robôs

---

## Passo 3: Reconstrução do RAG

**Objetivo:** Reconstruir o índice vetorial sem os arquivos humanos.

```bash
python3 scripts/reconstruir_rag.py
```

**O que acontece:**
- Lê APENAS os arquivos que sobraram nas pastas de padrão
- Gera novo `data/vector_store.json`
- Faz backup automático do anterior

**Tempo:** ~2 minutos (mesmo para milhares de arquivos)

---

## Passo 4: Validação

**Objetivo:** Confirmar que o sistema melhorou.

### 4.1 Teste Rápido
Processe um lote de 50-100 chamadas mistas:
```bash
python3 main.py --pasta "~/teste_validacao" --organize
```

### 4.2 Compare Resultados
- Menos classificações erradas?
- RAG matching mais rápido? (menos padrões = menos comparações)

---

## 🔮 Futuro: Script Consolidado

**Em planejamento:** `scripts/manutencao_completa.py`

Ideia:
```bash
python3 scripts/manutencao_completa.py --auto
```

Faria automaticamente:
1. Auditoria RAG
2. Limpeza (com confirmação interativa)
3. Reconstrução
4. Relatório final

**Status:** Não implementado (requer aprovação do usuário)

---

## Notas Técnicas

### Por que não processar TODAS as 84 pastas?
- **Eficiência:** A auditoria inicial já validou 54 pastas como "100% robô"
- **Tempo:** Processar 84 pastas levaria ~9 horas vs 3 horas para as 30 suspeitas
- **ROI:** Rendimento de humanos nas pastas "limpas" seria < 1%

### Posso rodar a limpeza em paralelo?
**NÃO.** Diarização é pesada em CPU. O script já usa multiprocessing internamente.

### E se eu cancelar no meio?
- Os CSVs parciais são salvos a cada 10 arquivos
- Arquivos já movidos permanecem na quarentena
- Pode continuar de onde parou (manualmente ou re-executando)
