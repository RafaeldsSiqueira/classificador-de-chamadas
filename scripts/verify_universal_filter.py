#!/usr/bin/env python3
import os
import sys
import logging

# Add src to path so relative imports work
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
# Also add project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from classifier_llm import SmartCallClassifier

# Configure logging to see our print statements
logging.basicConfig(level=logging.INFO)

def test_file(file_path):
    print(f"--- Testando arquivo: {file_path} ---")
    
    if not os.path.exists(file_path):
        print("❌ Arquivo não encontrado")
        return

    # Initialize classifier
    print("Inicializando classificador...")
    classifier = SmartCallClassifier(device="cpu")
    
    # Run classification
    print("Classificando...")
    result = classifier.classify(file_path)
    
    print("\n--- Resultado Final ---")
    print(f"Classificação: {result.get('categoria')}")
    print(f"Razão: {result.get('razao')}")
    print(f"Confiança: {result.get('confianca')}")
    print(f"Detalhes: {result.get('detalhes')}")
    print(f"Metadados Forenses: {result.get('forensic_score', 'N/A')}")
    print(f"Flag Force LLM: {result.get('force_llm', False)}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python3 scripts/verify_universal_filter.py <arquivo_audio>")
        sys.exit(1)
        
    test_file(sys.argv[1])
