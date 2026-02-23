import os
import csv
from pathlib import Path

# Base directory where humans are moved to
QUARANTINE_DIR = "/home/rafael/meu_classificador/Audio de atendimento de padrão conhecido/quarentena_humanos"
OUTPUT_CSV = "relatorios/lista_humanos_resgatados.csv"

def list_humans():
    print(f"🔍 Varrendo {QUARANTINE_DIR}...")
    
    total_files = 0
    all_files = []
    
    if not os.path.exists(QUARANTINE_DIR):
        print(f"❌ Pasta não encontrada: {QUARANTINE_DIR}")
        return

    # Walk through the directory tree
    for root, dirs, files in os.walk(QUARANTINE_DIR):
        for file in files:
            if file.lower().endswith(('.wav', '.mp3', '.ogg')):
                full_path = os.path.join(root, file)
                # The parent folder name IS the pattern name (e.g. padrao95)
                parent_pattern = os.path.basename(root)
                
                all_files.append({
                    "padrao_origem": parent_pattern,
                    "arquivo": file,
                    "caminho_completo": full_path
                })
                total_files += 1

    # Write to CSV
    os.makedirs(os.path.dirname(OUTPUT_CSV), exist_ok=True)
    with open(OUTPUT_CSV, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=["padrao_origem", "arquivo", "caminho_completo"])
        writer.writeheader()
        writer.writerows(all_files)

    print(f"✅ Encontrados {total_files} arquivos em pastas '_revisar_humanos'.")
    print(f"📄 Lista salva em: {OUTPUT_CSV}")
    
    # Print summary by pattern (Top 10)
    print("\n📊 Top 10 Padrões com mais Humanos:")
    from collections import Counter
    counts = Counter([f['padrao_origem'] for f in all_files])
    for pat, count in counts.most_common(10):
        print(f"   {pat}: {count}")

if __name__ == "__main__":
    list_humans()
