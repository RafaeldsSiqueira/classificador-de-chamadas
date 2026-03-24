# Guia de Limpeza de Padrões (Anti-Humanos)

Este guia explica como usar o utilitário `scripts/limpar_padroes_humanos.py` para auditar e limpar suas pastas de "Padrões Conhecidos".

## O que ele faz?
Este script varre uma pasta de gravações (que deveriam ser apenas máquinas) e usa IA avançada para detectar **intrusos humanos** (ex: alguém que atendeu "Alô?").

Se encontrar um humano, o script **tira o arquivo da pasta** e o move para uma "Quarentena", evitando que esse arquivo errado contamine seu banco de dados de padrões.

## Como Usar

### 1. Comando Básico
Para limpar uma pasta específica de um padrão (ex: `padrao983`):

```bash
python scripts/limpar_padroes_humanos.py padrao983
```

O script vai buscar automaticamente na pasta `Audio de atendimento de padrão conhecido`.

### 2. Modo Simulação (Dry Run)
Se você quer apenas ver o que seria removido, sem mover nada de verdade:

```bash
python scripts/limpar_padroes_humanos.py padrao983 --dry-run
```

### 3. Limpar Múltiplas Pastas
Você pode passar vários nomes de uma vez:

```bash
python scripts/limpar_padroes_humanos.py padrao983 padrao540 padrao123
```

## Como ele decide quem é Humano?
O script usa 3 critérios rigorosos:
1.  **IA Generativa (LLM)**: O comando principal. Se a IA ouvir "Alô", "Quem fala", ou uma conversa real.
2.  **Diarização**: Se detectar 2 ou mais pessoas falando e trocando turnos (diálogo).
3.  **Palavras-Chave**: Busca termos como "te amo", "carente", que indicam conversas pessoais.

## Resultados
- **Arquivos Movidos**: Vão para a pasta `quarentena_humanos/<nome_do_padrao>`.
- **Relatório**: Um CSV é gerado na pasta `relatorios/limpeza_padroes_DATA.csv` com o motivo de cada remoção.
