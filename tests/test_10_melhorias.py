#!/usr/bin/env python3
"""
Teste com as MESMAS 10 gravações para validar melhorias
"""
import sys
sys.path.insert(0, 'src')

from classifier_llm import SmartCallClassifier
import os
import pandas as pd
from datetime import datetime

def test_10_melhorias():
    print("╔══════════════════════════════════════════════════════════════════════╗")
    print("║                                                                      ║")
    print("║      🚀 TESTE COM MELHORIAS - VALIDAÇÃO DAS CORREÇÕES             ║")
    print("║                                                                      ║")
    print("╚══════════════════════════════════════════════════════════════════════╝")
    print()
    print("="*70)
    print("📋 Testando as MESMAS 10 ligações da auditoria")
    print("🎯 Objetivo: Validar as melhorias implementadas")
    print("="*70)
    
    pasta_gravacoes = "/home/rafael/meu_classificador/amostras/gravações"
    
    # MESMOS arquivos da auditoria
    arquivos = [
        "1761826548.47183481.WAV",  # RAG - Score 0.78
        "1761827296.47193658.WAV",  # RAG - Score 0.77
        "1761829421.47225721.WAV",  # Deveria ser voicemail (antes: ligação muda)
        "1761822911.47136725.WAV",  # Ligação muda correta
        "1761829093.47221770.WAV",  # Voicemail (deve ser padrão conhecido)
        "1761825385.47167590.WAV",  # Voicemail (deve ser padrão conhecido)
        "1761828499.47211325.WAV",  # Voicemail (deve ser padrão conhecido)
        "1761838780.47277311.WAV",  # Cliente mudo correta
        "1761825402.47167823.WAV",  # Ligação muda correta
        "1761826809.47186623.WAV",  # Deveria ser voicemail (antes: ligação muda)
    ]
    
    print(f"\n⏰ Início: {datetime.now().strftime('%H:%M:%S')}\n")
    
    classifier = SmartCallClassifier()
    
    results = []
    inicio = datetime.now()
    
    for i, arquivo in enumerate(arquivos, 1):
        caminho = os.path.join(pasta_gravacoes, arquivo)
        if not os.path.exists(caminho):
            print(f"[{i}/{len(arquivos)}] ⚠️  Arquivo não encontrado: {arquivo}")
            continue
            
        print(f"[{i}/{len(arquivos)}] {arquivo[:50]}...")
        
        try:
            result = classifier.classify(caminho)
            
            # Info detalhada
            metodo = result.get('metodo', 'N/A')
            classificacao = result.get('classificacao', 'N/A')
            origem = "✅ RAG" if result.get('origem_conhecida') else "🆕 Novo"
            padrao = result.get('padrao_rag', 'N/A')
            score_rag = result.get('confianca_rag', 0)
            transcricao = result.get('transcricao', '')[:60]
            
            print(f"   📊 Classificação: {classificacao}")
            print(f"   🔧 Método: {metodo} | Origem: {origem}")
            if padrao != 'N/A':
                print(f"   🎯 Padrão RAG: {padrao} (Score: {score_rag:.3f})")
            print(f"   📝 Transcrição: {transcricao}...")
            print()
            
            results.append(result)
            
        except Exception as e:
            print(f"   ❌ Erro: {e}\n")
    
    fim = datetime.now()
    tempo_total = (fim - inicio).total_seconds()
    
    # Análise Comparativa
    print("\n" + "="*70)
    print("📊 ANÁLISE COMPARATIVA - ANTES vs DEPOIS")
    print("="*70)
    
    if results:
        df = pd.DataFrame(results)
        
        print(f"\n✅ Total processado: {len(results)}")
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
        
        # Destaque melhorias
        print(f"\n🎯 MELHORIAS ESPERADAS:")
        print(f"  ✅ Threshold RAG: 0.75 → 0.60 (mais hits)")
        print(f"  ✅ Filtro anti-alucinação: MENOS agressivo")
        print(f"  ✅ Normalização ortográfica: MELHOR")
        print(f"  ✅ Nova categoria: 'Atendimento de Padrão Conhecido'")
        
        # Salva
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        csv_file = f'test_10_melhorias_{timestamp}.csv'
        df.to_csv(csv_file, index=False)
        print(f"\n💾 Resultados salvos: {csv_file}")
        
        # Gera relatório Excel
        try:
            from generate_report import generate_report
            generate_report(csv_file)
            print(f"📊 Dashboard Excel gerado!")
        except Exception as e:
            print(f"⚠️  Dashboard não gerado: {e}")
    
    print(f"\n⏰ Fim: {datetime.now().strftime('%H:%M:%S')}")
    print("\n" + "="*70)
    print("✅ TESTE CONCLUÍDO - Pronto para comparação!")
    print("="*70)

if __name__ == "__main__":
    test_10_melhorias()
