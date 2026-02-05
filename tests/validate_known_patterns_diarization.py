import sys
import os
import glob
import csv
import numpy as np
import time

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

from classifier import CallClassifier

def validate_folder():
    print("="*50)
    print("🧪 VALIDAÇÃO DE DIARIZAÇÃO: PADRÕES CONHECIDOS")
    print("="*50)
    
    input_folder = "/home/rafael/meu_classificador/Audio de atendimento de padrão conhecido"
    output_csv = "relatorios/validacao_padrao_conhecido_diarizacao.csv"
    
    # Busca arquivos suportados RECURSIVAMENTE
    extensions = ['**/*.wav', '**/*.mp3', '**/*.m4a', '**/*.ogg']
    files = []
    for ext in extensions:
        files.extend(glob.glob(os.path.join(input_folder, ext), recursive=True))
        files.extend(glob.glob(os.path.join(input_folder, ext.upper()), recursive=True))
    
    # Limita a 50 (se houver mais)
    files = files[:50]
    total = len(files)
    
    print(f"📂 Pasta: {input_folder}")
    print(f"📄 Arquivos encontrados: {total}")
    
    if total == 0:
        print("❌ Nenhum arquivo encontrado!")
        return

    # Inicializa classificador
    print("🚀 Carregando classificador...")
    classifier = CallClassifier(model_size="large-v3-turbo")
    
    results = []
    
    print(f"\n▶️ Processando {total} arquivos...")
    start_time = time.time()
    
    for i, f in enumerate(files):
        print(f"[{i+1}/{total}] {os.path.basename(f)}...", end="", flush=True)
        res = classifier.classify(f)
        results.append(res)
        
        spk = res.get('num_speakers', 0)
        turns = res.get('trocas_turno', 0)
        print(f" ✅ Spk: {spk} | Turns: {turns} | {res['classificacao']}")

    duration = time.time() - start_time
    print(f"\n⏱️ Tempo total: {duration:.2f}s ({duration/total:.2f}s/arq)")
    
    # Salva CSV
    keys = results[0].keys()
    os.makedirs("relatorios", exist_ok=True)
    with open(output_csv, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(results)
        
    print(f"💾 Relatório salvo em: {output_csv}")
    
    # Análise Rápida
    spk_counts = [r.get('num_speakers', 0) for r in results]
    multi_speaker = sum(1 for s in spk_counts if s >= 2)
    
    print("\n📊 RESUMO:")
    print(f"Total: {total}")
    print(f"1 Falante (Esperado para Máquina): {total - multi_speaker} ({((total-multi_speaker)/total)*100:.1f}%)")
    print(f"2+ Falantes (Possível Falso Positivo): {multi_speaker} ({multi_speaker/total*100:.1f}%)")

if __name__ == "__main__":
    validate_folder()
