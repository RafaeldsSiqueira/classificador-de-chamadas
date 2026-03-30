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

    prompt = f"""
ATUE COMO UM ANALISTA SÊNIOR DE QUALIDADE E PERFORMANCE EM TELECOM.

Você recebeu os dados (Mailing) de uma campanha de classificação de chamadas.
Seu objetivo é gerar um RELATÓRIO DE QUALIDADE E PERFORMANCE (QA REPORT) focado em eficiência e melhorias sistêmicas.

ESTATÍSTICAS GERAIS:
Total de Chamadas: {total}
Distribuição:
{breakdown}

AMOSTRAS GUIDAS (AUDITORIA FORENSE):
{samples_text}

=== INSTRUÇÕES ===
1. Inicie obrigatoriamente abrindo a tag invisível `<analise_qa_interna>`. Dentro dela, debata passo-a-passo sobre perdas operacionais, analise o mailing sujo versus falhas técnicas (tronco mudado rápido vs secretária eletrônica). E então feche com `</analise_qa_interna>`.

2. Logo abaixo, escreva o relatório em Markdown usando EMOJIS e TABELAS, focando em MEDIDAS DE ENGENHARIA E NEGÓCIO:

# 🏆 Relatório Técnico de Qualidade e Performance - {datetime.now().strftime("%d/%m/%Y")}

## 1. Executive KPI Summary 📉
(Crie uma tabela Markdown estimando os KPIs de negócio: Taxa de Aproveitamento Líquido (Humanos), Taxa de Desperdício (Mudos+Máquina). Atribua um Score Final de Qualidade do Banco Discado de 0 a 100.)

## 2. Diagnóstico do Desperdício Operacional 🗑️
(Analise severamente as chamadas de MÁQUINA e LIGAÇÃO MUDA com base nas durações das amostras. Mostre matematicamente se é culpa de configuração técnica (tronco mudo e T-Timer incorreto) ou puramente estratégia de Mailing exausto e sujo de caixas postais.)

## 3. Sugestões de Correção Técnica (Plano de Ação de Engenharia) 📋
(Apresente 3 SUGESTÕES DE MELHORIAS TÉCNICAS que já existem como solução mas exigem atuação. Por exemplo: "Adicionar o arquivo Y na base RAG para ensinar a IA", "Parametrizar a queda do Discador para antes de X segundos caso RMS<0.05", "Higienizar prefixos do mailing via AMD nativo".)

## 4. Auditoria de Precisão (Falsos Positivos do Motor) 🎯
(Sua missão é apontar o dedo na ferida do classificador: Liste 2 a 3 amostras catalogadas como HUMANO mas que, pelo texto gerado (hallucinations curtas) ou pelo RMS ultra baixo, claramente são máquinas ou silêncio que enganaram a esteira VAD. Dê nomes aos arquivos .wav.)

---
Tom de voz: Analítico, Implacável, Matemático e Corretivo. Crie tabelas e bullet points sempre que puder para facilitar a leitura.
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

def run_audit(csv_path, output_path=None):
    if not os.path.exists(csv_path):
        print(f"❌ Arquivo não encontrado: {csv_path}")
        return None

    if output_path:
        out_path = output_path
    else:
        # Gera nome automático baseado no CSV
        dir_name = os.path.dirname(csv_path)
        base_name = os.path.basename(csv_path).replace(".csv", "")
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

    # 2. Relatório de QA / Performance (Novo)
    out_path_qa = os.path.join(dir_name, f"REVIEW_IA_QA_{base_name}.md")
    generate_qa_report(model, df, samples, out_path_qa)

def main():
    parser = argparse.ArgumentParser(description="AI Executive/QA Reviewer")
    parser.add_argument("csv_path", help="Caminho do CSV de resultados")
    parser.add_argument("--output", help="Caminho de saída opcional para o relatório técnico")
    args = parser.parse_args()

    run_audit(args.csv_path, args.output)

if __name__ == "__main__":
    main()

