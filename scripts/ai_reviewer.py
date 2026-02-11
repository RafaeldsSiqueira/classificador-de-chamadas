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
    Seleciona amostras estratégicas para a IA analisar.
    Não podemos enviar tudo (contexto limitado/custo), então focamos no que importa.
    """
    samples = []
    
    # 1. ATENDIMENTO HUMANO (Prioridade Máxima: Podem ser falsos positivos ou novas URAs)
    humanos = df[df['classificacao'].str.contains('HUMANO', case=False, na=False)]
    for _, row in humanos.head(15).iterrows(): # Limitado a 15 para não estourar prompt
        samples.append({
            "tipo": "HUMANO (Auditoria Prioritária)",
            "transcricao": row['transcricao'],
            "duracao": row['duracao'],
            "arquivo": row.get('arquivo', 'N/A'),
            "metodo": row.get('metodo', 'N/A')
        })

    # 2. IA / INCERTEZA (Onde o modelo teve dúvida)
    incertezas = df[df['classificacao'].str.contains('IA:', case=False, na=False)]
    for _, row in incertezas.head(10).iterrows():
        samples.append({
            "tipo": "INCERTEZA IA",
            "transcricao": row['transcricao'],
            "detalhes": row['detalhes'],
            "arquivo": row.get('arquivo', 'N/A'),
            "metodo": row.get('metodo', 'N/A'),
            "padrao_rag": row.get('padrao_rag', 'N/A'),
            "subcategoria": row.get('subcategoria', 'N/A')
        })

    # 3. MÁQUINA (Amostragem para verificar padrão)
    maquinas = df[df['classificacao'].str.contains('MÁQUINA|MAQUINA', case=False, na=False)]
    for _, row in maquinas.sample(n=min(5, len(maquinas)), random_state=42).iterrows():
        samples.append({
            "tipo": "MÁQUINA (Amostra)",
            "transcricao": row['transcricao'],
            "arquivo": row.get('arquivo', 'N/A'),
            "metodo": row.get('metodo', 'N/A'),
            "padrao_rag": row.get('padrao_rag', 'N/A'),
            "subcategoria": row.get('subcategoria', 'N/A')
        })
        
    # 4. SILÊNCIO/MUDO (Verificar se não há fala perdida)
    mudos = df[df['classificacao'].str.contains('MUDO', case=False, na=False)]
    # Pega os mudos com maior duração (suspeitos)
    mudos_longos = mudos.sort_values(by='duracao', ascending=False).head(5)
    for _, row in mudos_longos.iterrows():
         samples.append({
            "tipo": "MUDO LONGO (Suspeito)",
            "transcricao": row['transcricao'], # Espera-se vazio, mas vai que...
            "duracao": row['duracao'],
            "arquivo": row.get('arquivo', 'N/A'),
            "metodo": row.get('metodo', 'N/A')
        })

    return samples

def generate_executive_report(model, df, samples, output_path):
    # Estatísticas
    total = len(df)
    breakdown = df['classificacao'].value_counts().to_markdown()
    
    # Formata amostras para o prompt
    samples_text = ""
    for s in samples:
        samples_text += f"- [{s['tipo']}] Arquivo: {s['arquivo']} | Duração: {s.get('duracao', '?')}s\n"
        samples_text += f"  Transcrição: \"{s.get('transcricao', '')}\"\n"
        if 'padrao_rag' in s and s['padrao_rag']:
            samples_text += f"  Padrão RAG: {s['padrao_rag']} (Subcat: {s.get('subcategoria', '')})\n"
        if 'detalhes' in s:
            samples_text += f"  Detalhes: {s['detalhes']}\n"
        if 'metodo' in s and s['metodo']:
            samples_text += f"  Método: {s['metodo']}\n"
        samples_text += "\n"

    prompt = f"""
ATUE COMO UM CONSULTOR EXECUTIVO DE TELEFONIA E DATA SCIENCE.

Você recebeu os dados de uma campanha de classificação de chamadas (Mailing Audit).
Seu objetivo é gerar um RELATÓRIO EXECUTIVO MD (Markdown) para o gestor da operação.

ESTATÍSTICAS GERAIS:
Total de Chamadas: {total}
Distribuição:
{breakdown}

AMOSTRAS SELECIONADAS PARA SUA ANÁLISE (AUDITORIA):
{samples_text}

---

ESCREVA UM RELATÓRIO COM A SEGUINTE ESTRUTURA (Use emojis profissionais):

# 📊 Relatório Executivo de Classificação - {datetime.now().strftime("%d/%m/%Y")}

