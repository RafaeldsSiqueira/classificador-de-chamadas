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
import google.generativeai as genai
from dotenv import load_dotenv
import argparse
from datetime import datetime

# Carrega variáveis de ambiente
load_dotenv()

def configure_genai():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("❌ Erro: GEMINI_API_KEY não encontrada no arquivo .env")
        sys.exit(1)
    genai.configure(api_key=api_key)
    return genai.GenerativeModel('gemini-2.5-flash')

def load_data(csv_path):
    try:
        df = pd.read_csv(csv_path)
        # Garante colunas necessárias
        for col in ['classificacao', 'transcricao', 'duracao', 'detalhes']:
            if col not in df.columns:
                df[col] = ""
        return df
    except Exception as e:
        print(f"❌ Erro ao ler CSV: {e}")
        sys.exit(1)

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
            "arquivo": row.get('arquivo', 'N/A')
        })

    # 2. IA / INCERTEZA (Onde o modelo teve dúvida)
    incertezas = df[df['classificacao'].str.contains('IA:', case=False, na=False)]
    for _, row in incertezas.head(10).iterrows():
        samples.append({
            "tipo": "INCERTEZA IA",
            "transcricao": row['transcricao'],
            "detalhes": row['detalhes'],
            "arquivo": row.get('arquivo', 'N/A')
        })

    # 3. MÁQUINA (Amostragem para verificar padrão)
    maquinas = df[df['classificacao'].str.contains('MÁQUINA|MAQUINA', case=False, na=False)]
    for _, row in maquinas.sample(n=min(5, len(maquinas)), random_state=42).iterrows():
        samples.append({
            "tipo": "MÁQUINA (Amostra)",
            "transcricao": row['transcricao'],
            "arquivo": row.get('arquivo', 'N/A')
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
            "arquivo": row.get('arquivo', 'N/A')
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
        if 'detalhes' in s:
            samples_text += f"  Detalhes: {s['detalhes']}\n"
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
    try:
        response = model.generate_content(prompt)
        report_content = response.text
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(report_content)
            
        print(f"✅ Relatório Executivo gerado com sucesso: {output_path}")
        return report_content
    except Exception as e:
        print(f"❌ Erro ao gerar relatório com IA: {e}")
        return None

def main():
    parser = argparse.ArgumentParser(description="AI Executive Reviewer")
    parser.add_argument("csv_path", help="Caminho do CSV de resultados")
    parser.add_argument("--output", help="Caminho de saída (opcional)")
    args = parser.parse_args()

    csv_path = args.csv_path
    if not os.path.exists(csv_path):
        print(f"❌ Arquivo não encontrado: {csv_path}")
        sys.exit(1)

    if args.output:
        output_path = args.output
    else:
        # Gera nome automático baseado no CSV
        dir_name = os.path.dirname(csv_path)
        base_name = os.path.basename(csv_path).replace(".csv", "")
        output_path = os.path.join(dir_name, f"REVIEW_IA_{base_name}.md")

    print("🚀 Iniciando Auditoria IA...")
    model = configure_genai()
    df = load_data(csv_path)
    samples = select_audit_samples(df)
    
    print(f"📊 Analisando {len(df)} registros e {len(samples)} amostras detalhadas...")
    generate_executive_report(model, df, samples, output_path)

if __name__ == "__main__":
    main()
