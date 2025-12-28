#!/usr/bin/env python3
"""
Teste com 30 gravações - Validação completa do sistema
"""
import sys
sys.path.insert(0, 'src')

from classifier_llm import SmartCallClassifier
import os
import pandas as pd
from datetime import datetime

def test_30_gravacoes():
    print("🧪 TESTE COM 30 GRAVAÇÕES - Sistema Completo\n")
    print("="*70)
    
    pasta_gravacoes = "/home/rafael/meu_classificador/amostras/gravações"
    
    if not os.path.exists(pasta_gravacoes):
        print(f"❌ Pasta não encontrada: {pasta_gravacoes}")
        return
    
    arquivos = [f for f in os.listdir(pasta_gravacoes) if f.endswith(('.wav', '.WAV'))][:30]
    
    print(f"📁 Processando {len(arquivos)} gravações...")
    print(f"⏰ Início: {datetime.now().strftime('%H:%M:%S')}\n")
    
    classifier = SmartCallClassifier()
    
    results = []
    inicio = datetime.now()
    
    for i, arquivo in enumerate(arquivos, 1):
        caminho = os.path.join(pasta_gravacoes, arquivo)
        print(f"[{i}/{len(arquivos)}] {arquivo[:40]}...", end=" ")
        
        try:
            result = classifier.classify(caminho)
            
            # Info resumida
            metodo = result.get('metodo', 'N/A')
            classificacao = result.get('classificacao', 'N/A')
            origem = "✅" if result.get('origem_conhecida') else "🆕"
            
            print(f"{origem} {classificacao} ({metodo})")
            
            results.append(result)
            
        except Exception as e:
            print(f"❌ Erro: {e}")
    
    fim = datetime.now()
    tempo_total = (fim - inicio).total_seconds()
    
    # Análise
    print("\n" + "="*70)
    print("📊 ANÁLISE DOS RESULTADOS\n")
    
    if results:
        df = pd.DataFrame(results)
        
        print(f"✅ Total processado: {len(results)}")
        print(f"⏱️  Tempo total: {tempo_total:.1f}s ({tempo_total/len(results):.1f}s por áudio)")
        
        print(f"\n📋 Por Classificação:")
        for classificacao, count in df['classificacao'].value_counts().items():
            pct = (count/len(results))*100
            print(f"  {classificacao:25} → {count:3} ({pct:5.1f}%)")
        
        print(f"\n🔧 Por Método:")
        if 'metodo' in df.columns:
            for metodo, count in df['metodo'].value_counts().items():
                pct = (count/len(results))*100
                print(f"  {metodo:15} → {count:3} ({pct:5.1f}%)")
        
        print(f"\n📚 Origem:")
        if 'origem_conhecida' in df.columns:
            conhecidas = len(df[df['origem_conhecida'] == True])
            novas = len(df[df['origem_conhecida'] == False])
            print(f"  ✅ Padrões Conhecidos (RAG): {conhecidas} ({(conhecidas/len(results))*100:.1f}%)")
            print(f"  🆕 Padrões Novos:            {novas} ({(novas/len(results))*100:.1f}%)")
        
        print(f"\n🆕 Candidatos ao RAG:")
        if 'candidato_rag' in df.columns:
            candidatos = df[df['candidato_rag'] == True]
            print(f"  Total: {len(candidatos)} ({(len(candidatos)/len(results))*100:.1f}%)")
            
            if len(candidatos) > 0:
                print(f"\n  Por Classificação:")
                for classificacao, count in candidatos['classificacao'].value_counts().head(5).items():
                    print(f"    • {classificacao}: {count}")
        
        # Salva
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        csv_file = f'test_30_metadata_{timestamp}.csv'
        df.to_csv(csv_file, index=False)
        print(f"\n💾 Resultados salvos: {csv_file}")
        
        # Gera relatório Excel
        try:
            from generate_report import generate_report
            excel_file = csv_file.replace('.csv', '.xlsx')
            generate_report(csv_file, excel_file)
            print(f"📊 Dashboard Excel: {excel_file}")
        except Exception as e:
            print(f"⚠️  Dashboard não gerado: {e}")
    
    print("\n✅ Teste concluído!")
    print(f"⏰ Fim: {datetime.now().strftime('%H:%M:%S')}")

if __name__ == "__main__":
    test_30_gravacoes()
