# 📘 Guia do Usuário - Classificador de Chamadas v3.2

Este documento explica como utilizar a ferramenta de classificação automática de áudios em produção.

---

## 🚀 1. Como Processar Arquivos em Lote

A ferramenta possui um modo "Turbo" (paralelo) que utiliza todos os núcleos do processador para classificar milhares de áudios rapidamente.

### Comando Principal
No terminal, execute:

```bash
python scripts/processamento_lote.py
```

Isso irá:
1.  Buscar todos os arquivos `.wav`, `.mp3` na pasta `amostras/gravações`.
2.  Iniciar 3-4 "robôs" (workers) simultâneos.
3.  Salvar o progresso automaticamente a cada 5 arquivos.

### Opções Avançadas

| Opção | Descrição | Exemplo |
|-------|-----------|---------|
| `--pasta` | Define onde estão os áudios | `python scripts/processamento_lote.py --pasta "/meus/audios"` |
| `--workers` | Define quantos núcleos usar | `python scripts/processamento_lote.py --workers 6` (Mais rápido, usa mais RAM) |
| `--resume` | Continua de onde parou | `python scripts/processamento_lote.py --resume "relatorios/resu..."` |

---

## 📊 2. Acompanhando o Progresso

Enquanto o sistema roda, você verá logs no terminal (ou no arquivo de log se redirecionado).

### Sinais de Vida
- **✅ [150/813] arquivo.wav**: Significa que um arquivo foi concluído com sucesso.
- **RuntimeWarning**: Mensagens técnicas do `numpy`/`pyannote`. **São normais** e indicam que o sistema está trabalhando duro, ignorando silêncios.
- **💾 Checkpoint salvo**: O arquivo CSV foi atualizado no disco.

---

## 📝 3. Entendendo o Relatório (CSV)

O arquivo gerado em `relatorios/` contém as colunas:

| Coluna | Significado |
|--------|-------------|
| `arquivo` | Nome do arquivo de áudio. |
| `classificacao` | Resultado final (Humano, Máquina, Mudo, etc). |
| `detalhes` | Explicação do "Porquê". Ex: "RAG Hit (Score 0.88)" ou "Diarização: 2 falantes". |
| `transcricao` | O texto que foi reconhecido no áudio. |
| `num_speakers` | Quantas vozes detectadas (1 = Máquina, 2+ = Diálogo). |
| `rms` | Volume médio (útil para identificar áudio mudo/baixo). |

### Exemplos de Classificação:

1.  **ATENDIMENTO DE PADRÃO CONHECIDO**:
    *   O robô encontrou um match exato no banco de dados (RAG).
    *   *Ação*: Confiável pro descarte/tabulação.

2.  **ATENDIMENTO HUMANO**:
    *   Detectou diálogo entre duas pessoas ou linguagem natural ("gírias").
    *   *Ação*: Auditado pelo LLM.

3.  **ATENDIMENTO DE MÁQUINA**:
    *   Monólogo (1 falante) com palavras típicas ("recado", "sinal").

4.  **CLIENTE MUDO** (Diferencial):
    *   Cliente atendeu, há áudio de fundo (ruído, TV), mas ninguém falou nada.
    *   *Diferença*: "Ligação Muda" é silêncio digital. "Cliente Mudo" é uma pessoa ouvindo.

5.  **ANUNCIO DE OPERADORA**:
    *   Mensagens de erro ("Número inexistente", "Caixa Postal cheia").


---

## 🛠️ 4. Resolução de Problemas

### O sistema parou/travou?
Pressione `Ctrl+C`. O sistema salvará o progresso e sairá.
Para continuar, use o comando `--resume` apontando para o arquivo CSV criado.

### Erro "Rate Limit" (Gemini)
O sistema possui **Fallback Automático** para o Groq (Llama 3). Se o Gemini falhar, ele troca sozinho. Você verá avisos "🛡️ ativando Fallback" nos logs. Isso é esperado e seguro.

---

## 📂 5. Organização Automática (Novo)

Ao final do processamento, o sistema cria automaticamente um **Pacote de Entrega** na pasta:
`arquivos_classificados/DATA_HORA/`

Estrutura das pastas:
- **HUMANO/**: Todos os áudios onde pessoas atenderam. (Ideal para auditar vendas).
- **MAQUINA/**: Robôs e Secretárias.
- **MUDO-SILENCIO/**: Ligações mudas.

Além disso, gera o **Relatório Gerencial** (`relatorio_gerencial_profissional.csv`) com colunas separadas para ID do Padrão e Score, pronto para Excel.

---

**Autor**: Equipe de Desenvolvimento IA
**Data**: Fevereiro 2026
