#!/usr/bin/env python3
"""
Script de Teste das Melhorias Implementadas
Testa o classificador com 10 gravações e mostra:
- Uso do LLM (quando é chamado)
- Heurísticas funcionando
- Campos explícitos (duração, RMS, beep)
- Performance e economia de custos
"""

import os
import random
import time
import csv
from collections import Counter
from classifier_llm import SmartCallClassifier

def run_test():
    # Caminho dos áudios
    base_dir = "/home/rafael/meu_classificador/amostras/gravações"
    
    # Coleta arquivos wav recursivamente
    all_files = []
    for root, dirs, files in os.walk(base_dir):
        for f in files:
            if f.lower().endswith(('.wav', '.WAV')):
                all_files.append(os.path.join(root, f))
    
    if len(all_files) == 0:
        print("❌ Nenhum arquivo de áudio encontrado!")
        return
    
    # Seleciona 10 aleatórios
    if len(all_files) < 10:
        sample_files = all_files
        print(f"⚠️ Apenas {len(all_files)} arquivos encontrados. Usando todos.")
    else:
        sample_files = random.sample(all_files, 10)
    
    print("=" * 70)
    print("🎬 TESTE DAS MELHORIAS IMPLEMENTADAS")
    print("=" * 70)
    print(f"📁 Arquivos selecionados: {len(sample_files)}")
    print(f"📊 Base de dados: {len(all_files)} arquivos disponíveis")
    print("=" * 70)
    print()
    
    # Inicializa o Classificador "SMART"
    print("🔄 Inicializando classificador...")
    classifier = SmartCallClassifier(model_size="small")
    print()
    
    results = []
    stats = {
        "llm_called": 0,
        "llm_skipped": 0,
        "heuristica_humano": 0,
        "rag_match": 0,
        "errors": 0
    }
    
    start_total = time.time()
    
    for i, file_path in enumerate(sample_files, 1):
        file_name = os.path.basename(file_path)
        print(f"[{i}/{len(sample_files)}] 📄 {file_name[:50]}")
        print("-" * 70)
        
        start_time = time.time()
        
        try:
            res = classifier.classify(file_path)
            
            elapsed = time.time() - start_time
            
            # Análise de estatísticas
            classificacao = res.get('classificacao', 'ERRO')
            detalhes = res.get('detalhes', '')
            
            # Verifica se LLM foi chamado
            if 'IA:' in classificacao:
                stats["llm_called"] += 1
                print(f"   🤖 LLM: SIM (chamado)")
            elif 'Detecção heurística' in detalhes:
                stats["heuristica_humano"] += 1
                stats["llm_skipped"] += 1
                print(f"   ✅ Heurística: SIM (economizou LLM)")
            elif 'RAG' in detalhes:
                stats["rag_match"] += 1
                stats["llm_skipped"] += 1
                print(f"   🎯 RAG Match: SIM (economizou LLM)")
            else:
                stats["llm_skipped"] += 1
                print(f"   ⚡ LLM: NÃO (classificado por regras)")
            
            # Mostra campos explícitos se disponíveis
            if 'duracao' in res:
                print(f"   ⏱️  Duração: {res['duracao']:.2f}s")
            if 'rms' in res:
                print(f"   🔊 RMS: {res['rms']:.6f}")
            if 'is_beep' in res and res['is_beep']:
                print(f"   📢 Beep: Detectado")
            
            print(f"   📋 Classificação: {classificacao}")
            print(f"   📝 Detalhes: {detalhes[:80]}...")
            print(f"   ⏱️  Tempo: {elapsed:.2f}s")
            
            results.append(res)
            
        except Exception as e:
            stats["errors"] += 1
            print(f"   ❌ ERRO: {e}")
            import traceback
            traceback.print_exc()
        
        print()
    
    total_time = time.time() - start_total
    
    # Relatório Final
    print("=" * 70)
    print("📊 RELATÓRIO FINAL")
    print("=" * 70)
    print(f"✅ Processados: {len(results)} arquivos")
    print(f"⏱️  Tempo Total: {total_time:.1f}s")
    print(f"📈 Tempo Médio: {total_time/len(results):.2f}s/arquivo")
    print()
    print("📊 ESTATÍSTICAS DE OTIMIZAÇÃO:")
    print(f"   🤖 LLM Chamado: {stats['llm_called']} ({stats['llm_called']*100/len(results):.1f}%)")
    print(f"   ⚡ LLM Pulado: {stats['llm_skipped']} ({stats['llm_skipped']*100/len(results):.1f}%)")
    print(f"   ✅ Heurística Humano: {stats['heuristica_humano']}")
    print(f"   🎯 RAG Match: {stats['rag_match']}")
    print(f"   ❌ Erros: {stats['errors']}")
    print()
    
    # Economia estimada (assumindo $0.001 por chamada LLM)
    economia_percentual = (stats['llm_skipped'] / len(results)) * 100
    custo_sem_otimizacao = len(results) * 0.001
    custo_com_otimizacao = stats['llm_called'] * 0.001
    economia = custo_sem_otimizacao - custo_com_otimizacao
    
    print("💰 ESTIMATIVA DE CUSTOS:")
    print(f"   Sem otimização: ${custo_sem_otimizacao:.4f}")
    print(f"   Com otimização: ${custo_com_otimizacao:.4f}")
    print(f"   💵 Economia: ${economia:.4f} ({economia_percentual:.1f}%)")
    print()
    
    # Distribuição de Classificações
    print("📋 DISTRIBUIÇÃO DE CLASSIFICAÇÕES:")
    counts = Counter([r.get('classificacao', 'ERRO') for r in results])
    for cat, qtd in counts.most_common():
        percent = (qtd / len(results)) * 100
        print(f"   {cat}: {qtd} ({percent:.1f}%)")
    print()
    
    # Salva CSV
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    csv_filename = f"relatorios/teste_melhorias_10_{timestamp}.csv"
    
    os.makedirs("relatorios", exist_ok=True)
    
    if results:
        # Garante todas as chaves possíveis
        all_keys = set()
        for r in results:
            all_keys.update(r.keys())
        all_keys = sorted(all_keys)
        
        with open(csv_filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=all_keys, extrasaction='ignore')
            writer.writeheader()
            writer.writerows(results)
        
        print(f"💾 CSV salvo em: {csv_filename}")
        
        # Gera Excel Profissional
        try:
            from generate_report import generate_report
            generate_report(csv_filename)
            print(f"📊 Relatório Excel gerado com sucesso!")
        except Exception as e:
            print(f"⚠️  Erro ao gerar Excel: {e}")
    
    print("=" * 70)
    print("✅ Teste concluído!")
    print("=" * 70)

if __name__ == "__main__":
    run_test()




