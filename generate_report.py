
import pandas as pd
import os
import argparse
from datetime import datetime

def generate_report(csv_path):
    print(f"📊 Gerando Relatório Profissional a partir de: {csv_path}")
    
    try:
        df = pd.read_csv(csv_path)
    except Exception as e:
        print(f"❌ Erro ao ler CSV: {e}")
        return

    # Garante colunas mínimas
    required_cols = ['arquivo', 'classificacao', 'detalhes']
    for col in required_cols:
        if col not in df.columns:
            df[col] = ""

    # Gera nome do arquivo Excel
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    output_xlsx = f"relatorios/Relatorio_Auditoria_{timestamp}.xlsx"
    
    # Cria o Excel Writer com engine XlsxWriter (para formatação rica)
    writer = pd.ExcelWriter(output_xlsx, engine='xlsxwriter')
    workbook = writer.book

    # ---------------------------------------------------------
    # ABA 1: DASHBOARD (Resumo Executivo)
    # ---------------------------------------------------------
    # Prepara dados agregados
    summary = df['classificacao'].value_counts().reset_index()
    summary.columns = ['Categoria', 'Quantidade']
    summary['%'] = (summary['Quantidade'] / len(df)) * 100

    # Cria aba
    summary.to_excel(writer, sheet_name='Dashboard', startrow=10, index=False)
    worksheet_dash = writer.sheets['Dashboard']
    
    # Título Grande
    header_format = workbook.add_format({'bold': True, 'font_size': 20, 'font_color': '#333366'})
    worksheet_dash.write('A1', 'Relatório de Classificação de Chamadas - IA', header_format)
    worksheet_dash.write('A2', f'Gerado em: {datetime.now().strftime("%d/%m/%Y %H:%M")}', workbook.add_format({'italic': True}))
    worksheet_dash.write('A3', f'Volume Processado: {len(df)} chamadas', workbook.add_format({'bold': True}))

    # Gráfico de Pizza
    chart = workbook.add_chart({'type': 'pie'})
    chart.add_series({
        'name': 'Distribuição de Chamadas',
        'categories': ['Dashboard', 11, 0, 10 + len(summary), 0], # Coluna Categoria
        'values':     ['Dashboard', 11, 1, 10 + len(summary), 1], # Coluna Quantidade
    })
    chart.set_title({'name': 'Distribuição por Categoria'})
    worksheet_dash.insert_chart('E2', chart)

    # ---------------------------------------------------------
    # ABA 2: DADOS DETALHADOS (Para Auditoria)
    # ---------------------------------------------------------
    df.to_excel(writer, sheet_name='Analise_Detalhada', index=False)
    worksheet_data = writer.sheets['Analise_Detalhada']

    # Formatações condicionais
    # Verde: Humano
    green_fmt = workbook.add_format({'bg_color': '#C6EFCE', 'font_color': '#006100'})
    # Vermelho: Máquina/Falha
    red_fmt = workbook.add_format({'bg_color': '#FFC7CE', 'font_color': '#9C0006'})
    # Amarelo: IA/Atenção
    yellow_fmt = workbook.add_format({'bg_color': '#FFEB9C', 'font_color': '#9C6500'})

    # Aplica cores na coluna Classificacao (Letra B, assumindo index=False)
    # Precisamos achar o indice da coluna 'classificacao'
    col_idx = df.columns.get_loc('classificacao')
    xls_col_letter = chr(65 + col_idx) # A=0, B=1... (Funciona ate Z)

    # Regras
    worksheet_data.conditional_format(f'{xls_col_letter}2:{xls_col_letter}10000', {
        'type': 'text',
        'criteria': 'containing',
        'value': 'HUMANO',
        'format': green_fmt
    })
    worksheet_data.conditional_format(f'{xls_col_letter}2:{xls_col_letter}10000', {
        'type': 'text',
        'criteria': 'containing',
        'value': 'MÁQUINA',
        'format': red_fmt
    })
    worksheet_data.conditional_format(f'{xls_col_letter}2:{xls_col_letter}10000', {
        'type': 'text',
        'criteria': 'containing',
        'value': 'IA',
        'format': yellow_fmt
    })
    
    # Ajusta largura das colunas
    worksheet_data.set_column('A:A', 30) # Arquivo
    worksheet_data.set_column('B:B', 35) # Classificacao
    worksheet_data.set_column('C:Z', 50) # Detalhes/Transcricao

    writer.close()
    print(f"✅ Relatório Excel gerado com sucesso: {output_xlsx}")

if __name__ == "__main__":
    # Exemplo de uso: Se rodado direto, tenta pegar o ultimo CSV gerado ou um default
    default_csv = "relatorios/test_report.csv"
    
    # Simula um CSV se não existir, para teste
    if not os.path.exists(default_csv):
        print("Criando CSV de teste...")
        sample_data = {
            "arquivo": ["call1.wav", "call2.wav", "call3.wav", "call4.wav"],
            "classificacao": ["HUMANO", "ATENDIMENTO DE MÁQUINA", "IA: HUMANO", "LINHA PRESA"],
            "transcricao": ["Alô quem fala", "Deixe seu recado", "Sim eu gostaria", ""],
            "detalhes": ["Fala clara", "Beep 425hz", "Conf: ALTA", "Silencio 11s"]
        }
        pd.DataFrame(sample_data).to_csv(default_csv, index=False)

    generate_report(default_csv)
