# ✅ Melhorias na Nomenclatura de Diretórios

## 🎯 Problema Identificado

Quando o sistema classificava usando a IA, estava criando diretórios com nomes como:
- `IA: ATENDIMENTO_MAQUINA/`
- `IA: atendimento de maquina/`

Isso dificultava identificar claramente:
1. Qual era a categoria real
2. Que foi classificada pela IA
3. Diferença entre classificação por regras vs IA

## 🔧 Solução Implementada

### Nova Estrutura de Nomenclatura

**Classificações por Regras:**
- `atendimento_de_maquina/`
- `ligacao_muda/`
- `cliente_mudo/`

**Classificações pela IA:**
- `atendimento_de_maquina__IA/`
- `ligacao_muda__IA/`
- `cliente_mudo__IA/`

### Melhorias Implementadas

1. **Sufixo Claro `__IA`:**
   - Indica explicitamente que foi classificado pela IA
   - Fácil de identificar visualmente
   - Permite filtragem simples

2. **Normalização Melhorada:**
   - Remove acentos (á → a, ç → c)
   - Converte para minúsculas
   - Substitui espaços por underscores
   - Remove caracteres especiais
   - Remove underscores múltiplos

3. **README Informativo:**
   - Cada pasta com `__IA` recebe um arquivo `README_IA.txt`
   - Explica que foi classificado pela IA
   - Mostra a categoria e método usado

4. **Estatísticas na Saída:**
   - Mostra quantas classificações foram pela IA vs regras
   - Facilita auditoria e análise

## 📊 Exemplo de Estrutura Criada

```
relatorios/
└── arquivos_organizados/
    ├── atendimento_de_maquina/          # Por regras (beep, gatilhos)
    ├── atendimento_de_maquina__IA/      # Pela IA
    │   ├── README_IA.txt
    │   ├── arquivo1.wav
    │   └── arquivo2.wav
    ├── ligacao_muda/                    # Por regras (RMS baixo)
    ├── cliente_mudo/                    # Por regras (duração)
    └── cliente_mudo__IA/                # Pela IA
        ├── README_IA.txt
        └── arquivo3.wav
```

## 🔍 Como Funciona

### Detecção de Classificação IA

O sistema detecta se a classificação foi pela IA verificando se começa com `"IA:"`:

```python
is_ia_classification = classification.startswith("IA:")
```

### Extração da Categoria

Remove o prefixo "IA:" para obter a categoria real:

```python
if is_ia_classification:
    category = classification[3:].strip()  # Remove "IA:"
else:
    category = classification.strip()
```

### Normalização

1. Converte para minúsculas
2. Remove acentos (usando unicodedata)
3. Substitui espaços/barras por underscore
4. Remove caracteres especiais
5. Remove underscores múltiplos

### Adição do Sufixo

```python
if is_ia_classification:
    folder_name = f"{folder_name}__IA"
```

## 📝 Exemplos de Conversão

| Classificação Original | Nome da Pasta |
|------------------------|---------------|
| `ATENDIMENTO DE MÁQUINA` | `atendimento_de_maquina/` |
| `IA: ATENDIMENTO_MAQUINA` | `atendimento_de_maquina__IA/` |
| `LIGAÇÃO MUDA` | `ligacao_muda/` |
| `IA: HUMANO` | `humano__IA/` |
| `cliente mudo` | `cliente_mudo/` |
| `IA: cliente mudo` | `cliente_mudo__IA/` |

## ✅ Benefícios

1. **Clareza:** Fácil identificar qual foi pela IA
2. **Organização:** Estrutura consistente e previsível
3. **Auditoria:** README explica origem da classificação
4. **Filtragem:** Fácil filtrar por tipo de classificação
5. **Compatibilidade:** Nomes de pastas compatíveis com sistemas de arquivos

## 🔄 Uso

A melhoria é automática quando você usa o flag `--organize`:

```bash
python classifier_llm.py --input gravações/ --output relatorio.csv --organize
```

Os arquivos serão organizados automaticamente com a nova nomenclatura.

---

**Data de Implementação:** 2025-12-21  
**Status:** ✅ Implementado e Testado



