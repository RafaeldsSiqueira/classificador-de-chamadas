"""
Teste com 10 NOVAS ligações - Download Whisper Medium
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from classifier_llm import SmartCallClassifier
import random
from datetime import datetime
from generate_report import generate_report

def main():
    print("\n" + "="*70)
    print("🚀 TESTE COM 10 NOVAS LIGAÇÕES - WHISPER MEDIUM")
    print("="*70)
    print("\n📥 Isso vai baixar o Whisper Medium (~1.5GB)")
    print("⏱️  Tempo estimado: 10-15 min (download + processamento)\n")
    
    # Diretório de gravações
    audio_dir = "/home/rafael/meu_classificador/amostras/gravações"
    
    # Lista todos os arquivos
    all_files = [f for f in os.listdir(audio_dir) if f.endswith('.WAV')]
    
    # Ligações já testadas anteriormente (evitar duplicatas)
    tested_files = {
        '1761828573.47213091.WAV',
        '1761822240.47129917.WAV',
        '1761823378.47140245.WAV',
        '1761829208.47223669.WAV',
        '1761823386.47140365.WAV',
        '1761827280.47193236.WAV',
        '1761829131.47222244.WAV',
        '1761822911.47136725.WAV',
        '1761829093.47221770.WAV',
        '1761825385.47167590.WAV',
        '1761828499.47211325.WAV',
        '1761838780.47277311.WAV',
        '1761825402.47167823.WAV',
        '1761826809.47186623.WAV',
    }
    
    # Filtra apenas ligações NOVAS
    new_files = [f for f in all_files if f not in tested_files]
    
    # Seleciona 10 aleatórias
    random.seed(42)  # seed para reprodutibilidade
    test_files = random.sample(new_files, 10)
    
    print(f"✅ Selecionadas 10 ligações NOVAS (de {len(new_files)} disponíveis)")
    print(f"⚠️  Estas ligações NUNCA foram processadas antes")
    print(f"📥 O Whisper Medium será baixado agora!\n")
    print("="*70)
    
    # Inicializa classificador
    classifier = SmartCallClassifier()
    
    # Processa as 10 ligações
    results = []
    for idx, filename in enumerate(test_files, 1):
        print(f"\n[{idx}/10] {filename}...")
        audio_path = os.path.join(audio_dir, filename)
        
        result = classifier.classify(audio_path)
        
        print(f"   📊 Classificação: {result['classificacao']}")
        print(f"   🔧 Método: {result.get('metodo', 'N/A')} | Origem: {'✅ RAG' if result.get('origem_conhecida') else '🆕 Novo'}")
        if result.get('padrao_rag'):
            print(f"   🎯 Padrão RAG: {result['padrao_rag']} (Score: {result.get('confianca_rag', 0):.3f})")
        print(f"   📝 Transcrição: {result['transcricao'][:60]}...")
        
        results.append(result)
    
    # Salva CSV
    import csv
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = f"test_10_novas_whisper_{timestamp}.csv"
    
    with open(csv_path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, quoting=csv.QUOTE_MINIMAL)
        # Header
        writer.writerow(["arquivo", "caminho_completo", "classificacao", "detalhes", "transcricao", "duracao", "rms", "is_beep", "metodo", "origem_conhecida", "candidato_rag", "confianca_rag", "confianca_tipo", "padrao_rag"])
        
        # Dados
        for r in results:
            writer.writerow([
                r['arquivo'],
                r['caminho_completo'],
                r['classificacao'],
                r['detalhes'],
                r['transcricao'],
                r['duracao'],
                r['rms'],
                r['is_beep'],
                r.get('metodo', 'N/A'),
                r.get('origem_conhecida', False),
                r.get('candidato_rag', False),
                r.get('confianca_rag', 0),
                r.get('confianca_tipo', 0),
                r.get('padrao_rag', '')
            ])
    
    # Estatísticas
    print("\n" + "="*70)
    print("📊 RESULTADO - WHISPER MEDIUM")
    print("="*70)
    print(f"\n✅ Total processado: {len(results)}")
    
    # Classificações
    from collections import Counter
    classificacoes = Counter([r['classificacao'] for r in results])
    print("\n📋 Classificações:")
    for cls, count in classificacoes.most_common():
        pct = (count/len(results))*100
        print(f"  • {cls:35s} → {count:2d} ({pct:5.1f}%)")
    
    # Métodos
    metodos = Counter([r.get('metodo', 'N/A') for r in results])
    print("\n🔧 Métodos:")
    for met, count in metodos.most_common():
        pct = (count/len(results))*100
        print(f"  • {met:15s} → {count:2d} ({pct:5.1f}%)")
    
    # RAG
    rag_hits = sum(1 for r in results if r.get('origem_conhecida'))
    print(f"\n📚 RAG:")
    print(f"  • Conhecidos: {rag_hits} ({(rag_hits/len(results))*100:.1f}%)")
    print(f"  • Novos:      {len(results)-rag_hits} ({((len(results)-rag_hits)/len(results))*100:.1f}%)")
    
    print(f"\n💾 Resultados salvos: {csv_path}")
    
    # Gera relatório Excel
    print(f"📊 Gerando Relatório Excel...")
    generate_report(csv_path)
    
    print("\n" + "="*70)
    print("✅ TESTE CONCLUÍDO - Whisper Medium Baixado!")
    print("="*70)

if __name__ == "__main__":
    main()
