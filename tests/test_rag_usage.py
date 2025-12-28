#!/usr/bin/env python3
"""
Script para testar e verificar o uso do RAG nas classificações
"""

import os
import random
from classifier_llm import SmartCallClassifier

def test_rag_usage():
    """Testa se o RAG está sendo usado e está classificando corretamente"""
    
    print("=" * 70)
    print("🔍 TESTE DE USO DO RAG (Padrões Conhecidos)")
    print("=" * 70)
    print()
    
    # Inicializa classificador
    print("🔄 Inicializando classificador...")
    classifier = SmartCallClassifier(model_size="small")
    print(f"📊 RAG carregado: {len(classifier.rag.kb)} padrões")
    print(f"📋 Padrões conhecidos (CSV): {len(classifier.known_patterns)}")
    print()
    
    # Pega alguns arquivos aleatórios para testar
    base_dir = "/home/rafael/meu_classificador/amostras/gravações"
    all_files = []
    for root, dirs, files in os.walk(base_dir):
        for f in files:
            if f.lower().endswith(('.wav', '.WAV')):
                all_files.append(os.path.join(root, f))
    
    if len(all_files) == 0:
        print("❌ Nenhum arquivo encontrado!")
        return
    
    # Seleciona 20 arquivos aleatórios
    sample_files = random.sample(all_files, min(20, len(all_files)))
    
    print(f"📁 Testando com {len(sample_files)} arquivos aleatórios")
    print("=" * 70)
    print()
    
    stats = {
        "total": 0,
        "rag_hits": 0,
        "csv_hits": 0,
        "rag_scores": [],
        "rag_patterns": {}
    }
    
    for i, file_path in enumerate(sample_files, 1):
        file_name = os.path.basename(file_path)
        print(f"[{i}/{len(sample_files)}] {file_name[:50]}")
        
        try:
            result = classifier.classify(file_path)
            stats["total"] += 1
            
            classificacao = result.get("classificacao", "")
            detalhes = result.get("detalhes", "")
            
            # Verifica se foi RAG
            if "RAG Semantic Match" in detalhes:
                stats["rag_hits"] += 1
                # Extrai padrão e score
                if ":" in detalhes:
                    parts = detalhes.split(":")
                    if len(parts) >= 2:
                        pattern_part = parts[1].strip().split("(")[0].strip()
                        score_part = detalhes.split("Conf:")[-1].strip().split(")")[0]
                        try:
                            score = float(score_part)
                            stats["rag_scores"].append(score)
                            stats["rag_patterns"][pattern_part] = stats["rag_patterns"].get(pattern_part, 0) + 1
                        except:
                            pass
                print(f"   🎯 RAG HIT: {detalhes}")
            elif "Padrão identificado" in detalhes:
                stats["csv_hits"] += 1
                print(f"   ✅ CSV Match: {detalhes}")
            elif classificacao == "ATENDIMENTO DE PADRÃO CONHECIDO":
                print(f"   ⚠️  Classificado como padrão conhecido mas sem detalhes: {detalhes}")
            else:
                print(f"   📋 {classificacao}")
            
        except Exception as e:
            print(f"   ❌ Erro: {e}")
        
        print()
    
    # Relatório Final
    print("=" * 70)
    print("📊 RELATÓRIO DE USO DO RAG")
    print("=" * 70)
    print(f"Total processado: {stats['total']}")
    print(f"RAG Hits: {stats['rag_hits']} ({stats['rag_hits']*100/stats['total']:.1f}%)")
    print(f"CSV Hits: {stats['csv_hits']} ({stats['csv_hits']*100/stats['total']:.1f}%)")
    print(f"Total padrões conhecidos: {stats['rag_hits'] + stats['csv_hits']}")
    print()
    
    if stats['rag_scores']:
        print(f"📈 Estatísticas de Score RAG:")
        print(f"   Média: {sum(stats['rag_scores'])/len(stats['rag_scores']):.3f}")
        print(f"   Mínimo: {min(stats['rag_scores']):.3f}")
        print(f"   Máximo: {max(stats['rag_scores']):.3f}")
        print()
    
    if stats['rag_patterns']:
        print(f"🎯 Padrões encontrados pelo RAG:")
        for pattern, count in sorted(stats['rag_patterns'].items(), key=lambda x: x[1], reverse=True):
            print(f"   {pattern}: {count}x")
        print()
    
    # Análise
    taxa_uso = (stats['rag_hits'] + stats['csv_hits']) * 100 / stats['total']
    print(f"💡 Taxa de uso de padrões conhecidos: {taxa_uso:.1f}%")
    
    if taxa_uso < 10:
        print("⚠️  ATENÇÃO: Taxa de uso muito baixa!")
        print("   Possíveis causas:")
        print("   - Threshold muito alto (0.90)")
        print("   - Padrões não cobrem os casos testados")
        print("   - Transcrições muito diferentes dos padrões cadastrados")
    
    print("=" * 70)

if __name__ == "__main__":
    test_rag_usage()




