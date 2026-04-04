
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

    # Garante colunas mínimas (incluindo transcricao para monitoria humana)
    required_cols = ['arquivo', 'classificacao', 'detalhes', 'transcricao']
    for col in required_cols:
        if col not in df.columns:
            df[col] = ""
            
    # Garante que colunas de texto sejam string para evitar erro "Can only use .str accessor with string values"
    # Isso acontece se o pandas inferir float (NaN) ou misto
    text_cols = ['classificacao', 'detalhes', 'transcricao', 'arquivo', 'caminho_completo']
    for col in text_cols:
        if col in df.columns:
            df[col] = df[col].fillna("").astype(str)

    # Gera nome do arquivo Excel
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    
    dir_name = os.path.dirname(csv_path) if os.path.dirname(csv_path) else "relatorios"
    output_xlsx = os.path.join(dir_name, f"Relatorio_Auditoria_{timestamp}.xlsx")
    
    # Cria o Excel Writer com engine XlsxWriter (para formatação rica)
    writer = pd.ExcelWriter(output_xlsx, engine='xlsxwriter')
    workbook = writer.book

    # ---------------------------------------------------------
    # ABA 1: DASHBOARD (Resumo Executivo)
    # ---------------------------------------------------------
    # Prepara dados agregados
    # Garante limpeza
    df['classificacao'] = df['classificacao'].astype(str).str.strip().str.upper()
    
    # Define categorias padrão para garantir que todas apareçam
    todas_categorias = pd.DataFrame({
        'Categoria': [
            "ATENDIMENTO HUMANO",
            "ATENDIMENTO DE MÁQUINA",
            "ATENDIMENTO DE PADRÃO CONHECIDO",
            "LIGAÇÃO MUDA",
            "CLIENTE MUDO",
            "ANÚNCIO DE OPERADORA"
        ]
    })
    
    # Conta ocorrências
    counts = df['classificacao'].value_counts().reset_index()
    counts.columns = ['Categoria', 'Quantidade']
    
    # Merge com todas as categorias (Left Join)
    summary = pd.merge(todas_categorias, counts, on='Categoria', how='left')
    summary['Quantidade'] = summary['Quantidade'].fillna(0).astype(int)
    
    # Recalcula Porcentagem
    total_rows = len(df)
    summary['%'] = (summary['Quantidade'] / total_rows * 100) if total_rows > 0 else 0.0
    
    # Ordena: Primeiro por Quantidade (Decrescente), depois Alfabético
    summary = summary.sort_values(by=['Quantidade', 'Categoria'], ascending=[False, True])

    # Cria aba (somente inicializa, dados serão escritos manualmente)
    worksheet_dash = workbook.add_worksheet('Dashboard')
    writer.sheets['Dashboard'] = worksheet_dash
    
    # Formatações
    header_format = workbook.add_format({'bold': True, 'font_size': 20, 'font_color': '#333366'})
    subtitle_format = workbook.add_format({'bold': True, 'font_size': 12, 'font_color': '#666666'})
    info_format = workbook.add_format({'font_size': 11})
    bold_format = workbook.add_format({'bold': True})
    
    # Título Principal
    worksheet_dash.write('A1', '📊 DASHBOARD - RELATÓRIO DE CLASSIFICAÇÃO', header_format)
    worksheet_dash.write('A2', f'Gerado em: {datetime.now().strftime("%d/%m/%Y %H:%M:%S")}', info_format)
    worksheet_dash.write('A3', f'Volume Total Processado: {len(df)} chamadas', bold_format)
    
    # Estatísticas Gerais
    worksheet_dash.write('A5', '📈 ESTATÍSTICAS GERAIS', subtitle_format)
    worksheet_dash.write('A6', f'Total de Classificações: {len(df)}', info_format)
    worksheet_dash.write('A7', f'Categorias Únicas: {len(summary)}', info_format)
    
    # Tabela de Classificações (com formatação)
    worksheet_dash.write('A9', '📋 DISTRIBUIÇÃO POR CLASSIFICAÇÃO', subtitle_format)
    
    # Cabeçalho da tabela
    header_table_format = workbook.add_format({
        'bold': True, 
        'bg_color': '#4472C4', 
        'font_color': '#FFFFFF',
        'border': 1,
        'align': 'center',
        'valign': 'vcenter'
    })
    worksheet_dash.write('A11', 'Categoria', header_table_format)
    worksheet_dash.write('B11', 'Quantidade', header_table_format)
    worksheet_dash.write('C11', 'Percentual (%)', header_table_format)
    
    # Formatação para células de dados
    data_format = workbook.add_format({'border': 1, 'align': 'left'})
    number_format = workbook.add_format({'border': 1, 'align': 'right', 'num_format': '#,##0'})
    percent_format = workbook.add_format({'border': 1, 'align': 'right', 'num_format': '0.00%'})
    
    # Preenche dados da tabela
    for idx, row in summary.iterrows():
        row_num = 12 + idx
        worksheet_dash.write(f'A{row_num}', row['Categoria'], data_format)
        worksheet_dash.write(f'B{row_num}', row['Quantidade'], number_format)
        worksheet_dash.write(f'C{row_num}', row['%'] / 100, percent_format)
    
    # Ajusta largura das colunas
    worksheet_dash.set_column('A:A', 45)  # Categoria
    worksheet_dash.set_column('B:B', 15)  # Quantidade
    worksheet_dash.set_column('C:C', 18)  # Percentual
    
    # Gráfico de Pizza Melhorado
    chart = workbook.add_chart({
        'type': 'pie',
        'name': 'Distribuição de Classificações'
    })
    
    # Calcula posição final da tabela
    last_row = 12 + len(summary) - 1
    
    chart.add_series({
        'name': 'Distribuição de Chamadas',
        'categories': ['Dashboard', 12, 0, last_row, 0],  # Coluna Categoria (A12 até última linha)
        'values':     ['Dashboard', 12, 1, last_row, 1],    # Coluna Quantidade (B12 até última linha)
        'data_labels': {
            'percentage': True,
            'category': True,
            'leader_lines': True,
        },
        'points': [
            {'fill': {'color': '#5B9BD5'}},  # Azul
            {'fill': {'color': '#70AD47'}},  # Verde
            {'fill': {'color': '#FFC000'}},  # Amarelo
            {'fill': {'color': '#ED7D31'}},  # Laranja
            {'fill': {'color': '#A5A5A5'}},  # Cinza
            {'fill': {'color': '#FF0000'}},  # Vermelho
            {'fill': {'color': '#7030A0'}},  # Roxo
        ]
    })
    
    chart.set_title({
        'name': 'Distribuição de Classificações',
        'name_font': {'size': 14, 'bold': True}
    })
    chart.set_legend({
        'position': 'right',
        'font': {'size': 10}
    })
    chart.set_size({'width': 480, 'height': 360})
    
    # Insere gráfico ao lado da tabela
    chart_col = 'E'  # Coluna E
    chart_row = 2    # Linha 2
    worksheet_dash.insert_chart(f'{chart_col}{chart_row}', chart)
    
    # Gráfico de Barras (opcional - para comparação visual)
    chart_bar = workbook.add_chart({'type': 'column'})
    chart_bar.add_series({
        'name': 'Quantidade',
        'categories': ['Dashboard', 12, 0, last_row, 0],
        'values':     ['Dashboard', 12, 1, last_row, 1],
        'data_labels': {'value': True},
    })
    chart_bar.set_title({'name': 'Quantidade por Categoria'})
    chart_bar.set_x_axis({'name': 'Categoria'})
    chart_bar.set_y_axis({'name': 'Quantidade'})
    chart_bar.set_size({'width': 480, 'height': 300})
    worksheet_dash.insert_chart(f'{chart_col}22', chart_bar)
    
    # Resumo por Método de Classificação (se houver coluna detalhes)
    if 'detalhes' in df.columns:
        worksheet_dash.write('A30', '🔍 ANÁLISE POR MÉTODO', subtitle_format)
        
        # Detecta método usado
        methods = {
            'RAG': len(df[df['detalhes'].str.contains('RAG', na=False)]),
            'CSV': len(df[df['detalhes'].str.contains('Padrão identificado', na=False)]),
            'Heurística': len(df[df['detalhes'].str.contains('Detecção heurística', na=False)]),
            'LLM': len(df[df['classificacao'].str.contains('IA:', na=False)]),
            'Regras': len(df[~df['detalhes'].str.contains('RAG|Padrão|heurística|IA', na=False, regex=True)])
        }
        
        method_row = 32
        worksheet_dash.write(f'A{method_row}', 'Método', header_table_format)
        worksheet_dash.write(f'B{method_row}', 'Quantidade', header_table_format)
        worksheet_dash.write(f'C{method_row}', 'Percentual (%)', header_table_format)
        
        method_idx = 0
        for method, count in sorted(methods.items(), key=lambda x: x[1], reverse=True):
            if count > 0:
                method_row = 33 + method_idx
                pct = (count / len(df)) * 100
                worksheet_dash.write(f'A{method_row}', method, data_format)
                worksheet_dash.write(f'B{method_row}', count, number_format)
                worksheet_dash.write(f'C{method_row}', pct / 100, percent_format)
                method_idx += 1
        
        # MELHORIA v3.1: Breakdown de Padrões RAG
        # Se tiver coluna dedicada (v3.3+), usa ela. Se não, extrai de detalhes.
        if 'padrao_rag' in df.columns:
             df['padrao_rag_extraido'] = df['padrao_rag'].replace('nan', '').replace('', None)
        else:
             # Extrai nome do padrão de "RAG Match: padrao202 (Score: 0.78)"
             import re
             df['padrao_rag_extraido'] = df['detalhes'].str.extract(r'(padrao\d+)', expand=False)
        
        rag_breakdown = df['padrao_rag_extraido'].value_counts().head(10)
        if len(rag_breakdown) > 0:
            worksheet_dash.write('A45', '📋 TOP 10 PADRÕES RAG MAIS FREQUENTES', subtitle_format)
            worksheet_dash.write('A47', 'Padrão', header_table_format)
            worksheet_dash.write('B47', 'Quantidade', header_table_format)
            worksheet_dash.write('C47', 'Percentual (%)', header_table_format)
            
            for idx, (pattern, count) in enumerate(rag_breakdown.items()):
                if pattern:  # Ignora NaN
                    row_num = 48 + idx
                    pct = (count / len(df)) * 100
                    worksheet_dash.write(f'A{row_num}', pattern, data_format)
                    worksheet_dash.write(f'B{row_num}', count, number_format)
                    worksheet_dash.write(f'C{row_num}', pct / 100, percent_format)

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
        'value': 'ATENDIMENTO HUMANO',
        'format': green_fmt
    })
    worksheet_data.conditional_format(f'{xls_col_letter}2:{xls_col_letter}10000', {
        'type': 'text',
        'criteria': 'containing',
        'value': 'ATENDIMENTO DE MÁQUINA',
        'format': red_fmt
    })
    worksheet_data.conditional_format(f'{xls_col_letter}2:{xls_col_letter}10000', {
        'type': 'text',
        'criteria': 'containing',
        'value': 'LIGAÇÃO MUDA',
        'format': red_fmt
    })
    worksheet_data.conditional_format(f'{xls_col_letter}2:{xls_col_letter}10000', {
        'type': 'text',
        'criteria': 'containing',
        'value': 'ANÚNCIO DE OPERADORA',
        'format': red_fmt
    })
    worksheet_data.conditional_format(f'{xls_col_letter}2:{xls_col_letter}10000', {
        'type': 'text',
        'criteria': 'containing',
        'value': 'IA',
        'format': yellow_fmt
    })
    
    # Ajusta largura das colunas (garantindo que transcricao seja bem visível)
    # Formato para transcricao: quebra de linha automática e alinhamento superior
    trans_format = workbook.add_format({'text_wrap': True, 'valign': 'top'})
    
    # Formata cada coluna individualmente
    for idx, col_name in enumerate(df.columns):
        col_letter = chr(65 + idx) if idx < 26 else 'A' + chr(65 + (idx - 26))
        
        # Larguras específicas por coluna
        if col_name == 'arquivo':
            worksheet_data.set_column(f'{col_letter}:{col_letter}', 30)
        elif col_name == 'classificacao':
            worksheet_data.set_column(f'{col_letter}:{col_letter}', 35)
        elif col_name == 'detalhes':
            worksheet_data.set_column(f'{col_letter}:{col_letter}', 50)
        elif col_name == 'transcricao':
            # Transcricao: coluna larga (80) com quebra de linha para monitoria humana
            worksheet_data.set_column(f'{col_letter}:{col_letter}', 80, trans_format)
        elif col_name == 'caminho_completo':
            worksheet_data.set_column(f'{col_letter}:{col_letter}', 60)
        else:
            worksheet_data.set_column(f'{col_letter}:{col_letter}', 50)

    writer.close()
    print(f"✅ Relatório Excel gerado com sucesso: {output_xlsx}")
    return output_xlsx

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Gera relatório Excel com dashboard a partir de CSV')
    parser.add_argument('csv_path', nargs='?', default=None, 
                       help='Caminho do arquivo CSV (se não fornecido, usa o mais recente)')
    args = parser.parse_args()
    
    if args.csv_path:
        csv_path = args.csv_path
    else:
        # Tenta encontrar o CSV mais recente
        import glob
        csv_files = glob.glob("relatorios/*.csv")
        if csv_files:
            csv_path = max(csv_files, key=os.path.getctime)
            print(f"📁 Usando CSV mais recente: {csv_path}")
        else:
            print("❌ Nenhum CSV encontrado em relatorios/")
            print("💡 Uso: python generate_report.py <caminho_do_csv>")
            exit(1)
    
    if not os.path.exists(csv_path):
        print(f"❌ Arquivo não encontrado: {csv_path}")
        exit(1)
    
    generate_report(csv_path)
