#!/usr/bin/env python3
"""
Teste com 30 gravações - Validação do RAG Completo (254 padrões)
"""

import os
import random
import time
import csv
from collections import Counter
from classifier_llm import SmartCallClassifier

def test_30_gravacoes():
    """Testa classificação com 30 gravações usando RAG completo"""
    
    print("=" * 70)
    print("🧪 TESTE COM 30 GRAVAÇÕES - RAG COMPLETO")
    print("=" * 70)
    print()
    
    # Inicializa classificador
    print("🔄 Inicializando classificador...")
    classifier = SmartCallClassifier(model_size="small")
    print(f"📊 RAG carregado: {len(classifier.rag.kb)} padrões")
    print(f"📋 Padrões conhecidos (CSV): {len(classifier.known_patterns)}")
    print()
    
    # Pega arquivos para testar
    base_dir = "/home/rafael/meu_classificador/amostras/gravações"
    all_files = []
    for root, dirs, files in os.walk(base_dir):
        for f in files:
            if f.lower().endswith(('.wav', '.WAV')):
                all_files.append(os.path.join(root, f))
    
    if len(all_files) == 0:
        print("❌ Nenhum arquivo encontrado!")
        return
    
    # Seleciona 30 arquivos aleatórios
    if len(all_files) < 30:
        sample_files = all_files
        print(f"⚠️ Apenas {len(all_files)} arquivos encontrados. Usando todos.")
    else:
        sample_files = random.sample(all_files, 30)
    
    print(f"📁 Testando com {len(sample_files)} gravações")
    print("=" * 70)
    print()
    
    stats = {
        "total": 0,
        "rag_classification": 0,  # Classificado direto via RAG
        "rag_fewshot": 0,          # Few-Shot usado
        "csv_match": 0,            # Match exato via CSV
        "llm_called": 0,           # LLM foi chamado
        "heuristica": 0,           # Heurística de humano
        "regras_sinal": 0,         # Classificado por regras de sinal
        "rag_patterns_found": {},  # Padrões encontrados
        "classificacoes": [],      # Todas as classificações
        "resultados_completos": [], # Resultados completos com transcricao
        "erros": 0
    }
    
    start_total = time.time()
    
    for i, file_path in enumerate(sample_files, 1):
        file_name = os.path.basename(file_path)
        print(f"[{i}/{len(sample_files)}] {file_name[:50]}")
        
        start_time = time.time()
        
        try:
            result = classifier.classify(file_path)
            stats["total"] += 1
            
            classificacao = result.get("classificacao", "")
            detalhes = result.get("detalhes", "")
            transcricao = result.get("transcricao", "")
            
            elapsed = time.time() - start_time
            stats["classificacoes"].append(classificacao)
            # Salva resultado completo com transcricao para o CSV
            stats["resultados_completos"].append(result)
            
            # Analisa como foi classificado
            if "RAG Semantic Match" in detalhes:
                stats["rag_classification"] += 1
                # Extrai padrão encontrado
                if ":" in detalhes:
                    pattern = detalhes.split(":")[1].strip().split("(")[0].strip()
                    stats["rag_patterns_found"][pattern] = stats["rag_patterns_found"].get(pattern, 0) + 1
                print(f"   🎯 RAG: {detalhes[:50]}...")
            elif "Padrão identificado" in detalhes:
                stats["csv_match"] += 1
                print(f"   ✅ CSV: {detalhes[:50]}...")
            elif "Detecção heurística" in detalhes:
                stats["heuristica"] += 1
                print(f"   ✅ Heurística: {detalhes[:50]}...")
            elif "IA:" in classificacao:
                stats["llm_called"] += 1
                # Verifica se Few-Shot foi usado
                if "EXEMPLO HISTÓRICO" in detalhes or "Few-Shot" in detalhes:
                    stats["rag_fewshot"] += 1
                print(f"   🤖 LLM: {classificacao}")
            else:
                stats["regras_sinal"] += 1
                print(f"   📋 {classificacao}")
            
            print(f"   ⏱️  {elapsed:.2f}s")
            
        except Exception as e:
            stats["erros"] += 1
            print(f"   ❌ Erro: {e}")
        
        print()
    
    total_time = time.time() - start_total
    
    # Relatório Final
    print("=" * 70)
    print("📊 RELATÓRIO FINAL - TESTE COM 30 GRAVAÇÕES")
    print("=" * 70)
    print(f"✅ Total processado: {stats['total']}")
    print(f"⏱️  Tempo total: {total_time:.1f}s (Média: {total_time/stats['total']:.2f}s/arquivo)")
    print()
    
    print("📈 ESTATÍSTICAS DE CLASSIFICAÇÃO:")
    print(f"   🎯 RAG Classificação Direta: {stats['rag_classification']} ({stats['rag_classification']*100/stats['total']:.1f}%)")
    print(f"   📚 Few-Shot RAG: {stats['rag_fewshot']} ({stats['rag_fewshot']*100/stats['total']:.1f}%)")
    print(f"   ✅ CSV Match: {stats['csv_match']} ({stats['csv_match']*100/stats['total']:.1f}%)")
    print(f"   ✅ Heurística Humano: {stats['heuristica']} ({stats['heuristica']*100/stats['total']:.1f}%)")
    print(f"   📊 Regras de Sinal: {stats['regras_sinal']} ({stats['regras_sinal']*100/stats['total']:.1f}%)")
    print(f"   🤖 LLM Chamado: {stats['llm_called']} ({stats['llm_called']*100/stats['total']:.1f}%)")
    if stats['erros'] > 0:
        print(f"   ❌ Erros: {stats['erros']}")
    print()
    
    # Padrões encontrados pelo RAG
    if stats['rag_patterns_found']:
        print("🎯 PADRÕES ENCONTRADOS PELO RAG:")
        for pattern, count in sorted(stats['rag_patterns_found'].items(), key=lambda x: x[1], reverse=True):
            print(f"   {pattern}: {count}x")
        print()
    
    # Distribuição de Classificações
    print("📋 DISTRIBUIÇÃO DE CLASSIFICAÇÕES:")
    counts = Counter(stats['classificacoes'])
    for cat, qtd in counts.most_common():
        percent = (qtd / stats['total']) * 100
        print(f"   {cat}: {qtd} ({percent:.1f}%)")
    print()
    
    # Análise de Eficiência
    uso_rag_total = stats['rag_classification'] + stats['rag_fewshot']
    taxa_uso_rag = (uso_rag_total / stats['total']) * 100
    economia_total = (stats['rag_classification'] + stats['csv_match'] + stats['heuristica'] + stats['regras_sinal']) / stats['total'] * 100
    
    print("💰 EFICIÊNCIA:")
    print(f"   💵 RAG economizou LLM: {stats['rag_classification']*100/stats['total']:.1f}%")
    print(f"   📊 Taxa de uso do RAG: {taxa_uso_rag:.1f}%")
    print(f"   🎯 Classificações sem LLM: {economia_total:.1f}%")
    print()
    
    # Avaliação
    if taxa_uso_rag > 30:
        print("✅✅ RAG EXCELENTE! Taxa de uso muito alta!")
    elif taxa_uso_rag > 20:
        print("✅ RAG funcionando muito bem!")
    elif taxa_uso_rag > 10:
        print("✅ RAG funcionando bem!")
    elif taxa_uso_rag > 5:
        print("⚠️  RAG funcionando, mas pode melhorar")
    else:
        print("❌ RAG não está sendo usado - verificar thresholds")
    
    if economia_total > 80:
        print("✅✅ ECONOMIA EXCELENTE! Pouquíssimas chamadas ao LLM!")
    elif economia_total > 60:
        print("✅ Economia muito boa!")
    
    print("=" * 70)
    
    # Salva resultados
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    csv_filename = f"relatorios/teste_30_gravacoes_{timestamp}.csv"
    
    os.makedirs("relatorios", exist_ok=True)
    
    # Salva resultados completos com transcricao para monitoria humana
    if stats['resultados_completos']:
        with open(csv_filename, 'w', newline='', encoding='utf-8') as f:
            # Inclui todos os campos do resultado, especialmente transcricao
            fieldnames = ['arquivo', 'classificacao', 'detalhes', 'transcricao', 'caminho_completo']
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction='ignore')
            writer.writeheader()
            for result in stats['resultados_completos']:
                # Garante que todos os campos necessários estão presentes
                row = {
                    'arquivo': result.get('arquivo', ''),
                    'classificacao': result.get('classificacao', ''),
                    'detalhes': result.get('detalhes', ''),
                    'transcricao': result.get('transcricao', ''),
                    'caminho_completo': result.get('caminho_completo', '')
                }
                writer.writerow(row)
        print(f"💾 Resultados salvos em: {csv_filename}")
        print(f"   ✅ Transcrição incluída para monitoria humana")
    
    print("=" * 70)

if __name__ == "__main__":
    test_30_gravacoes()

