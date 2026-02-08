
import os
import json

def check_missing_patterns():
    base_dir = "Audio de atendimento de padrão conhecido"
    vector_file = "vector_store.json"
    
    # 1. Lista todos os padrões esperados (pastas)
    expected_patterns = set()
    for root, dirs, files in os.walk(base_dir):
        for d in dirs:
            if d.startswith("padrao"):
                expected_patterns.add(d)
                
    # 2. Lista padrões indexados
    indexed_patterns = set()
    if os.path.exists(vector_file):
        with open(vector_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            for item in data:
                indexed_patterns.add(item['padrao'])
    
    # 3. Compara
    missing = expected_patterns - indexed_patterns
    
    print(f"Total Esperado: {len(expected_patterns)}")
    print(f"Total Indexado: {len(indexed_patterns)}")
    print(f"Faltando: {len(missing)}")
    
    if missing:
        print("\nPadrões NÃO Indexados:")
        for p in sorted(missing):
            print(f" - {p}")
    else:
        print("\n✅ Todos os padrões foram indexados!")

if __name__ == "__main__":
    check_missing_patterns()
