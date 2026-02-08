# 📊 Dashboard de Relatório - Guia de Uso

## ✅ Dashboard Melhorado Implementado

O relatório Excel agora inclui um **dashboard completo** com gráficos e estatísticas detalhadas.

---

## 🎯 Funcionalidades do Dashboard

### 1. **Gráfico de Pizza (Pie Chart)**
- ✅ Mostra distribuição de todas as classificações
- ✅ Percentuais visíveis em cada fatia
- ✅ Cores diferenciadas para cada categoria
- ✅ Legenda completa

### 2. **Gráfico de Barras (Column Chart)**
- ✅ Comparação visual das quantidades
- ✅ Valores exibidos em cada barra
- ✅ Facilita comparação entre categorias

### 3. **Tabela Detalhada**
- ✅ Lista todas as classificações
- ✅ Quantidade de cada uma
- ✅ Percentual formatado (ex: 33.33%)
- ✅ Ordenada por quantidade (maior para menor)

### 4. **Estatísticas Gerais**
- ✅ Total de chamadas processadas
- ✅ Número de categorias únicas
- ✅ Data/hora de geração

### 5. **Análise por Método de Classificação** (se disponível)
- ✅ Quantidade por método (RAG, CSV, Heurística, LLM, Regras)
- ✅ Percentual de uso de cada método
- ✅ Ajuda a entender eficiência do sistema

---

## 📋 Como Usar

### Opção 1: Gerar a partir de CSV existente
```bash
python generate_report.py relatorios/seu_arquivo.csv
```

### Opção 2: Usar CSV mais recente automaticamente
```bash
python generate_report.py
# O script encontra automaticamente o CSV mais recente em relatorios/
```

### Opção 3: Integrar em scripts de teste
```python
from generate_report import generate_report

# Após processar gravações e salvar CSV
generate_report("relatorios/meu_relatorio.csv")
```

---

## 📊 Estrutura do Relatório Excel

### **Aba 1: Dashboard**
- Título e informações gerais
- Tabela com distribuição de classificações
- Gráfico de Pizza (distribuição)
- Gráfico de Barras (comparação)
- Análise por método (se disponível)

### **Aba 2: Analise_Detalhada**
- Dados completos de cada gravação
- Colunas: arquivo, classificacao, detalhes, transcricao, caminho_completo
- Formatação condicional por tipo de classificação
- Transcrição formatada para leitura (quebra de linha)

---

## 🎨 Formatação Visual

### Cores no Dashboard:
- **Azul** (#5B9BD5) - Categorias principais
- **Verde** (#70AD47) - Classificações positivas
- **Amarelo** (#FFC000) - Atenção
- **Laranja** (#ED7D31) - Intermediário
- **Cinza** (#A5A5A5) - Neutro
- **Vermelho** (#FF0000) - Problemas
- **Roxo** (#7030A0) - Especial

### Formatação Condicional (Aba Detalhada):
- **Verde**: Classificações com "HUMANO"
- **Vermelho**: Classificações com "MÁQUINA"
- **Amarelo**: Classificações com "IA"

---

## 📈 Exemplo de Saída

### Dashboard mostra:
```
📊 DASHBOARD - RELATÓRIO DE CLASSIFICAÇÃO
Gerado em: 22/12/2024 00:30:15
Volume Total Processado: 30 chamadas

📈 ESTATÍSTICAS GERAIS
Total de Classificações: 30
Categorias Únicas: 6

📋 DISTRIBUIÇÃO POR CLASSIFICAÇÃO
┌─────────────────────────────┬────────────┬──────────────┐
│ Categoria                   │ Quantidade │ Percentual   │
├─────────────────────────────┼────────────┼──────────────┤
│ ATENDIMENTO DE PADRÃO...   │         10 │       33.33% │
│ ATENDIMENTO DE MÁQUINA     │          8 │       26.67% │
│ atendimento de maquina      │          6 │       20.00% │
│ cliente mudo                │          4 │       13.33% │
│ CLIENTE MUDO                │          1 │        3.33% │
│ LIGAÇÃO MUDA                │          1 │        3.33% │
└─────────────────────────────┴────────────┴──────────────┘

[Gráfico de Pizza]    [Gráfico de Barras]
```

---

## 🔧 Requisitos

- `pandas` - Para manipulação de dados
- `xlsxwriter` - Para criação de Excel com gráficos
- Python 3.6+

---

## 💡 Dicas

1. **Para melhor visualização:**
   - Abra o Excel gerado
   - Ajuste o zoom se necessário
   - Os gráficos são interativos no Excel

2. **Para relatórios grandes:**
   - O dashboard funciona com qualquer volume
   - Gráficos se ajustam automaticamente

3. **Personalização:**
   - Cores podem ser ajustadas no código
   - Tamanhos de gráficos podem ser modificados
   - Posições podem ser alteradas

---

## ✅ Status

**Implementado e Testado:**
- ✅ Dashboard completo com gráficos
- ✅ Tabela detalhada com valores
- ✅ Estatísticas gerais
- ✅ Análise por método
- ✅ Formatação profissional
- ✅ Compatível com CSVs existentes

---

**Data:** 2024-12-22  
**Status:** ✅ Pronto para uso



