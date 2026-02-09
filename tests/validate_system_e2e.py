#!/usr/bin/env python3
"""
Sistema de Validação End-to-End v3.4
=====================================
Testa toda a pipeline após migração para google-genai SDK:
- RAG Search (gemini-embedding-001)
- LLM Classification (gemini-2.5-flash-lite)
- Mecanismo de dupla checagem
- Integração completa
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from classifier_llm import SmartCallClassifier
from rag_search import RAGSearch
import json

def test_rag_search():
    """Testa RAG Search com novo SDK"""
    print("\n🔍 [1/4] Testando RAG Search...")
    try:
        rag = RAGSearch()
        if not rag.examples:
            print("  ⚠️  Nenhum exemplo carregado")
            return False
        
        # Testa busca
        query = "cliente que não fala nada"
        results = rag.search(query, top_k=3)
        
        if results:
            print(f"  ✅ RAG funcionando! Encontrou {len(results)} exemplos")
            print(f"     Top match: {results[0]['metadata']['categoria']}")
            return True
        else:
            print("  ❌ RAG não retornou resultados")
            return False
    except Exception as e:
        print(f"  ❌ Erro no RAG: {e}")
        return False

def test_llm_classification():
    """Testa LLM com novo SDK"""
    print("\n🤖 [2/4] Testando LLM Classification...")
    try:
        classifier = SmartCallClassifier()
        
        # Testa com transcrição simples
        test_transcription = "Cliente não falou nada durante a chamada."
        result = classifier._call_gemini_with_retry(test_transcription, bypass_groq=True)
        
        if result and 'categoria' in result:
            print(f"  ✅ LLM funcionando! Classificou como: {result['categoria']}")
            return True
        else:
            print("  ❌ LLM não retornou resultado válido")
            return False
    except Exception as e:
        print(f"  ❌ Erro no LLM: {e}")
        return False

def test_double_check():
    """Testa mecanismo de dupla checagem"""
    print("\n🔄 [3/4] Testando Dupla Checagem...")
    try:
        classifier = SmartCallClassifier()
        
        # Simula resultado que precisa de dupla checagem
        initial_result = {
            'categoria': 'CAIXA_POSTAL',
            'confianca': 0.6,
            'precisa_dupla_checagem': True
        }
        
        # Força chamada de dupla checagem
        transcription = "Olá, deixe sua mensagem após o sinal. Bip."
        final_result = classifier._aplicar_dupla_checagem(
            initial_result, 
            transcription,
            bypass_groq=True
        )
        
        if final_result and 'categoria_final' in final_result:
            print(f"  ✅ Dupla checagem funcionando!")
            print(f"     Inicial: {initial_result.get('categoria')}")
            print(f"     Final: {final_result.get('categoria_final')}")
            return True
        else:
            print("  ❌ Dupla checagem não funcionou")
            return False
    except Exception as e:
        print(f"  ❌ Erro na dupla checagem: {e}")
        return False

def test_full_pipeline(test_files):
    """Testa pipeline completo com arquivos reais"""
    print(f"\n🎬 [4/4] Testando Pipeline Completo ({len(test_files)} arquivos)...")
    
    classifier = SmartCallClassifier()
    results = []
    success_count = 0
    
    for i, file_path in enumerate(test_files, 1):
        try:
            if not os.path.exists(file_path):
                print(f"  ❌ [{i}/{len(test_files)}] Arquivo não encontrado: {file_path}")
                continue
            
            print(f"  🔄 [{i}/{len(test_files)}] Processando {os.path.basename(file_path)}...")
            result = classifier.classify(file_path)
            
            if result and 'classificacao' in result:
                print(f"     ✅ {result['classificacao']} (Confiança: {result.get('confianca_final', 'N/A')})")
                results.append(result)
                success_count += 1
            else:
                print(f"     ❌ Falha na classificação")
                
        except Exception as e:
            print(f"     ❌ Erro: {str(e)[:50]}...")
    
    print(f"\n  📊 Resultado: {success_count}/{len(test_files)} arquivos processados com sucesso")
    
    if success_count > 0:
        print("\n  ✅ Pipeline completo funcionando!")
        return True, results
    else:
        print("\n  ❌ Pipeline falhou")
        return False, []

def main():
    print("="*60)
    print("🚀 VALIDAÇÃO END-TO-END - Sistema v3.4 (google-genai SDK)")
    print("="*60)
    
    # Testes unitários
    rag_ok = test_rag_search()
    llm_ok = test_llm_classification()
    double_check_ok = test_double_check()
    
    # Teste de integração
    test_files = [
        "/home/rafael/gravações para analise/126916_gravacoes_edp-pbx/tmp/gravações_edp/1768726844.134479.WAV",
        "/home/rafael/gravações para analise/126916_gravacoes_edp-pbx/tmp/gravações_edp/1768726856.134496.WAV",
        "/home/rafael/gravações para analise/126916_gravacoes_edp-pbx/tmp/gravações_edp/1768726880.134522.WAV",
        "/home/rafael/gravações para analise/126916_gravacoes_edp-pbx/tmp/gravações_edp/1768726892.134533.WAV",
    ]
    
    pipeline_ok, results = test_full_pipeline(test_files[:4])  # Testa 4 arquivos
    
    # Resumo final
    print("\n" + "="*60)
    print("📋 RESUMO DA VALIDAÇÃO")
    print("="*60)
    print(f"RAG Search:           {'✅ OK' if rag_ok else '❌ FALHOU'}")
    print(f"LLM Classification:   {'✅ OK' if llm_ok else '❌ FALHOU'}")
    print(f"Dupla Checagem:       {'✅ OK' if double_check_ok else '❌ FALHOU'}")
    print(f"Pipeline Completo:    {'✅ OK' if pipeline_ok else '❌ FALHOU'}")
    print("="*60)
    
    all_ok = rag_ok and llm_ok and double_check_ok and pipeline_ok
    
    if all_ok:
        print("\n🎉 SISTEMA TOTALMENTE FUNCIONAL!")
        print("   Pronto para processar lote completo (625 arquivos).")
        
        # Salva resultados para análise
        if results:
            output_path = "relatorios/validacao_end_to_end.json"
            os.makedirs("relatorios", exist_ok=True)
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(results, f, ensure_ascii=False, indent=2)
            print(f"\n📄 Resultados salvos em: {output_path}")
    else:
        print("\n⚠️  SISTEMA COM PROBLEMAS - Investigar falhas antes de rodar produção")
        sys.exit(1)

if __name__ == "__main__":
    main()
