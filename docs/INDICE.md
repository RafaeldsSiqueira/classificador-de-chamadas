# 📚 Índice de Documentação - v3.3

Este diretório contém toda a documentação técnica e estratégica do projeto **Classificador de Chamadas Híbrido**.

---

## 🚀 Documentação Principal (v3.3 - Atual)

### Documentação Técnica

*   **[DOCUMENTATION.md](DOCUMENTATION.md)** ⭐
    *   **Manual Técnico Oficial do Sistema (v3.3)**
    *   Arquitetura completa: RAG + LLM + Processamento Paralelo
    *   Dual-Pass Transcription, Near-Miss Logic, Voicemail Rescue
    *   Última atualização: 08/02/2026

*   **[API_REFERENCE.md](API_REFERENCE.md)** 📖
    *   **Referência Completa da API dos Módulos `src/`**
    *   `CallClassifier`, `SmartCallClassifier`, `RagSearchEngine`
    *   `padroes_operadoras`, `diarization`, `generate_report`
    *   Exemplos de código, parâmetros, tipos de retorno
    *   Última atualização: 08/02/2026

*   **[SCRIPTS_REFERENCE.md](SCRIPTS_REFERENCE.md)** 🛠️
    *   **Referência Completa de Scripts Utilitários**
    *   10 scripts documentados: processamento_lote, reconstruir_rag, ai_reviewer, limpar_padroes_humanos, etc.
    *   Quando usar, argumentos, exemplos, workflows recomendados
    *   Última atualização: 08/02/2026

*   **[manual_do_usuario.md](manual_do_usuario.md)** 👤
    *   **Manual do Usuário Final**
    *   Glossário de colunas CSV/Excel
    *   Como interpretar resultados de classificação
    *   Última atualização: 08/02/2026

*   **[ESTRUTURA_PROJETO.txt](ESTRUTURA_PROJETO.txt)** 📁
    *   **Árvore de Diretórios do Projeto**
    *   Estrutura atual v3.3 documentada
    *   Última atualização: 08/02/2026

### README Principal

*   **[../README.md](../README.md)** 🏠
    *   Visão geral do projeto v3.3
    *   Quick start e instalação
    *   Roadmap v4.0 (Março 2026)
    *   Changelog completo (v3.1, v3.2, v3.3)

---

## 💼 Estratégia e Negócio

*   **[business/BUSINESS_STRATEGY.md](business/BUSINESS_STRATEGY.md)**
    *   Análise de monetização e Business Case
    *   Produtos (Auditoria, Limpeza de Mailing)
    *   Roadmap para SaaS na nuvem

*   **[business/APRESENTACAO_EXECUTIVA.md](business/APRESENTACAO_EXECUTIVA.md)**
    *   Apresentação executiva do projeto
    *   Métricas, ROI, benefícios

---

## 🚀 Planejamento Futuro (v4.0)

*   **[planejamento_futuro_api/plano_implementacao_api.md](planejamento_futuro_api/plano_implementacao_api.md)**
    *   Roadmap detalhado v4.0: API REST + Frontend
    *   FastAPI, React, Dashboard Analytics

*   **[planejamento_futuro_api/tarefas_roadmap_completo.md](planejamento_futuro_api/tarefas_roadmap_completo.md)**
    *   Tarefas detalhadas do roadmap v4.0

*   **[planning/CHECKLIST_PRODUCAO.md](planning/CHECKLIST_PRODUCAO.md)**
    *   Checklist de preparação para produção

*   **[planning/DASHBOARD_RELATORIO.md](planning/DASHBOARD_RELATORIO.md)**
    *   Especificações de dashboard e relatórios

---

## 🗃️ Documentação Histórica (Arquivo)

**Localização:** `docs/archive/`

A pasta `archive/` contém **47 documentos históricos**, incluindo:
- Versões antigas de código (v1.0, v2.0)
- Planejamentos e implementações anteriores
- Relatórios de correções e melhorias
- Documentação LLM antiga
- Task lists de sessões passadas

### Documentos Arquivados Importantes:

*   **archive/DOCUMENTATION_LLM.md**
    *   Documentação LLM v2.0 (arquivada)
    *   Conteúdo integrado em `DOCUMENTATION.md`

*   **archive/RELATORIO_FINAL_CORRECOES.md**
    *   Histórico de correções v3.0-v3.2
    *   Integrado no changelog de `DOCUMENTATION.md`

*   **archive/classifier.py**
    *   Código v1.0 original (160 linhas)
    *   Substituído por `src/classifier.py` (1232 linhas)

---

## 📊 Estrutura de Documentação Atual (v3.3)

```
docs/
├── DOCUMENTATION.md              (Técnica Principal - 23KB)
├── API_REFERENCE.md              (API src/ - 18KB)
├── manual_do_usuario.md          (Usuário - 9KB)
├── ESTRUTURA_PROJETO.txt         (Estrutura)
├── INDICE.md                     (Este arquivo)
│
├── business/                     (2 arquivos)
│   ├── BUSINESS_STRATEGY.md
│   └── APRESENTACAO_EXECUTIVA.md
│
├── planning/                     (2 arquivos)
│   ├── CHECKLIST_PRODUCAO.md
│   └── DASHBOARD_RELATORIO.md
│
├── planejamento_futuro_api/      (2 arquivos)
│   ├── plano_implementacao_api.md
│   └── tarefas_roadmap_completo.md
│
└── archive/                      (47 arquivos históricos)
```

---

## 🎯 Guia de Leitura Recomendado

### Para Desenvolvedores:
1. `README.md` (visão geral)
2. `DOCUMENTATION.md` (arquitetura completa)
3. `API_REFERENCE.md` (API dos módulos)
4. `manual_do_usuario.md` (interpretação de resultados)

### Para Usuários Finais:
1. `README.md` (como usar)
2. `manual_do_usuario.md` (entender resultados)

### Para Stakeholders:
1. `business/APRESENTACAO_EXECUTIVA.md`
2. `business/BUSINESS_STRATEGY.md`
3. `planejamento_futuro_api/plano_implementacao_api.md`

---

## 🔍 Versões do Sistema

| Versão | Data | Documentação |
|--------|------|--------------|
| **v3.3** | Fev 2026 | `DOCUMENTATION.md` (atual) ⭐ |
| v3.2 | Jan 2026 | Integrada em v3.3 |
| v3.1 | Jan 2026 | Integrada em v3.3 |
| v3.0 | Dez 2024 | Integrada em v3.3 |
| v2.0 | ~ 2024 | `archive/DOCUMENTATION_V2_MAIN.md` |
| v1.0 | ~ 2024 | `archive/classifier.py` |

---

**Última atualização:** 08/02/2026 (v3.3)  
**Documentos Ativos:** 10 (core) + 47 (archive)  
**Próxima Versão:** v4.0 (Março 2026 - API + Frontend)
