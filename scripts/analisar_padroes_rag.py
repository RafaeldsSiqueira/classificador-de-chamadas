#!/usr/bin/env python3
"""
Analisa quais padrões RAG estão sendo usados
Mostra estatísticas de uso dos padrões conhecidos
"""
import pandas as pd
import sys
from collections import Counter

def analisar_uso_padroes(csv_path):
    """Analisa CSV de resultados e mostra padrões RAG usados"""
    
    print("=" * 70)
    print("🔍 ANÁLISE DE USO DOS PADRÕES RAG")
    print("=" * 70)
    
    # Carrega resultados
    df = pd.read_csv(csv_path)
    
    # Filtra apenas classificações via RAG
    rag_calls = df[df['metodo'] == 'RAG'].copy()
    
    if len(rag_calls) == 0:
        print("\n⚠️  Nenhuma classificação via RAG encontrada!")
        print("   O RAG pode estar inativo.")
        return
    
    print(f"\n📊 RESUMO GERAL:")
    print(f"   Total de chamadas: {len(df)}")
    print(f"   Classificadas via RAG: {len(rag_calls)} ({len(rag_calls)/len(df)*100:.1f}%)")
    
    # Estatísticas por padrão
    print(f"\n📋 PADRÕES RAG MAIS USADOS:")
    print("-" * 70)
    
    if 'padrao_rag' in rag_calls.columns:
        padrao_counts = rag_calls['padrao_rag'].value_counts()
        
        for padrao, count in padrao_counts.head(10).items():
            pct = (count / len(rag_calls)) * 100
            
            # Busca classificações deste padrão
            classificacoes = rag_calls[rag_calls['padrao_rag'] == padrao]['classificacao'].unique()
            
            print(f"\n   {padrao}:")
            print(f"   ├─ Usado: {count}x ({pct:.1f}% das RAG calls)")
            print(f"   └─ Classificações: {', '.join(classificacoes)}")
    else:
        print("   ⚠️  Campo 'padrao_rag' não encontrado no CSV")
    
    # Classificações por padrão
    print(f"\n🏷️  DISTRIBUIÇÃO POR CLASSIFICAÇÃO (apenas RAG):")
    print("-" * 70)
    
    for classificacao, grupo in rag_calls.groupby('classificacao'):
        count = len(grupo)
        pct = (count / len(rag_calls)) * 100
        
        print(f"\n   {classificacao}:")
        print(f"   ├─ Total: {count} ({pct:.1f}%)")
        
        if 'padrao_rag' in grupo.columns:
            padroes_usados = grupo['padrao_rag'].value_counts()
            print(f"   └─ Padrões usados: {len(padroes_usados)}")
            
            for padrao, p_count in padroes_usados.head(3).items():
                print(f"      • {padrao}: {p_count}x")
    
    # Exemplos
    print(f"\n📝 EXEMPLOS DE CLASSIFICAÇÕES RAG:")
    print("-" * 70)
    
    for _, row in rag_calls.head(5).iterrows():
        arquivo = row.get('arquivo', 'N/A')
        classificacao = row.get('classificacao', 'N/A')
        padrao = row.get('padrao_rag', 'N/A')
        transcricao = row.get('transcricao', 'N/A')[:60]
        
        print(f"\n   📁 {arquivo}")
        print(f"   🏷️  Classificação: {classificacao}")
        print(f"   🔖 Padrão RAG: {padrao}")
        print(f"   📝 Transcrição: {transcricao}...")
    
    print("\n" + "=" * 70)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python analisar_padroes_rag.py <arquivo.csv>")
        print("\nExemplo:")
        print("  python analisar_padroes_rag.py test_metadata_results.csv")
        sys.exit(1)
    
    csv_file = sys.argv[1]
    analisar_uso_padroes(csv_file)




