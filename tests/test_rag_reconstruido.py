#!/usr/bin/env python3
"""
Teste completo do RAG reconstruído - Valida classificação direta e Few-Shot
"""

import os
import random
import time
from classifier_llm import SmartCallClassifier

def test_rag_complete():
    """Testa se o RAG está funcionando corretamente após reconstrução"""
    
    print("=" * 70)
    print("🧪 TESTE COMPLETO DO RAG RECONSTRUÍDO")
    print("=" * 70)
    print()
    
    # Inicializa classificador
    print("🔄 Inicializando classificador...")
    classifier = SmartCallClassifier(model_size="small")
    print(f"📊 RAG carregado: {len(classifier.rag.kb)} padrões")
    print(f"📋 Padrões conhecidos (CSV): {len(classifier.known_patterns)}")
    print()
    
    # Pega alguns arquivos para testar
    base_dir = "/home/rafael/meu_classificador/amostras/gravações"
    all_files = []
    for root, dirs, files in os.walk(base_dir):
        for f in files:
            if f.lower().endswith(('.wav', '.WAV')):
                all_files.append(os.path.join(root, f))
    
    if len(all_files) == 0:
        print("❌ Nenhum arquivo encontrado!")
        return
    
    # Seleciona 15 arquivos aleatórios
    sample_files = random.sample(all_files, min(15, len(all_files)))
    
    print(f"📁 Testando com {len(sample_files)} arquivos aleatórios")
    print("=" * 70)
    print()
    
    stats = {
        "total": 0,
        "rag_classification": 0,  # Classificado direto via RAG (threshold 0.75)
        "rag_fewshot": 0,          # Few-Shot usado (threshold 0.65)
        "csv_match": 0,            # Match exato via CSV
        "llm_called": 0,           # LLM foi chamado
        "heuristica": 0,           # Heurística de humano
        "rag_patterns_found": {}   # Quais padrões foram encontrados
    }
    
    for i, file_path in enumerate(sample_files, 1):
        file_name = os.path.basename(file_path)
        print(f"[{i}/{len(sample_files)}] {file_name[:50]}")
        
        try:
            result = classifier.classify(file_path)
            stats["total"] += 1
            
            classificacao = result.get("classificacao", "")
            detalhes = result.get("detalhes", "")
            
            # Analisa como foi classificado
            if "RAG Semantic Match" in detalhes:
                stats["rag_classification"] += 1
                # Extrai padrão encontrado
                if ":" in detalhes:
                    pattern = detalhes.split(":")[1].strip().split("(")[0].strip()
                    stats["rag_patterns_found"][pattern] = stats["rag_patterns_found"].get(pattern, 0) + 1
                print(f"   🎯 RAG Classificação Direta: {detalhes[:60]}...")
            elif "EXEMPLO HISTÓRICO" in detalhes or "Few-Shot" in detalhes:
                stats["rag_fewshot"] += 1
                print(f"   📚 Few-Shot RAG usado")
                if "IA:" in classificacao:
                    stats["llm_called"] += 1
            elif "Padrão identificado" in detalhes:
                stats["csv_match"] += 1
                print(f"   ✅ CSV Match: {detalhes[:60]}...")
            elif "Detecção heurística" in detalhes:
                stats["heuristica"] += 1
                print(f"   ✅ Heurística Humano: {detalhes[:60]}...")
            elif "IA:" in classificacao:
                stats["llm_called"] += 1
                print(f"   🤖 LLM: {classificacao}")
            else:
                print(f"   📋 {classificacao}")
            
        except Exception as e:
            print(f"   ❌ Erro: {e}")
            import traceback
            traceback.print_exc()
        
        print()
    
    # Relatório Final
    print("=" * 70)
    print("📊 RELATÓRIO FINAL - RAG RECONSTRUÍDO")
    print("=" * 70)
    print(f"✅ Total processado: {stats['total']}")
    print()
    print("📈 ESTATÍSTICAS DE CLASSIFICAÇÃO:")
    print(f"   🎯 RAG Classificação Direta: {stats['rag_classification']} ({stats['rag_classification']*100/stats['total']:.1f}%)")
    print(f"   📚 Few-Shot RAG (contexto): {stats['rag_fewshot']} ({stats['rag_fewshot']*100/stats['total']:.1f}%)")
    print(f"   ✅ CSV Match (busca exata): {stats['csv_match']} ({stats['csv_match']*100/stats['total']:.1f}%)")
    print(f"   ✅ Heurística Humano: {stats['heuristica']} ({stats['heuristica']*100/stats['total']:.1f}%)")
    print(f"   🤖 LLM Chamado: {stats['llm_called']} ({stats['llm_called']*100/stats['total']:.1f}%)")
    print()
    
    # Padrões encontrados
    if stats['rag_patterns_found']:
        print("🎯 PADRÕES ENCONTRADOS PELO RAG:")
        for pattern, count in sorted(stats['rag_patterns_found'].items(), key=lambda x: x[1], reverse=True):
            print(f"   {pattern}: {count}x")
        print()
    
    # Análise de eficiência
    uso_rag_total = stats['rag_classification'] + stats['rag_fewshot']
    taxa_uso_rag = (uso_rag_total / stats['total']) * 100
    
    print("💰 EFICIÊNCIA:")
    economia_rag = stats['rag_classification'] / stats['total'] * 100
    print(f"   💵 RAG economizou LLM em {economia_rag:.1f}% dos casos")
    print(f"   📊 Taxa de uso do RAG: {taxa_uso_rag:.1f}%")
    print()
    
    if taxa_uso_rag > 20:
        print("✅ RAG está funcionando bem!")
    elif taxa_uso_rag > 5:
        print("⚠️  RAG está funcionando, mas pode melhorar com mais padrões")
    else:
        print("❌ RAG não está sendo usado - verificar thresholds ou padrões")
    
    print("=" * 70)

if __name__ == "__main__":
    test_rag_complete()