## 1. Resumo da Saúde do Mailing
(Analise a proporção de Clientes Mudos vs Atendimentos Úteis. O mailing está "sujo" (muita caixa postal/mudo) ou "rico" (muitos humanos)? Dê uma nota de 0 a 10 para a qualidade do mailing baseada na eficiência de contato.)

## 2. Análise de Anomalias e Pontos de Atenção
(Olhando as amostras de HUMANOS e INCERTEZAS: Parece haver algum padrão novo de operadora sendo confundido com humano? As classificações de IA fazem sentido? Existe algum "falso positivo" óbvio nas amostras?)

## 3. Sugestões de Ação Imediata
(Liste ações práticas. Ex: "Adicionar o arquivo X aos padrões de 'Vivo Informa'", "Verificar troncos devido ao alto índice de mudo", "Mailing com baixa efetividade, sugerir higienização".)

## 4. Auditoria de Amostras Específicas
(Liste 3 a 5 arquivos específicos das amostras que você recomenda que o humano ouça para confirmar, e diga POR QUE.)

---
Seja direto, profissional e orientado a dados. Não invente dados que não estão aqui.
"""

    print("🧠 Enviando dados para o Gemini (Isso pode levar ~10 segundos)...")
    
    report_content = None
    
    # Tenta Gemini
    # Tenta Gemini
    if model:
        try:
            response = model.models.generate_content(
                model='gemini-2.5-flash-lite',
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
    
    # Estatísticas
    total = len(df)
    breakdown = df['classificacao'].value_counts().to_markdown()
    
    # Formata amostras para o prompt
    samples_text = ""
    for s in samples:
        samples_text += f"- [{s['tipo']}] Arquivo: {s['arquivo']} | Duração: {s.get('duracao', '?')}s\n"
        samples_text += f"  Transcrição: \"{s.get('transcricao', '')}\"\n"
        if 'padrao_rag' in s and s['padrao_rag']:
            samples_text += f"  Padrão RAG: {s['padrao_rag']} (Subcat: {s.get('subcategoria', '')})\n"
        if 'detalhes' in s:
            samples_text += f"  Detalhes: {s['detalhes']}\n"
        if 'metodo' in s and s['metodo']:
            samples_text += f"  Método: {s['metodo']}\n"
        samples_text += "\n"

    prompt = f"""
ATUE COMO UM ANALISTA SÊNIOR DE QUALIDADE E PERFORMANCE EM TELECOM.

Você recebeu os dados de uma campanha de classificação de chamadas.
Seu objetivo é gerar um RELATÓRIO DE QUALIDADE E PERFORMANCE (QA REPORT) focado em eficiência operacional.

ESTATÍSTICAS GERAIS:
Total de Chamadas: {total}
Distribuição:
{breakdown}

AMOSTRAS GUIDAS (AUDITORIA):
{samples_text}

---

ESCREVA UM RELATÓRIO TÉCNICO E DIRETO COM A SEGUINTE ESTRUTURA:

# 🏆 Relatório de Qualidade e Performance - {datetime.now().strftime("%d/%m/%Y")}

## 1. Executive KPI Summary 📉
(Crie uma tabela Markdown com:)
| KPI | Valor | Status |
|---|---|---|
| Taxa de Aproveitamento (Humanos/Úteis) | % | (Bom/Médio/Ruim) |
| Taxa de Desperdício (Mudos/Máquinas) | % | (Crítico/Aceitável) |
| Score de Qualidade do Mailing (0-10) | Nota | - |

## 2. Análise de Desperdício Operacional 🗑️
(Quantifique o impacto de chamadas MUDAS e MÁQUINAS. Analise se o problema é técnico [falha de tronco] ou de negócio [mailing ruim]. Use dados para justificar.)

## 3. Auditoria de Precisão (Falsos Positivos) 🎯
(Foque exaustivamente nas amostras marcadas como HUMANO mas que parecem MÁQUINA. Isso destrói a eficiência do discador. Se houver alguma suspeita, aponte o dedo.)

## 4. Plano de Ação de Qualidade 📋
(Sugestões práticas para o time de Dados/Telecom:)
*   [Ação 1] ...
*   [Ação 2] ...

## 5. Auditoria de Amostras Específicas 🎧
(Liste os 3-5 arquivos das amostras que VOCÊ recomenda que o Analista de Qualidade ouça imediatamente para validar falhas sistêmicas. Justifique cada escolha com foco em impacto no negócio.)

---
Tom de voz: Analítico, Crítico, Orientado a Resultados. Use tabelas onde possível.
"""

    print("🧠 Enviando dados para o Gemini (Relatório QA)...")
    
    report_content = None
    if model:
        try:
            response = model.models.generate_content(
                model='gemini-2.5-flash-lite',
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
