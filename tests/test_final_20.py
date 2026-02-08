
import os
import random
import time
from classifier_llm import SmartCallClassifier

def run_test():
    # Caminho dos áudios
    base_dir = "/home/rafael/meu_classificador/amostras/gravações"
    
    # Coleta arquivos wav recursivamente
    all_files = []
    for root, dirs, files in os.walk(base_dir):
        for f in files:
            if f.lower().endswith('.wav'):
                all_files.append(os.path.join(root, f))
    
    # Seleciona 20 aleatórios
    if len(all_files) < 20:
        sample_files = all_files
    else:
        sample_files = random.sample(all_files, 20)
        
    print(f"🎬 Iniciando Teste Completo (End-to-End) com {len(sample_files)} arquivos...")
    print("=" * 60)
    
    # Inicializa o Classificador "SMART" (Com IA, RAG e Rotação ativados)
    # Note que ele herda do classifier.py, então já tem o RAG lá dentro do classify() base
    classifier = SmartCallClassifier(model_size="small")
    
    results = []
    start_total = time.time()
    
    for i, file_path in enumerate(sample_files):
        print(f"\n[{i+1}/{len(sample_files)}] Processando: {os.path.basename(file_path)}")
        start_time = time.time()
        
        # 1. Classificação Local (Sinal + Whisper + RAG)
        # O método classify() da classe base (classifier.py) já faz tudo isso
        # O SmartCallClassifier sobrescreve classify() apenas para adicionar a camada LLM no final se necessário
        try:
            res = classifier.classify(file_path)
            
            # Printa resultado bonito
            elapsed = time.time() - start_time
            print(f"   ✅ Classificação: {res['classificacao']}")
            print(f"   📝 Detalhes: {res['detalhes']}")
            print(f"   ⏱️ Tempo: {elapsed:.2f}s")
            
            results.append(res)
            
        except Exception as e:
            print(f"   ❌ Erro fatal: {e}")

    total_time = time.time() - start_total
    
    # Relatório Final Simples
    print("\n" + "="*60)
    print(f"📊 RELATÓRIO FINAL ({len(results)} arquivos)")
    print(f"Tempo Total: {total_time:.1f}s (Média: {total_time/len(results):.1f}s/arq)")
    print("="*60)
    
    today = time.strftime("%Y%m%d_%H%M%S")
    csv_filename = f"relatorios/teste_final_20_{today}.csv"
    
    # Salva CSV
    import csv
    keys = results[0].keys() if results else []
    if keys:
        os.makedirs("relatorios", exist_ok=True)
        with open(csv_filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(results)
        print(f"\n💾 CSV salvo em: {csv_filename}")
        
        # Gera Excel Profissional
        from generate_report import generate_report
        generate_report(csv_filename)

    from collections import Counter
    counts = Counter([r['classificacao'] for r in results])
    for cat, qtd in counts.most_common():
        print(f"{cat}: {qtd}")

if __name__ == "__main__":
    run_test()
