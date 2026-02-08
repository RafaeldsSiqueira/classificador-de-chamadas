import csv
import sys
import os

def load_csv(filepath):
    data = {}
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            data[row['arquivo']] = row
    return data

def compare_reports(old_file, new_file):
    print(f"Comparing:\nOLD: {old_file}\nNEW: {new_file}\n")
    
    old_data = load_csv(old_file)
    new_data = load_csv(new_file)
    
    # Stats
    old_counts = {}
    new_counts = {}
    changes = []
    
    # Process New Data
    for filename, new_row in new_data.items():
        new_class = new_row['classificacao']
        new_counts[new_class] = new_counts.get(new_class, 0) + 1
        
        if filename in old_data:
            old_row = old_data[filename]
            old_class = old_row['classificacao']
            
            if old_class != new_class:
                changes.append({
                    "filename": filename,
                    "old": old_class,
                    "new": new_class,
                    "old_details": old_row.get('detalhes', ''),
                    "new_details": new_row.get('detalhes', ''),
                    "trans": new_row.get('transcricao', '')
                })
        else:
            print(f"NEW FILE: {filename}")

    # Process Old Data (for counts)
    for filename, old_row in old_data.items():
        old_class = old_row['classificacao']
        old_counts[old_class] = old_counts.get(old_class, 0) + 1

    print("=== SUMMARY OF CHANGES ===")
    if not changes:
        print("✅ No classification changes found.")
    else:
        for c in changes:
            print(f"🔄 {c['filename']}: {c['old']} -> {c['new']}")
            if c['new'] == "ATENDIMENTO DE MÁQUINA":
                 print(f"   Success! Rescued via: {c['new_details']}")
            elif c['new'] == "LIGAÇÃO MUDA" and "Alucinação" in c['new_details']:
                 print(f"   Safety! Hallucination filtered.")
            print(f"   Transc: {c['trans']}")
            print("-" * 40)

    print("\n=== STATISTICS ===")
    all_classes = set(list(old_counts.keys()) + list(new_counts.keys()))
    print(f"{'CLASS':<30} | {'OLD':<5} | {'NEW':<5} | {'DIFF':<5}")
    for cls in sorted(all_classes):
        o = old_counts.get(cls, 0)
        n = new_counts.get(cls, 0)
        diff = n - o
        print(f"{cls:<30} | {o:<5} | {n:<5} | {diff:+d}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python compare.py old.csv new.csv")
        sys.exit(1)
        
    compare_reports(sys.argv[1], sys.argv[2])
