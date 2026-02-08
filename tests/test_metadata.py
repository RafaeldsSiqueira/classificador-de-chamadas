#!/usr/bin/env python3
"""
Teste de validação da nova implementação com metadados
"""
import sys
sys.path.insert(0, 'src')

from classifier_llm import SmartCallClassifier
import os
import pandas as pd

def test_5_gravacoes():
    print("🧪 TESTE DE VALIDAÇÃO - Metadados e Classificação Específica\n")
    print("="*70)
    
    # Pega 5 gravações aleatórias
    pasta_gravacoes = "/home/rafael/meu_classificador/amostras/gravações"
    
    if not os.path.exists(pasta_gravacoes):
        print(f"❌ Pasta não encontrada: {pasta_gravacoes}")
        return
    
    arquivos = [f for f in os.listdir(pasta_gravacoes) if f.endswith('.wav') or f.endswith('.WAV')][:5]
    
    if not arquivos:
        print("❌ Nenhum arquivo encontrado!")
        return
    
    print(f"📁 Processando {len(arquivos)} gravações...\n")
    
    # Inicializa classificador
    classifier = SmartCallClassifier()
    
    results = []
    for i, arquivo in enumerate(arquivos, 1):
        caminho = os.path.join(pasta_gravacoes, arquivo)
        print(f"\n[{i}/{len(arquivos)}] {arquivo}")
        print("-" * 70)
        
        try:
            result = classifier.classify(caminho)
            
            # Exibe resultado
            print(f"  📊 Classificação: {result.get('classificacao', 'N/A')}")
            print(f"  🔧 Método: {result.get('metodo', 'N/A')}")
            print(f"  📚 Origem Conhecida: {result.get('origem_conhecida', 'N/A')}")
            print(f"  🆕 Candidato RAG: {result.get('candidato_rag', 'N/A')}")
            print(f"  💬 Detalhes: {result.get('detalhes', 'N/A')[:100]}...")
            
            results.append(result)
            
        except Exception as e:
            print(f"  ❌ Erro: {e}")
    
    # Resumo
    print("\n" + "="*70)
    print("📊 RESUMO DO TESTE\n")
    
    if results:
        df = pd.DataFrame(results)
        
        print(f"Total processado: {len(results)}")
        print(f"\nPor Classificação:")
        print(df['classificacao'].value_counts())
        
        print(f"\nPor Método:")
        if 'metodo' in df.columns:
            print(df['metodo'].value_counts())
        
        print(f"\nCandidatos ao RAG:")
        if 'candidato_rag' in df.columns:
            candidatos = df[df['candidato_rag'] == True]
            print(f"  Total: {len(candidatos)}")
            if len(candidatos) > 0:
                print(f"  Classificações: {candidatos['classificacao'].tolist()}")
        
        # Salva CSV
        df.to_csv('test_metadata_results.csv', index=False)
        print(f"\n💾 Resultados salvos em: test_metadata_results.csv")
    
    print("\n✅ Teste concluído!")

if __name__ == "__main__":
    test_5_gravacoes()
