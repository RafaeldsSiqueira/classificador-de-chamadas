
import os
import random
import glob
import time
from classifier_llm import SmartCallClassifier

def run_test_30():
    # Caminho dos áudios
    base_dir = "/home/rafael/meu_classificador/amostras/gravações"
    
    print(f"🎬 Iniciando Teste Final Blind com 30 arquivos...")
    print("="*60)

    # Coleta arquivos wav
    all_files = glob.glob(os.path.join(base_dir, "*.WAV")) + glob.glob(os.path.join(base_dir, "*.wav"))
    
    if len(all_files) < 30:
        print(f"⚠️ Atenção: Apenas {len(all_files)} arquivos encontrados. Usando todos.")
        test_files = all_files
    else:
        random.seed(42) # Seed para reprodutibilidade, mas arquivos diferentes do set de 20 (espero)
        # Vamos embaralhar e pegar do final para evitar os mesmos 20 do teste anterior
        random.shuffle(all_files)
        test_files = all_files[-30:] # Pega os últimos 30

    classifier = SmartCallClassifier(model_size="small")

    results = []
    start_total = time.time()
    
    # Cria pasta de saída organizada para este teste
    output_folder = f"relatorios/teste_final_30_{time.strftime('%Y%m%d_%H%M')}"
    os.makedirs(output_folder, exist_ok=True)

    for i, file_path in enumerate(test_files):
        print(f"\n[{i+1}/{len(test_files)}] Processando: {os.path.basename(file_path)}")
        start_time = time.time()
        
        try:
            res = classifier.classify(file_path)
            res["tempo_processamento"] = round(time.time() - start_time, 2)
            results.append(res)
            
            # Mostra no console
            print(f"   ✅ Classificação: {res['classificacao']}")
            print(f"   📝 Detalhes: {res['detalhes'][:100]}...") # Corta para não poluir
            print(f"   ⏱️ Tempo: {res['tempo_processamento']}s")
            
        except Exception as e:
            print(f"   ❌ Erro: {e}")

    total_time = time.time() - start_total
    print("\n" + "="*60)
    print(f"📊 RELATÓRIO FINAL (30 arquivos)")
    print(f"Tempo Total: {total_time:.1f}s (Média: {total_time/len(results):.1f}s/arq)")
    print("="*60)
    
    # Salva CSV
    csv_filename = os.path.join(output_folder, "relatorio_tecnico.csv")
    import csv
    keys = results[0].keys() if results else []
    if keys:
        with open(csv_filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(results)
        print(f"💾 CSV salvo em: {csv_filename}")
        
        # Gera Excel Profissional
        from generate_report import generate_report
        generate_report(csv_filename)

        # ---------------------------------------------------------
        # Organização de Pastas (O Teste Final)
        # ---------------------------------------------------------
        print("\n🗂️ Organizando arquivos...")
        classifier.organize_files(results, output_folder)

    # Resumo no Console
    from collections import Counter
    counts = Counter([r['classificacao'] for r in results])
    for cat, qtd in counts.most_common():
        print(f"{cat}: {qtd}")

if __name__ == "__main__":
    run_test_30()
