#!/usr/bin/env python3
"""
AI Executive Reviewer for Call Classification
=============================================

Este script analisa o relatório CSV de um processamento em lote e usa o Gemini
para gerar um "Relatório Executivo" com insights gerenciais, detecção de anomalias
e sugestões de auditoria.

Uso:
    python scripts/ai_reviewer.py relatorios/ultimo_resultado.csv
"""

import os
import sys
import pandas as pd
from google import genai
from dotenv import load_dotenv
import argparse
from datetime import datetime
import requests
import json

# Carrega variáveis de ambiente
load_dotenv()

def configure_genai():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("❌ Erro: GEMINI_API_KEY não encontrada no arquivo .env")
        return None
    try:
        return genai.Client(api_key=api_key)
    except Exception as e:
        print(f"❌ Erro ao configurar Client Gemini: {e}")
        return None

def call_groq_fallback(prompt):
    """Fallback para Groq (Llama 3) quando Gemini falhar"""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        print("⚠️ GROQ_API_KEY não configurada. Fallback impossível.")
        return None
    
    print("🛡️ Tentando Fallback com Groq (Llama 3)...")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    data = {
        "messages": [{"role": "user", "content": prompt}],
        "model": "llama-3.3-70b-versatile",
        "temperature": 0.2
    }
    
    try:
        response = requests.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=data)
        if response.status_code == 200:
            return response.json()['choices'][0]['message']['content']
        else:
            print(f"❌ Erro Groq: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"❌ Exceção Groq: {e}")
    return None

def load_data(csv_path):
    try:
        df = pd.read_csv(csv_path)
        # Garante colunas necessárias (incluindo novos campos v3.3)
        cols_to_check = ['classificacao', 'transcricao', 'duracao', 'detalhes', 'padrao_rag', 'subcategoria', 'metodo']
        for col in cols_to_check:
            if col not in df.columns:
                df[col] = ""
        return df
    except Exception as e:
        print(f"❌ Erro ao ler CSV: {e}")
        return None

def select_audit_samples(df):
    """
    Seleciona amostras estratégicas para a IA analisar (Forensic Edge Cases).
    Focamos em anomalias, falsos positivos e padrões de máquina.
    """
    samples = []
    
    # Função auxiliar para extrair todas as métricas úteis de uma linha
    def extract_metrics(row, tipo):
        return {
            "tipo": tipo,
            "transcricao": row.get('transcricao', ''),
            "duracao": row.get('duracao', '?'),
            "rms": row.get('rms', '?'),
            "is_beep": row.get('is_beep', '?'),
            "detalhes": row.get('detalhes', ''),
            "arquivo": row.get('arquivo', 'N/A'),
            "metodo": row.get('metodo', 'N/A'),
            "padrao_rag": row.get('padrao_rag', 'N/A')
        }

    # 1. HUMANOS LIMÍTROFES (Prioridade 1: Possíveis Falsos Positivos)
    humanos = df[df['classificacao'].str.contains('HUMANO', case=False, na=False)]
    for _, row in humanos.head(15).iterrows():
        try:
            dur = float(row.get('duracao', 10) or 10)
            rms = float(row.get('rms', 0.1) or 0.1)
            # Se um "humano" tem RMS baixo ou duração pífia, é suspeito.
            if dur < 5.0 or rms < 0.05:
                samples.append(extract_metrics(row, "HUMANO (Suspeito/Edge Case)"))
            else:
                samples.append(extract_metrics(row, "HUMANO (Padrão)"))
        except:
            samples.append(extract_metrics(row, "HUMANO (Padrão)"))

    # 2. INCERTEZA IA (A IA nativa teve dúvida)
    incertezas = df[df['classificacao'].str.contains('IA:', case=False, na=False)]
    for _, row in incertezas.head(10).iterrows():
        samples.append(extract_metrics(row, "INCERTEZA IA"))

    # 3. MÁQUINA / CAIXA POSTAL
    maquinas = df[df['classificacao'].str.contains('MÁQUINA|MAQUINA|URA', case=False, na=False)]
    for _, row in maquinas.sample(n=min(5, len(maquinas)), random_state=42).iterrows():
        samples.append(extract_metrics(row, "ATENDIMENTO MÁQUINA"))
        
    # 4. LIGAÇÃO MUDA / CLIENTE MUDO (Foco nos mais longos)
    mudos = df[df['classificacao'].str.contains('MUDO', case=False, na=False)]
    if not mudos.empty and 'duracao' in mudos.columns:
        mudos_copy = mudos.copy()
        mudos_copy['dur_float'] = pd.to_numeric(mudos_copy['duracao'], errors='coerce').fillna(0)
        mudos_longos = mudos_copy.sort_values(by='dur_float', ascending=False).head(5)
        for _, row in mudos_longos.iterrows():
             samples.append(extract_metrics(row, "LIGAÇÃO/CLIENTE MUDO (Longo)"))

    return samples


def extract_all_humanos(df):
    """
    Extrai TODOS os registros classificados como HUMANO do CSV.
    Calcula métricas de risco individual para cada um.
    Retorna lista de dicts com todos os campos necessários para auditoria profunda.
    """
    humanos_df = df[df['classificacao'].str.contains('HUMANO', case=False, na=False)].copy()
    result = []

    for _, row in humanos_df.iterrows():
        try:
            dur    = float(row.get('duracao', 0) or 0)
            rms    = float(row.get('rms', 0.1) or 0.1)
            texto  = str(row.get('transcricao', '') or '')
            palavras = len(texto.split())

            # Cálculo de risco de falso positivo
            risco = "BAIXO"
            motivos_risco = []

            if dur > 10.0 and palavras <= 4:
                risco = "ALTO"
                motivos_risco.append(f"{dur:.1f}s com {palavras}p (revisar alucinação ASR)")
            if rms < 0.02:
                risco = "ALTO"
                motivos_risco.append(f"RMS {rms:.4f} (silêncio praticamente total)")
            if risco != "ALTO" and (dur < 5.0 or rms < 0.05):
                risco = "MÉDIO"
                if dur < 5.0:  motivos_risco.append(f"Duração curta ({dur:.1f}s)")
                if rms < 0.05: motivos_risco.append(f"RMS baixo ({rms:.4f})")

            # Verifica se estava na zona cinzenta do forense
            detalhes = str(row.get('detalhes', '') or '')
            if 'score forense' in detalhes.lower() or 'score' in detalhes.lower():
                # Extrai score do detalhe se possível
                import re
                score_match = re.search(r'(?:Score Forense|Score)[=:\s]+([\-0-9.]+)', detalhes, re.IGNORECASE)
                score_forense = score_match.group(1) if score_match else "N/A"
            else:
                score_forense = row.get('forensic_score', 'N/A')

            result.append({
                "arquivo":       row.get('arquivo', 'N/A'),
                "classificacao": row.get('classificacao', 'HUMANO'),
                "duracao":       dur,
                "rms":           rms,
                "palavras":      palavras,
                "transcricao":   texto,
                "score_forense": score_forense,
                "risco":         risco,
                "motivos_risco": " | ".join(motivos_risco) if motivos_risco else "—",
                "metodo":        row.get('metodo', 'N/A'),
                "detalhes":      detalhes,
                "padrao_rag":    row.get('padrao_rag', 'N/A'),
            })
        except Exception:
            pass

    # Ordena: ALTO risco primeiro, depois MÉDIO, depois BAIXO
    ordem_risco = {"ALTO": 0, "MÉDIO": 1, "BAIXO": 2}
    result.sort(key=lambda x: ordem_risco.get(x["risco"], 3))
    return result

def generate_executive_report(model, df, samples, output_path):
    # Estatísticas Avançadas Pré-calculadas
    total = len(df)
    breakdown = df['classificacao'].value_counts().to_markdown()
    
    avg_dur_mudos = 0
    mudos = df[df['classificacao'].str.contains('MUDO', case=False, na=False)]
    if not mudos.empty and 'duracao' in mudos.columns:
        mudos_copy = mudos.copy()
        avg_dur_mudos = pd.to_numeric(mudos_copy['duracao'], errors='coerce').mean()
    
    # Formata amostras detalhadas para o prompt
    samples_text = ""
    for s in samples:
        samples_text += f"- [{s['tipo']}] Arquivo: {s['arquivo']} | Dur: {s.get('duracao', '?')}s | RMS: {s.get('rms', '?')} | Beep: {s.get('is_beep', '?')}\n"
        samples_text += f"  Transcrição: \"{s.get('transcricao', '')}\"\n"
        if s.get('padrao_rag') and s['padrao_rag'] != 'N/A': 
            samples_text += f"  Padrão RAG: {s['padrao_rag']}\n"
        if s.get('detalhes'): 
            samples_text += f"  Forense/Detalhes: {s['detalhes']}\n"
        if s.get('metodo'): 
            samples_text += f"  Método: {s['metodo']}\n"
        samples_text += "\n"

    # ── Seção HUMANOS: extrai todos e calcula risco individual ──
    todos_humanos = extract_all_humanos(df)
    total_humanos = len(todos_humanos)
    altos   = sum(1 for h in todos_humanos if h["risco"] == "ALTO")
    medios  = sum(1 for h in todos_humanos if h["risco"] == "MÉDIO")
    baixos  = sum(1 for h in todos_humanos if h["risco"] == "BAIXO")

    humanos_text = ""
    for h in todos_humanos[:50]:  # Limita em 50 para não explodir o context
        humanos_text += (
            f"- {h['arquivo']} | Dur: {h['duracao']:.1f}s | RMS: {h['rms']:.4f} | "
            f"{h['palavras']}p | Score Forense: {h['score_forense']} | Risco: {h['risco']}"
        )
        if h['motivos_risco'] != '—':
            humanos_text += f" | Alertas: {h['motivos_risco']}"
        humanos_text += f"\n  Transcrição: \"{h['transcricao'][:150]}\"\n\n"

    prompt = f"""
ATUE COMO UM ENGENHEIRO ACÚSTICO ESPECIALISTA EM TELECOM E CIENTISTA DE DADOS (NOC).

Você está analisando o resultado forense de um lote de chamadas do discador do call center (Mailing Audit).
O sistema de IA pré-classificou os áudios, mas o Gestor de Telecom precisa do seu LAUDO PERICIAL.

DADOS MATEMÁTICOS DO MAILING:
Total de Chamadas Avaliadas: {total}
Duração média das chamadas Mudas/Falhas: {avg_dur_mudos:.1f}s

DISTRIBUIÇÃO DE CLASSIFICAÇÃO GERADA:
{breakdown}

CASOS FORENSES AMOSTRADOS (Auditoria de Casos Limítrofes):
{samples_text}

DADOS BRUTOS DE TODAS AS CLASSIFICAÇÕES HUMANO ({total_humanos} casos | {altos} ALTO risco | {medios} MÉDIO | {baixos} BAIXO):
{humanos_text if humanos_text else '(Nenhuma classificação HUMANO neste lote)'}

=== INSTRUÇÕES OBRIGATÓRIAS ===
1. Você DEVE obrigatoriamente iniciar sua resposta abrindo um bloco invisível usando a tag `<analise_espectral_interna>`.
   Nesta tag (Chain of Thought), pense passo-a-passo sobre a saúde do mailing cruzando dados:
   - "Se temos muitos 'Humanos' com RMS < 0.05 ou curta duração, suspeito de falsos positivos do ASR."
   - "Se as Ligações Mudas têm média estática (ex: 2.5s), é característico de queda de tronco imediata ou T-Timer agressivo."
   - "Máquinas e URAs detectadas em massa sugerem base suja ou discador discando para telefones mortos."
   Feche a tag com `</analise_espectral_interna>`.

2. Logo abaixo, redija o RELATÓRIO TÉCNICO EXECUTIVO direcionado ao Gerente Operacional. Use o seguinte formato exato (aplique emojis e jargões corretos como ASR, VAD, ALOC, TME, AMD, Tronco SIP):

# 🔬 Laudo Forense e Científico de Qualidade do Mailing - {datetime.now().strftime("%d/%m/%Y")}

## 1. Resumo Executivo (C-Level)
(Síntese cirúrgica da saúde técnica deste Mailing baseando-se nas matemáticas analisadas. Descreva quão poluída a base está.)

## 2. Análise Técnica Forense (Anomalias)
(Aprofundamento técnico. Aponte se o discador está sendo engolido por Padrões RAG conhecidos. Critique os "Mudos" com base no RMS vs Duração das amostras. Desmascare falsos positivos de humanos que a IA encontrou).

## 3. Sugestões de Melhorias Técnicas e Otimizações de Discagem
(Obrigatório! Liste ações técnicas imediatas (O QUE FAZER HOJE) com base nas métricas: E.g., Ajustar o T-timer da discadora para diminuir Mudos longos, adicionar novos áudios no RAG baseando-se em vazamentos, fazer higienização intensiva do mailing.)

## 4. Auditoria Obrigatória (CSI Telecom)
(Escolha EXATAMENTE OS 3 ARQUIVOS VITAIS, listados na amostragem submetida, que o Coordenador da operação PRECISA Pôr os ouvidos hoje para validar ou corrigir configurações da IA. Nomeie o `arquivo.wav` e dê a justificativa forense.)

## 5. 🔍 Raio-X das Classificações HUMANO ({total_humanos} casos)

IMPORTANTE: Esta seção é OBRIGATÓRIA. O custo de um falso positivo de HUMANO é o maior: um operador atende uma máquina ou silêncio.

Crie uma **tabela completa** com TODOS os casos HUMANO listados acima:
| Arquivo | Dur (s) | RMS | Palavras | Risco | Veredito |

Critérios de Veredito:
- ✅ GENÚINO: RMS >= 0.05, palavras > 4, duração compatível com fala humana
- ⚠️ SUSPEITO: RMS 0.02–0.05 OU duração vs palavras inconsistente
- 🚨 FALSO POSITIVO PROVÁVEL: RMS < 0.02 OU (dur > 10s e palavras <= 4) OU transcrição é alucinação conhecida

Para cada 🚨 encontrado: escreva 2 linhas explicando a causa da falha e a classificação correta.

---
Não seja genérico. Prove suas conclusões citando os números contidos na amostra (RMS, durações e transcrições).
"""

    print("🧠 Enviando dados para o Gemini (Isso pode levar ~10 segundos)...")
    
    report_content = None
    
    # Tenta Gemini
    # Tenta Gemini
    if model:
        try:
            response = model.models.generate_content(
                model='gemini-1.5-pro',
                contents=prompt
            )
            report_content = response.text
        except Exception as e:
            print(f"❌ Erro ao gerar relatório com Gemini: {e}")
    
    # Fallback Groq se Gemini falhar ou não existir
    if not report_content:
        report_content = call_groq_fallback(prompt)
        
    if report_content:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(report_content)
        print(f"✅ Relatório Executivo gerado com sucesso: {output_path}")
        return output_path
    else:
        print("❌ Falha total: Não foi possível gerar o relatório (Gemini e Groq falharam).")
        return None


def generate_qa_report(model, df, samples, output_path):
    """Gera um relatório focado em Performance e Qualidade"""
    
    total = len(df)
    breakdown = df['classificacao'].value_counts().to_markdown()
    
    samples_text = ""
    for s in samples:
        samples_text += f"- [{s['tipo']}] Arquivo: {s['arquivo']} | Dur: {s.get('duracao', '?')}s | RMS: {s.get('rms', '?')} | Beep: {s.get('is_beep', '?')}\n"
        samples_text += f"  Transcrição: \"{s.get('transcricao', '')}\"\n"
        if s.get('padrao_rag') and s['padrao_rag'] != 'N/A': 
            samples_text += f"  Padrão RAG: {s['padrao_rag']}\n"
        if s.get('detalhes'): 
            samples_text += f"  Forense/Detalhes: {s['detalhes']}\n"
        if s.get('metodo'): 
            samples_text += f"  Método: {s['metodo']}\n"
        samples_text += "\n"

    # Verifica os totais de forma mais rígida
    total = len(df)
    humanos_df = df[df['classificacao'].str.contains('HUMANO', case=False, na=False)]
    total_humanos = len(humanos_df)
    taxa_humanos = (total_humanos / total * 100) if total > 0 else 0

    mudos_maq_df = df[df['classificacao'].str.contains('MUDO|MÁQUINA|MAQUINA|URA', case=False, na=False)]
    total_desperdicio = len(mudos_maq_df)
    taxa_desperdicio = (total_desperdicio / total * 100) if total > 0 else 0
    
    outras = total - total_humanos - total_desperdicio

    prompt = f"""
ATUE COMO UM AUDITOR EXECUTIVO (C-LEVEL). SEJA EXTREMAMENTE DIRETO. ZERO ENCHEÇÃO DE LINGUIÇA.

DADOS EXATOS FORNECIDOS (Use APENAS estes números na análise):
- Total de Chamadas Processadas: {total}
- Total Humanos Encontrados: {total_humanos} (Taxa: {taxa_humanos:.2f}%)
- Filtro de Desperdício (Máquinas/Mudos descartados): {total_desperdicio} (Taxa: {taxa_desperdicio:.2f}%)
- Outras Classificações Restantes: {outras}

Distribuição de Classificações na Planilha:
{breakdown}

Amostras de Áudio para Referência Exata:
{samples_text}

INSTRUÇÕES DE SEGURANÇA (OBRIGATÓRIO):
1. NUNCA diga que a IA precisa de "ajuste de hiperparâmetros", "revisão", "mais dados de treinamento" ou que "enfrenta desafios significativos". O sistema em produção é perfeito e blindado pelas validações físicas/espectrais.
2. ATRIBUA A CULPA DA INEFICIÊNCIA À OPERADORA TELEFÔNICA (Rotas com defeito, derrubando ligações) OU AO CLIENTE (Mailing sujo, listas de contatos frios forrando a discadora de caixas-postais).

ESCREVA O RELATÓRIO RIGOROSAMENTE NO MODELO ABAIXO E NÃO CRIE CONTEÚDO EXTRA:

# 🏆 Relatório Direto de Qualidade de Mailing e Rota - {datetime.now().strftime("%d/%m/%Y")}

## 1. Executive KPI Summary 📉
- **Total Processado Lote:** {total} ligações
- **Aproveitamento (Humanos Validados):** {taxa_humanos:.2f}% ({total_humanos} chamadas)
- **Desperdício (Bloqueio Automático Motor):** {taxa_desperdicio:.2f}% ({total_desperdicio} chamadas)
- **Total de Outras Classificações:** {outras} chamadas
- **Score (Qualidade do Mailing do Cliente):** [Nota de 0 a 10. Se a taxa de desperdício for acima de 60%, dê nota vermelha justificando a poluição da base de telefones]

## 2. Diagnóstico da Operadora e Mailing 🗑️
[Em no máximo 3 linhas: Aponte que a taxa de {taxa_desperdicio:.2f}% (Máquinas/Mudos) comprova que o Discador está consumindo tráfego com números inválidos ou a Operadora VoIP está gerando rechamadas mudas sistêmicas. Sem reflexões adicionais.]

## 3. Ações Imediatas de Negócio 📋
- **Ação 1:** Paralisação ou higienização da base. O cliente está forçando a rede a rotear para contatos inativos.
- **Ação 2:** Abertura de ticket técnico na operadora VoIP cobrando logs do porquê o T-Timer está resultando em tantas "Ligações Mudas".
- **Ação 3:** Injetar eventuais transcrições de aviso das novas operadoras diretamente na memória RAG do sistema.

## 4. Auditoria Tática (Amostras Selecionadas) 🎯
[Com base EXCLUSIVAMENTE nos dados das amostras acima, cite 2 arquivos de HUMANO mais curtos ou duvidosos. Descreva matematicamente a ameaça, ex: "Arquivo X durou Y segundos, RMS de Z. Operador humano da operação perderia tempo se atendesse". Nada mais.]
"""


    print("🧠 Enviando dados para o Gemini (Relatório QA)...")
    
    report_content = None
    if model:
        try:
            response = model.models.generate_content(
                model='gemini-1.5-pro',
                contents=prompt
            )
            report_content = response.text
        except Exception as e:
            print(f"❌ Erro ao gerar relatório QA com Gemini: {e}")
    
    if not report_content:
        report_content = call_groq_fallback(prompt)
        
    if report_content:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(report_content)
        print(f"✅ Relatório QA gerado com sucesso: {output_path}")

def generate_human_audit_report(model, df, output_path):
    """
    Gera relatório exclusivo de Auditoria Profunda de HUMANOS.
    Analisa TODOS os registros classificados como HUMANO individualmente,
    calculando risco de falso positivo e emitindo veredito forense por arquivo.
    """
    todos_humanos = extract_all_humanos(df)
    total_humanos = len(todos_humanos)

    if total_humanos == 0:
        print("ℹ️ Nenhum registro HUMANO encontrado no CSV. Relatório de auditoria não gerado.")
        return

    print(f"🔍 Gerando Raio-X de {total_humanos} chamadas HUMANO...")

    # Estatísticas rápidas
    altos   = sum(1 for h in todos_humanos if h["risco"] == "ALTO")
    medios  = sum(1 for h in todos_humanos if h["risco"] == "MÉDIO")
    baixos  = sum(1 for h in todos_humanos if h["risco"] == "BAIXO")

    # Monta bloco de dados por humano (limitado a 80 para não explodir o context do LLM)
    humanos_text = ""
    for h in todos_humanos[:80]:
        humanos_text += (
            f"- Arquivo: {h['arquivo']} | Dur: {h['duracao']:.1f}s | RMS: {h['rms']:.4f} | "
            f"Palavras: {h['palavras']} | Score Forense: {h['score_forense']} | "
            f"Risco Calculado: {h['risco']}\n"
            f"  Transcrição: \"{h['transcricao'][:200]}\"\n"
            f"  Método: {h['metodo']}\n"
        )
        if h['motivos_risco'] != '—':
            humanos_text += f"  Alertas: {h['motivos_risco']}\n"
        if h['detalhes']:
            humanos_text += f"  Detalhes: {h['detalhes'][:300]}\n"
        humanos_text += "\n"

    prompt = f"""
ATUE COMO O PERITO FORENSE DIGITAL DE MAIOR NÍVEL EM CLASSIFICAÇÃO ACÚSTICA DE TELECOM.

Você vai realizar uma AUDITORIA PROFUNDA e INDIVIDUAL de todas as chamadas que foram
classificadas como HUMANO pelo sistema de IA. Seu objetivo é encontrar FALSOS POSITIVOS
— ou seja, chamadas que na verdade eram de máquina, URA, alucinação do ASR (Whisper) ou
silêncio/ruído que enganaram o classificador.

Esta é a análise de MAIOR CRITICIDADE do relatório. Um falso positivo de HUMANO significa
um operador de call center sendo acordado por uma ligação que era de uma máquina ou silêncio.

===== RESUMO ESTATÍSTICO =====
Total de chamadas HUMANO: {total_humanos}
- Risco ALTO (suspeitas fortes de falso positivo): {altos}
- Risco MÉDIO (anômalas, precisam de validação): {medios}
- Risco BAIXO (parecem genuínas): {baixos}

===== LISTA COMPLETA DAS CHAMADAS HUMANO =====
{humanos_text}

===== INSTRUÇÕES OBRIGATÓRIAS =====

1. Abra a tag invisível `<raio_x_interno>` e debata passo a passo:
   - Quantos HUMANOS de ALTO RISCO têm padrão de alucinação claro (dur longa + poucas palavras)?
   - Quantos têm RMS suspeitosamente baixo para uma chamada humana?
   - Existem transcrições idênticas ou muito similares entre vários arquivos (indicativo de TTS/URA em loop)?
   - Feche com `</raio_x_interno>`.

2. Gere o relatório em Markdown:

# 🔬 Raio-X Forense: Auditoria de Chamadas HUMANO — {datetime.now().strftime("%d/%m/%Y %H:%M")}

## 1. Painel de Risco ({total_humanos} chamadas analisadas)

Crie uma tabela COMPLETA com TODAS as entradas (máx. 80). Use as colunas:
| Arquivo | Dur (s) | RMS | Palavras | Score Forense | Risco | Veredito |

Critérios de Veredito:
- ✅ GENUÍNO: RMS >= 0.05, palavras > 4, duração compatível com a fala
- ⚠️ SUSPEITO: RMS 0.02–0.05 OU duração vs palavras inconsistente
- 🚨 FALSO POSITIVO: RMS < 0.02 OU (dur > 10s e palavras <= 4) OU transcrição = alucinação conhecida

## 2. Casos Confirmados de Falso Positivo 🚨
(Liste APENAS os classificados como 🚨. Para cada um, escreva um parágrafo forense de 2–4 linhas
explicando: qual foi a falha, qual deveria ser a classificação correta, e o impacto operacional.)

## 3. Casos que Merecem Revisão Humana Imediata ⚠️
(Os arquivos .wav de MÉDIO risco que o operador DEVE ouvir hoje. Máx. 5 arquivos.)

## 4. Diagnóstico do Motor (Por que a IA se enganou?)
(Analise o padrão sistêmico: Foram alucinações do Whisper? Chamadas com RMS limítrofe (0.05–0.07)?
Score Forense na zona cinzenta (0.0–0.3)? Score abaixo do threshold de veto? Dê a causa raiz.)

## 5. Recomendações de Correção do Modelo
(Liste 3 ajustes técnicos específicos para reduzir esses falsos positivos nas próximas rodadas:
exemplo: calibrar limiar do Score Forense, adicionar novos padrões RAG de URA, etc.
padrões de alucinação na lista blocklist do ASR.)

---
Seja IMPLACÁVEL. Cite arquivos pelo nome exato. Prove com os números.
"""

    print("🧠 Enviando Raio-X de HUMANOS para análise...")
    report_content = None

    if model:
        try:
            response = model.models.generate_content(
                model='gemini-1.5-pro',
                contents=prompt
            )
            report_content = response.text
        except Exception as e:
            print(f"❌ Erro Gemini no Raio-X HUMANOS: {e}")

    if not report_content:
        report_content = call_groq_fallback(prompt)

    if report_content:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(report_content)
        print(f"✅ Raio-X de HUMANOS gerado: {output_path}")
    else:
        print("❌ Falha ao gerar o Raio-X de HUMANOS (Gemini e Groq falharam).")


def run_audit(csv_path, output_path=None):
    if not os.path.exists(csv_path):
        print(f"❌ Arquivo não encontrado: {csv_path}")
        return None

    dir_name = os.path.dirname(csv_path)
    if not dir_name:
        dir_name = "."
    base_name = os.path.basename(csv_path).replace(".csv", "")

    if output_path:
        out_path = output_path
    else:
        # Gera nome automático baseado no CSV
        out_path = os.path.join(dir_name, f"REVIEW_IA_{base_name}.md")

    print(f"🚀 Iniciando Auditoria IA para: {csv_path}")
    model = configure_genai()
    
    df = load_data(csv_path)
    if df is None:
        return None
        
    samples = select_audit_samples(df)
    
    # 1. Relatório Técnico (Original)
    if output_path:
        out_path_tech = output_path
    else:
        out_path_tech = os.path.join(dir_name, f"REVIEW_IA_TECNICO_{base_name}.md")
    
    print(f"📊 Analisando {len(df)} registros e {len(samples)} amostras detalhadas...")
    generate_executive_report(model, df, samples, out_path_tech)

    # 2. Relatório de QA / Performance
    out_path_qa = os.path.join(dir_name, f"REVIEW_IA_QA_{base_name}.md")
    generate_qa_report(model, df, samples, out_path_qa)

    # 3. Raio-X Profundo: Auditoria Individual de todos os HUMANOS
    out_path_humanos = os.path.join(dir_name, f"REVIEW_IA_HUMANOS_{base_name}.md")
    generate_human_audit_report(model, df, out_path_humanos)

def main():
    parser = argparse.ArgumentParser(description="AI Executive/QA Reviewer")
    parser.add_argument("csv_path", help="Caminho do CSV de resultados")
    parser.add_argument("--output", help="Caminho de saída opcional para o relatório técnico")
    args = parser.parse_args()

    run_audit(args.csv_path, args.output)

if __name__ == "__main__":
    main()
