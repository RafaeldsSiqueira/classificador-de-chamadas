#!/usr/bin/env python3
"""Teste simples e rápido do LLM"""
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from classifier_llm import SmartCallClassifier

def test_llm():
    print("🤖 Testando LLM Classification (gemini-2.5-flash-lite)...")
    
    try:
        classifier = SmartCallClassifier()
        print(f"  ✅ Classifier inicializado")
        
        # Teste com texto simples
        transcription = "Cliente não falou nada durante a chamada."
        result = classifier._call_gemini_with_retry(transcription, bypass_groq=True)
        
        if result and 'categoria' in result:
            print(f"  ✅ LLM funcionando! Classificou como: {result['categoria']}")
            return True
        else:
            print("  ❌ LLM não retornou resultado válido")
            return False
    except Exception as e:
        print(f"  ❌ Erro: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_llm()
    sys.exit(0 if success else 1)
