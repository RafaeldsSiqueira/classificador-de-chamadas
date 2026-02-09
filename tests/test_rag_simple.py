#!/usr/bin/env python3
"""Teste simples e rápido do RAG Search"""
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from rag_search import RAGSearch

def test_rag():
    print("🔍 Testando RAG Search (google-genai SDK)...")
    
    try:
        rag = RAGSearch()
        print(f"  ✅ RAG inicializado ({len(rag.examples)} exemplos carregados)")
        
        # Teste de busca
        query = "cliente não falou nada"
        results = rag.search(query, top_k=3)
        
        if results:
            print(f"  ✅ Busca funcionando! Top match: {results[0]['metadata']['categoria']}")
            return True
        else:
            print("  ❌ Busca não retornou resultados")
            return False
    except Exception as e:
        print(f"  ❌ Erro: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_rag()
    sys.exit(0 if success else 1)
