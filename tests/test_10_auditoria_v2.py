#!/usr/bin/env python3
"""
Teste com 10 gravações DIFERENTES para nova auditoria manual
"""
import sys
sys.path.insert(0, 'src')

from classifier_llm import SmartCallClassifier
import os
import pandas as pd
from datetime import datetime
import random

def test_10_auditoria_v2():
    print("╔══════════════════════════════════════════════════════════════════════╗")
    print("║                                                                      ║")
    print("║      🧪 TESTE V2 - 10 NOVAS LIGAÇÕES - AUDITORIA MANUAL            ║")
    print("║                                                                      ║")
    print("╚══════════════════════════════════════════════════════════════════════╝")
    print()
    print("="*70)
    
    pasta_gravacoes = "/home/rafael/meu_classificador/amostras/gravações"
    
    if not os.path.exists(pasta_gravacoes):
        print(f"❌ Pasta não encontrada: {pasta_gravacoes}")
        return
    
    # Arquivos já testados (para excluir)
    arquivos_testados = [
        "1761826548.47183481.WAV",
        "1761827296.47193658.WAV",
        "1761829421.47225721.WAV",
        "1761822911.47136725.WAV",
        "1761829093.47221770.WAV",
        "1761825385.47167590.WAV",
        "1761828499.47211325.WAV",
        "1761838780.47277311.WAV",
        "1761825402.47167823.WAV",
        "1761826809.47186623.WAV",
    ]
    
    # Pega 10 arquivos DIFERENTES aleatórios
    todos_arquivos = [f for f in os.listdir(pasta_gravacoes) if f.endswith(('.wav', '.WAV'))]
    arquivos_disponiveis = [f for f in todos_arquivos if f not in arquivos_testados]
    
    random.seed(43)  # Seed diferente para pegar outros arquivos
    arquivos = random.sample(arquivos_disponiveis, min(10, len(arquivos_disponiveis)))
    
    print(f"📁 Processando {len(arquivos)} gravações NOVAS...")
    print(f"⏰ Início: {datetime.now().strftime('%H:%M:%S')}\n")
    
    classifier = SmartCallClassifier()
    
    results = []
    inicio = datetime.now()
    
    for i, arquivo in enumerate(arquivos, 1):
        caminho = os.path.join(pasta_gravacoes, arquivo)
        print(f"[{i}/{len(arquivos)}] {arquivo[:50]}...")
        
        try:
            result = classifier.classify(caminho)
            
            # Info detalhada para auditoria
            metodo = result.get('metodo', 'N/A')
            classificacao = result.get('classificacao', 'N/A')
            origem = "✅ RAG" if result.get('origem_conhecida') else "🆕 Novo"
            padrao = result.get('padrao_rag', 'N/A')
            score = result.get('confianca_rag', 0)
            transcricao = result.get('transcricao', '')[:80]
            
            print(f"   📊 Classificação: {classificacao}")
            print(f"   🔧 Método: {metodo} | Origem: {origem}")
            if padrao != 'N/A':
                print(f"   🎯 Padrão RAG: {padrao} (Score: {score:.3f})")
            print(f"   📝 Transcrição: {transcricao}...")
            print()
            
            results.append(result)
            
        except Exception as e:
            print(f"   ❌ Erro: {e}\n")
    
    fim = datetime.now()
    tempo_total = (fim - inicio).total_seconds()
    
    # Análise
    print("\n" + "="*70)
    print("📊 RESUMO DOS RESULTADOS\n")
    
    if results:
        df = pd.DataFrame(results)
        
        print(f"✅ Total processado: {len(results)}")
        print(f"⏱️  Tempo total: {tempo_total:.1f}s ({tempo_total/len(results):.1f}s por áudio)")
        
        print(f"\n📋 Classificações:")
        for classificacao, count in df['classificacao'].value_counts().items():
            pct = (count/len(results))*100
            print(f"  • {classificacao:30} → {count:2} ({pct:5.1f}%)")
        
        print(f"\n🔧 Métodos:")
        if 'metodo' in df.columns:
            for metodo, count in df['metodo'].value_counts().items():
                pct = (count/len(results))*100
                print(f"  • {metodo:15} → {count:2} ({pct:5.1f}%)")
        
        print(f"\n📚 Origem:")
        if 'origem_conhecida' in df.columns:
            conhecidas = len(df[df['origem_conhecida'] == True])
            novas = len(df[df['origem_conhecida'] == False])
            print(f"  • RAG (conhecidos): {conhecidas:2} ({(conhecidas/len(results))*100:.1f}%)")
            print(f"  • Novos:            {novas:2} ({(novas/len(results))*100:.1f}%)")
        
        # Salva
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        csv_file = f'test_10_auditoria_v2_{timestamp}.csv'
        df.to_csv(csv_file, index=False)
        print(f"\n💾 Resultados salvos: {csv_file}")
        
        # Gera relatório Excel
        try:
            from generate_report import generate_report
            generate_report(csv_file)
            print(f"📊 Dashboard Excel gerado!")
        except Exception as e:
            print(f"⚠️  Dashboard não gerado: {e}")
        
        print("\n" + "="*70)
        print("✅ PRONTO PARA NOVA AUDITORIA MANUAL!")
        print("="*70)
        print("\n📋 Próximos passos:")
        print(f"   1. Abra o CSV: {csv_file}")
        print(f"   2. Abra o Excel: relatorios/Relatorio_Auditoria_*.xlsx")
        print(f"   3. Ouça os áudios em: {pasta_gravacoes}")
        print(f"   4. Compare com as classificações")
        print(f"   5. Anote divergências (se houver)")
    
    print(f"\n⏰ Fim: {datetime.now().strftime('%H:%M:%S')}")

if __name__ == "__main__":
    test_10_auditoria_v2()
