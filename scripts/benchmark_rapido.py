#!/usr/bin/env python3
"""
Benchmark Rápido - Mede tempo para 10 e 100 gravações
Versão otimizada que não processa 1000 (muito demorado)
"""

import os
import time
import random
import statistics
from collections import defaultdict
from classifier_llm import SmartCallClassifier

def benchmark_processamento(num_gravacoes):
    """Executa benchmark de processamento para N gravações"""
    
    print("=" * 70)
    print(f"⏱️  BENCHMARK: Processando {num_gravacoes} gravações")
    print("=" * 70)
    print()
    
    # Encontra arquivos de áudio
    base_dir = "/home/rafael/meu_classificador/amostras/gravações"
    all_files = []
    for root, dirs, files in os.walk(base_dir):
        for f in files:
            if f.lower().endswith(('.wav', '.WAV', '.mp3', '.ogg')):
                all_files.append(os.path.join(root, f))
    
    if len(all_files) == 0:
        print("❌ Nenhum arquivo encontrado!")
        return None
    
    if len(all_files) < num_gravacoes:
        print(f"⚠️  Apenas {len(all_files)} arquivos encontrados. Usando todos.")
        sample_files = all_files
    else:
        sample_files = random.sample(all_files, num_gravacoes)
    
    # Inicializa classificador
    print("🔄 Inicializando classificador...")
    start_init = time.time()
    classifier = SmartCallClassifier(model_size="small")
    init_time = time.time() - start_init
    print(f"📊 RAG carregado: {len(classifier.rag.kb)} padrões")
    print(f"⏱️  Tempo de inicialização: {init_time:.2f}s")
    print()
    
    tempos_por_arquivo = []
    tempos_por_etapa = defaultdict(list)
    classificacoes_por_etapa = defaultdict(int)
    
    start_total = time.time()
    
    for i, file_path in enumerate(sample_files, 1):
        file_name = os.path.basename(file_path)
        
        start_arquivo = time.time()
        
        try:
            result = classifier.classify(file_path)
            
            tempo_arquivo = time.time() - start_arquivo
            tempos_por_arquivo.append(tempo_arquivo)
            
            # Classifica o tipo de processamento
            classificacao = result.get("classificacao", "")
            detalhes = result.get("detalhes", "")
            
            if "RAG Semantic Match" in detalhes:
                tempos_por_etapa["RAG_Direto"].append(tempo_arquivo)
                classificacoes_por_etapa["RAG_Direto"] += 1
            elif "Padrão identificado" in detalhes:
                tempos_por_etapa["CSV_Match"].append(tempo_arquivo)
                classificacoes_por_etapa["CSV_Match"] += 1
            elif "Detecção heurística" in detalhes:
                tempos_por_etapa["Heuristica"].append(tempo_arquivo)
                classificacoes_por_etapa["Heuristica"] += 1
            elif "IA:" in classificacao or "IA Raw" in detalhes:
                tempos_por_etapa["LLM"].append(tempo_arquivo)
                classificacoes_por_etapa["LLM"] += 1
            else:
                tempos_por_etapa["Regras_Sinal"].append(tempo_arquivo)
                classificacoes_por_etapa["Regras_Sinal"] += 1
            
            # Progresso a cada 10% ou a cada 10 arquivos (o que for menor)
            progress_interval = max(1, min(num_gravacoes // 10, 10))
            if i % progress_interval == 0:
                tempo_medio_atual = statistics.mean(tempos_por_arquivo)
                tempo_restante_estimado = tempo_medio_atual * (num_gravacoes - i)
                print(f"   [{i:4d}/{num_gravacoes}] Progresso: {i*100/num_gravacoes:.0f}% | "
                      f"Tempo médio: {tempo_medio_atual:.2f}s | "
                      f"Estimado restante: {tempo_restante_estimado/60:.1f}min")
                
        except Exception as e:
            print(f"   ❌ Erro ao processar {file_name}: {e}")
            tempos_por_arquivo.append(0)
    
    tempo_total = time.time() - start_total
    
    # Estatísticas por etapa
    stats_etapa = {}
    for etapa, tempos in tempos_por_etapa.items():
        if tempos:
            stats_etapa[etapa] = {
                "media": statistics.mean(tempos),
                "mediana": statistics.median(tempos),
                "min": min(tempos),
                "max": max(tempos),
                "count": len(tempos),
                "percentual": (len(tempos) / num_gravacoes) * 100
            }
    
    return {
        "num_gravacoes": num_gravacoes,
        "tempo_total": tempo_total,
        "tempo_medio_por_arquivo": statistics.mean(tempos_por_arquivo) if tempos_por_arquivo else 0,
        "tempo_mediano_por_arquivo": statistics.median(tempos_por_arquivo) if tempos_por_arquivo else 0,
        "tempo_min": min(tempos_por_arquivo) if tempos_por_arquivo else 0,
        "tempo_max": max(tempos_por_arquivo) if tempos_por_arquivo else 0,
        "stats_por_etapa": stats_etapa,
        "classificacoes_por_etapa": dict(classificacoes_por_etapa)
    }

def main():
    """Executa benchmark para 10 e 100 gravações"""
    
    print("=" * 70)
    print("🚀 BENCHMARK RÁPIDO DE TEMPO DE PROCESSAMENTO")
    print("=" * 70)
    print()
    print("Este script mede o tempo médio de processamento para:")
    print("  - 10 gravações")
    print("  - 100 gravações")
    print()
    print("💡 Para 1000 gravações, use: python benchmark_tempo_processamento.py")
    print()
    
    resultados = {}
    
    # Benchmark 10 gravações
    print("\n" + "=" * 70)
    print("📊 TESTE 1: 10 GRAVAÇÕES")
    print("=" * 70)
    resultado_10 = benchmark_processamento(10)
    if resultado_10:
        resultados[10] = resultado_10
    
    # Benchmark 100 gravações
    print("\n" + "=" * 70)
    print("📊 TESTE 2: 100 GRAVAÇÕES")
    print("=" * 70)
    print("⚠️  Este teste pode levar alguns minutos...")
    resultado_100 = benchmark_processamento(100)
    if resultado_100:
        resultados[100] = resultado_100
    
    # Relatório Final
    print("\n" + "=" * 70)
    print("📊 RELATÓRIO FINAL - BENCHMARK")
    print("=" * 70)
    print()
    
    print("⏱️  TEMPO MÉDIO POR GRAVAÇÃO:")
    print("-" * 70)
    for num_grav, stats in sorted(resultados.items()):
        tempo_medio = stats["tempo_medio_por_arquivo"]
        tempo_total = stats["tempo_total"]
        tempo_minutos = tempo_total / 60
        print(f"   {num_grav:4d} gravações: {tempo_medio:6.2f}s/arquivo | Total: {tempo_total:8.1f}s ({tempo_minutos:5.2f}min)")
    print()
    
    print("📈 ESTATÍSTICAS DETALHADAS:")
    print("-" * 70)
    for num_grav, stats in sorted(resultados.items()):
        print(f"\n   {num_grav} gravações:")
        print(f"      Média:     {stats['tempo_medio_por_arquivo']:.2f}s")
        print(f"      Mediana:   {stats['tempo_mediano_por_arquivo']:.2f}s")
        print(f"      Mínimo:    {stats['tempo_min']:.2f}s")
        print(f"      Máximo:    {stats['tempo_max']:.2f}s")
        
        if stats['stats_por_etapa']:
            print(f"      Por etapa:")
            for etapa, etapa_stats in sorted(stats['stats_por_etapa'].items(), 
                                            key=lambda x: x[1]['count'], reverse=True):
                print(f"         {etapa:15s}: {etapa_stats['media']:6.2f}s "
                      f"(n={etapa_stats['count']:3d}, {etapa_stats['percentual']:5.1f}%)")
    print()
    
    # Projeções
    print("🔮 PROJEÇÕES:")
    print("-" * 70)
    if 10 in resultados and 100 in resultados:
        tempo_10 = resultados[10]["tempo_medio_por_arquivo"]
        tempo_100 = resultados[100]["tempo_medio_por_arquivo"]
        
        # Projeção para 1000
        proj_1000 = tempo_100 * 10
        proj_1000_horas = proj_1000 / 3600
        
        # Projeção para 10000
        proj_10000 = tempo_100 * 100
        proj_10000_horas = proj_10000 / 3600
        proj_10000_dias = proj_10000 / 86400
        
        print(f"   Baseado em 100 gravações ({tempo_100:.2f}s/arquivo):")
        print(f"     1000 gravações:  ~{proj_1000/60:6.1f} minutos ({proj_1000_horas:5.2f} horas)")
        print(f"     10000 gravações: ~{proj_10000_horas:6.1f} horas ({proj_10000_dias:5.2f} dias)")
        
        # Análise de eficiência
        if resultados[100]['stats_por_etapa']:
            llm_count = resultados[100]['stats_por_etapa'].get('LLM', {}).get('count', 0)
            llm_percent = (llm_count / 100) * 100
            print()
            print(f"   💰 Eficiência:")
            print(f"      Chamadas ao LLM: {llm_count}/100 ({llm_percent:.1f}%)")
            print(f"      Economia estimada: {100 - llm_percent:.1f}% das gravações processadas sem LLM")
    
    print()
    print("=" * 70)
    
    # Salva resultados
    import json
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    output_file = f"relatorios/benchmark_rapido_{timestamp}.json"
    os.makedirs("relatorios", exist_ok=True)
    
    resultados_serializaveis = {}
    for num_grav, stats in resultados.items():
        resultados_serializaveis[num_grav] = {
            "num_gravacoes": stats["num_gravacoes"],
            "tempo_total": stats["tempo_total"],
            "tempo_medio_por_arquivo": stats["tempo_medio_por_arquivo"],
            "tempo_mediano_por_arquivo": stats["tempo_mediano_por_arquivo"],
            "tempo_min": stats["tempo_min"],
            "tempo_max": stats["tempo_max"],
            "stats_por_etapa": {k: {kk: vv for kk, vv in v.items()} 
                              for k, v in stats["stats_por_etapa"].items()}
        }
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(resultados_serializaveis, f, indent=2, ensure_ascii=False)
    
    print(f"💾 Resultados salvos em: {output_file}")

if __name__ == "__main__":
    main()




