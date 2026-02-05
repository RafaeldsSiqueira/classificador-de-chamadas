# Implementation Plan: API & Data Platform (Phase 9)

**Objetivo**: Evoluir o classificador de "Script Python" para uma "Plataforma de Dados de Voz" acessível via API, permitindo integração com BI, Dashboards e Ciência de Dados.

## 🏗️ Nova Arquitetura de Microserviços

### 1. API Gateway (FastAPI)
O script `classifier.py` será encapsulado em um servidor HTTP.
- **Rota `POST /v1/classify`**: Recebe áudio (ou link), processa e retorna JSON.
- **Rota `GET /v1/stats`**: Retorna métricas em tempo real para o Dashboard.

### 2. Async Workers (Celery/RabbitMQ)
Para aguentar picos de 1.000 chamadas simultâneas, a API não processará o áudio na hora.
- API recebe -> Joga na Fila -> Retorna "ID do Job".
- Workers (GPUs) pegam da fila -> Processam -> Salvam no Banco.

### 3. Banco de Dados SQL (PostgreSQL/SQLite)
Substituir o CSV por um banco real.
- Tabela `calls`: `id`, `audio_path`, `transcript`, `classification`, `sentiment_json`.
- Tabela `analytics`: Agregações pré-calculadas para o BI.

---

## 📊 Ciência de Dados & Valor de Negócio

Com os dados estruturados no Banco, o valor explode:

### 1. Inteligência de Vendas
- **Cruzamento**: `Tabela Chamadas (Link de áudio)` + `CRM (Venda Fechada)`.
- **Insight**: "Quais palavras os vendedores usam nas chamadas que vendem? E nas que falham?"

### 2. Marketing Check
- **Problema**: Marketing traz leads ruins ("Cliente Mudo").
- **Solução**: Dashboard mostrando "Origem dos Leads Mudos" por campanha.

### 3. Auditoria de Qualidade (QA)
- Filtrar chamadas com "Sentimento Negativo" (Detector de Raiva).
- Ouvir apenas essas 50 chamadas (em vez de 1.000 aleatórias).

---

## 📅 Roadmap Técnico
1.  [ ] Migrar lógica `classifier.py` para função reutilizável (Lib).
2.  [ ] Criar API Hello World com FastAPI.
3.  [ ] Conectar Banco de Dados.
4.  [ ] Criar Dashboard Streamlit lendo do Banco.
