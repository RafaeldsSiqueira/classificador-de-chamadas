#!/usr/bin/env python3
"""
Teste rápido com 5 ligações - Verifica relatório completo
"""

import os
import random
import time
from classifier_llm import SmartCallClassifier

def teste_5_ligacoes():
    """Testa processamento de 5 ligações e verifica relatório"""
    
    print("=" * 70)
    print("🧪 TESTE: 5 LIGAÇÕES - VERIFICAÇÃO DE RELATÓRIO")
    print("=" * 70)
    print()
    
    # Inicializa classificador
    print("🔄 Inicializando classificador...")
    classifier = SmartCallClassifier(model_size="small")
    print()
    
    # Encontra arquivos de áudio
    base_dir = "/home/rafael/meu_classificador/amostras/gravações"
    all_files = []
    for root, dirs, files in os.walk(base_dir):
        for f in files:
            if f.lower().endswith(('.wav', '.WAV', '.mp3', '.ogg')):
                all_files.append(os.path.join(root, f))
    
    if len(all_files) == 0:
        print("❌ Nenhum arquivo encontrado!")
        return
    
    # Seleciona 5 arquivos aleatórios
    sample_files = random.sample(all_files, min(5, len(all_files)))
    
    print(f"📁 Processando {len(sample_files)} gravações")
    print("=" * 70)
    print()
    
    results = []
    start_time = time.time()
    
    for i, file_path in enumerate(sample_files, 1):
        file_name = os.path.basename(file_path)
        print(f"[{i}/{len(sample_files)}] {file_name[:60]}")
        
        try:
            result = classifier.classify(file_path)
            results.append(result)
            
            # Mostra resumo
            classificacao = result.get("classificacao", "N/A")
            transcricao = result.get("transcricao", "")
            detalhes = result.get("detalhes", "")
            
            print(f"   📋 Classificação: {classificacao}")
            print(f"   📝 Transcrição: {transcricao[:80]}{'...' if len(transcricao) > 80 else ''}")
            print(f"   📊 Detalhes: {detalhes[:60]}{'...' if len(detalhes) > 60 else ''}")
            print()
            
        except Exception as e:
            print(f"   ❌ Erro: {e}")
            print()
    
    elapsed = time.time() - start_time
    
    # Gera CSV
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    csv_filename = f"relatorios/teste_5_ligacoes_{timestamp}.csv"
    os.makedirs("relatorios", exist_ok=True)
    
    import csv
    with open(csv_filename, 'w', newline='', encoding='utf-8') as f:
        fieldnames = ['arquivo', 'classificacao', 'detalhes', 'transcricao', 'caminho_completo']
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for result in results:
            row = {
                'arquivo': result.get('arquivo', ''),
                'classificacao': result.get('classificacao', ''),
                'detalhes': result.get('detalhes', ''),
                'transcricao': result.get('transcricao', ''),
                'caminho_completo': result.get('caminho_completo', '')
            }
            writer.writerow(row)
    
    print("=" * 70)
    print("📊 VERIFICAÇÃO DO RELATÓRIO")
    print("=" * 70)
    print()
    
    # Verifica CSV gerado
    print(f"✅ CSV gerado: {csv_filename}")
    
    # Lê e verifica conteúdo
    import pandas as pd
    df = pd.read_csv(csv_filename)
    
    print(f"   📁 Total de registros: {len(df)}")
    print(f"   📋 Colunas presentes: {list(df.columns)}")
    print()
    
    # Verifica cada campo
    print("🔍 VERIFICAÇÃO DE CAMPOS:")
    print("-" * 70)
    
    campos_ok = True
    
    # Verifica nome do arquivo
    if 'arquivo' in df.columns:
        arquivos_preenchidos = df['arquivo'].notna().sum()
        print(f"   ✅ Nome do arquivo: {arquivos_preenchidos}/{len(df)} preenchidos")
        if arquivos_preenchidos < len(df):
            campos_ok = False
            print(f"      ⚠️  {len(df) - arquivos_preenchidos} arquivos sem nome")
    else:
        print(f"   ❌ Coluna 'arquivo' não encontrada!")
        campos_ok = False
    
    # Verifica classificação
    if 'classificacao' in df.columns:
        classificacoes_preenchidas = df['classificacao'].notna().sum()
        print(f"   ✅ Classificação: {classificacoes_preenchidas}/{len(df)} preenchidas")
        if classificacoes_preenchidas < len(df):
            campos_ok = False
            print(f"      ⚠️  {len(df) - classificacoes_preenchidas} sem classificação")
    else:
        print(f"   ❌ Coluna 'classificacao' não encontrada!")
        campos_ok = False
    
    # Verifica transcrição
    if 'transcricao' in df.columns:
        transcricoes_preenchidas = df['transcricao'].notna().sum()
        transcricoes_nao_vazias = (df['transcricao'] != '').sum()
        print(f"   ✅ Transcrição: {transcricoes_preenchidas}/{len(df)} preenchidas")
        print(f"      📝 Transcrições não vazias: {transcricoes_nao_vazias}/{len(df)}")
        if transcricoes_preenchidas < len(df):
            campos_ok = False
    else:
        print(f"   ❌ Coluna 'transcricao' não encontrada!")
        campos_ok = False
    
    # Verifica detalhes
    if 'detalhes' in df.columns:
        detalhes_preenchidos = df['detalhes'].notna().sum()
        print(f"   ✅ Detalhes: {detalhes_preenchidos}/{len(df)} preenchidos")
    else:
        print(f"   ⚠️  Coluna 'detalhes' não encontrada (opcional)")
    
    print()
    
    # Mostra amostra dos dados
    print("📋 AMOSTRA DOS DADOS:")
    print("-" * 70)
    for idx, row in df.head(3).iterrows():
        print(f"\n   Registro {idx + 1}:")
        print(f"      Arquivo: {row.get('arquivo', 'N/A')}")
        print(f"      Classificação: {row.get('classificacao', 'N/A')}")
        transc = str(row.get('transcricao', ''))[:100]
        print(f"      Transcrição: {transc}{'...' if len(str(row.get('transcricao', ''))) > 100 else ''}")
        print(f"      Detalhes: {str(row.get('detalhes', ''))[:60]}{'...' if len(str(row.get('detalhes', ''))) > 60 else ''}")
    
    print()
    print("=" * 70)
    
    if campos_ok:
        print("✅ RELATÓRIO COMPLETO E CORRETO!")
    else:
        print("⚠️  RELATÓRIO COM PROBLEMAS - Verificar campos acima")
    
    print()
    
    # Gera dashboard
    print("📊 Gerando dashboard Excel...")
    try:
        from generate_report import generate_report
        generate_report(csv_filename)
        print("✅ Dashboard gerado com sucesso!")
    except Exception as e:
        print(f"⚠️  Erro ao gerar dashboard: {e}")
    
    print()
    print(f"⏱️  Tempo total: {elapsed:.1f}s")
    print(f"📁 Arquivos gerados:")
    print(f"   - CSV: {csv_filename}")
    print(f"   - Excel: relatorios/Relatorio_Auditoria_*.xlsx")
    print("=" * 70)

if __name__ == "__main__":
    teste_5_ligacoes()




