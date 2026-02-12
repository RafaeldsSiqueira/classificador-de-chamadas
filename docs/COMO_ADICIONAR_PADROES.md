# Como Adicionar Novos Padrões Conhecidos (RAG)

Este guia explica como adicionar novos padrões de atendimento (ex: caixas postais específicas, mensagens de operadora, atendimentos digitais) ao sistema de Inteligência Artificial para melhorar a classificação automática.

## O que é o RAG?

O RAG (Retrieval-Augmented Generation) é a memória do classificador. Ele armazena exemplos de áudios conhecidos e suas transcrições. Quando o sistema ouve um novo áudio, ele compara com essa memória para ver se é algo que ele já conhece.

Se o sistema encontrar um padrão similar (acima de 62% de semelhança), ele classificará automaticamente como **PADRÃO CONHECIDO** ou **ATENDIMENTO DE PADRÃO CONHECIDO**.

---

## Opção 1: Via Pasta de Áudios (Recomendado)

Use esta opção se você tem arquivos de áudio (.wav, .mp3) que representam o novo padrão.

### Passo 1: Preparar os Arquivos
1. Vá até a pasta `Audio de atendimento de padrão conhecido`.
2. Crie uma **nova pasta** com o nome do padrão (sem espaços ou caracteres especiais).
   - Exemplo: `padrao_nova_caixa_postal_vivo`
3. Coloque dentro desta pasta de 1 a 3 exemplos de áudios desse padrão.
   - O sistema usará esses áudios para "aprender" o que é esse padrão.

### Passo 2: Reconstruir a Memória
Execute o seguinte comando no terminal para atualizar o banco de dados do RAG:

```bash
python3 scripts/reconstruir_rag.py
```

O script irá:
1. Ler a nova pasta.
2. Transcrever os áudios usando inteligência artificial.
3. Gerar a "assinatura digital" (embedding) do padrão.
4. Salvar no arquivo `data/vector_store.json`.

---

## Opção 2: Via Modo Interativo (Manual)

Use esta opção se você não tem o áudio, mas sabe o texto que a atendente fala.

### Passo a Passo Manual:

1. **Rode o comando:**
   ```bash
   python3 scripts/reconstruir_rag.py --modo manual
   ```

2. **O sistema vai te fazer 3 perguntas para cada padrão:**

   *   **Pergunta 1: Nome do padrão**
       Dê um nome curto e sem espaços para identificar.
       *Exemplo:* `vivo_caixa_postal_regional_sp`

   *   **Pergunta 2: Texto de exemplo**
       Digite a frase exata que a atendente fala. Quanto mais completo, melhor.
       *Exemplo:* `Sua chamada está sendo encaminhada para a caixa de mensagens. Deixe seu recado após o sinal.`

   *   **Pergunta 3: Classificação**
       O sistema mostrará uma lista numerada (1 a 6) para você escolher o tipo:
       1. caixa postal
       2. atendimento eletrônico
       3. atendimento humano
       4. anúncio de operadora
       5. ligação muda
       6. cliente mudo

3. **Finalizar:**
   Você pode adicionar quantos quiser em sequência. Quando terminar, basta digitar `sair` em qualquer pergunta, e ele salvará tudo no arquivo de memória (`data/vector_store.json`).


---

## Como verificar se funcionou?

Você pode testar se o sistema reconhece o novo padrão executando um teste rápido (se tiver o script de teste) ou simplesmente rodando o classificador novamente em um áudio desse tipo.

O padrão aparecerá nos relatórios CSV na coluna `padrao_rag` e a classificação será `PADRÃO CONHECIDO`.

---

## Comandos e Modos Disponíveis

### Comando de Ajuda (`--help`)

Para ver a lista completa de opções e exemplos a qualquer momento, use:
```bash
python3 scripts/reconstruir_rag.py --help
```
*Isso mostrará todas as opções disponíveis no terminal.*

### Lista de Modos (`--modo`)

*   **`auto`** (Padrão): Lê automaticamente as pastas dentro de `Audio de atendimento de padrão conhecido` e atualiza o banco.
    *   *Comando:* `python3 scripts/reconstruir_rag.py` (ou `python3 scripts/reconstruir_rag.py --modo auto`)

*   **`manual`**: Abre o modo interativo para você digitar o texto e classificação manualmente.
    *   *Comando:* `python3 scripts/reconstruir_rag.py --modo manual`

### Outros Argumentos

*   **`--pasta`**: Permite especificar uma pasta diferente da padrão.
    *   *Exemplo:* `python3 scripts/reconstruir_rag.py --pasta minha_outra_pasta`

*   **`--output`**: Permite salvar o arquivo de memória em outro local.
    *   *Exemplo:* `python3 scripts/reconstruir_rag.py --output data/novo_rag.json`
