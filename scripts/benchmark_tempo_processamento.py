#!/usr/bin/env python3
"""
Benchmark de Tempo de Processamento
Mede o tempo médio para processar 10, 100 e 1000 gravações
"""

import os
import time
import random
import statistics
from collections import defaultdict
from classifier_llm import SmartCallClassifier

def benchmark_processamento(num_gravacoes, num_iteracoes=1):
    """
    Executa benchmark de processamento para N gravações
    
    Args:
        num_gravacoes: Número de gravações para processar
        num_iteracoes: Número de vezes para repetir o teste (para média)
    
    Returns:
        dict com estatísticas de tempo
    """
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
    
    # Inicializa classificador (uma vez para todas as iterações)
    print("🔄 Inicializando classificador...")
    classifier = SmartCallClassifier(model_size="small")
    print(f"📊 RAG carregado: {len(classifier.rag.kb)} padrões")
    print()
    
    resultados = []
    
    for iteracao in range(num_iteracoes):
        print(f"🔄 Iteração {iteracao + 1}/{num_iteracoes}")
        
        # Embaralha os arquivos para cada iteração
        if iteracao > 0:
            random.shuffle(sample_files)
        
        tempos_por_arquivo = []
        tempos_por_etapa = defaultdict(list)
        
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
                elif "Padrão identificado" in detalhes:
                    tempos_por_etapa["CSV_Match"].append(tempo_arquivo)
                elif "Detecção heurística" in detalhes:
                    tempos_por_etapa["Heuristica"].append(tempo_arquivo)
                elif "IA:" in classificacao or "IA Raw" in detalhes:
                    tempos_por_etapa["LLM"].append(tempo_arquivo)
                else:
                    tempos_por_etapa["Regras_Sinal"].append(tempo_arquivo)
                
                if i % max(1, num_gravacoes // 10) == 0:
                    print(f"   [{i}/{num_gravacoes}] Processado - Tempo médio: {statistics.mean(tempos_por_arquivo):.2f}s")
                
            except Exception as e:
                print(f"   ❌ Erro ao processar {file_name}: {e}")
                tempos_por_arquivo.append(0)  # Conta como erro
        
        tempo_total = time.time() - start_total
        
        resultados.append({
            "tempo_total": tempo_total,
            "tempo_medio": statistics.mean(tempos_por_arquivo) if tempos_por_arquivo else 0,
            "tempo_mediano": statistics.median(tempos_por_arquivo) if tempos_por_arquivo else 0,
            "tempo_min": min(tempos_por_arquivo) if tempos_por_arquivo else 0,
            "tempo_max": max(tempos_por_arquivo) if tempos_por_arquivo else 0,
            "tempos_por_etapa": dict(tempos_por_etapa),
            "num_arquivos": len(sample_files)
        })
        
        print(f"   ✅ Tempo total: {tempo_total:.1f}s | Média: {resultados[-1]['tempo_medio']:.2f}s/arquivo")
        print()
    
    # Calcula estatísticas agregadas
    if num_iteracoes > 1:
        tempo_medio_agregado = statistics.mean([r["tempo_medio"] for r in resultados])
        tempo_total_agregado = statistics.mean([r["tempo_total"] for r in resultados])
    else:
        tempo_medio_agregado = resultados[0]["tempo_medio"]
        tempo_total_agregado = resultados[0]["tempo_total"]
    
    # Agrega tempos por etapa
    tempos_etapa_agregados = defaultdict(list)
    for r in resultados:
        for etapa, tempos in r["tempos_por_etapa"].items():
            tempos_etapa_agregados[etapa].extend(tempos)
    
    # Estatísticas por etapa
    stats_etapa = {}
    for etapa, tempos in tempos_etapa_agregados.items():
        if tempos:
            stats_etapa[etapa] = {
                "media": statistics.mean(tempos),
                "mediana": statistics.median(tempos),
                "min": min(tempos),
                "max": max(tempos),
                "count": len(tempos)
            }
    
    return {
        "num_gravacoes": num_gravacoes,
        "num_iteracoes": num_iteracoes,
        "tempo_total_medio": tempo_total_agregado,
        "tempo_medio_por_arquivo": tempo_medio_agregado,
        "tempo_mediano_por_arquivo": statistics.median([r["tempo_mediano"] for r in resultados]),
        "tempo_min": min([r["tempo_min"] for r in resultados]),
        "tempo_max": max([r["tempo_max"] for r in resultados]),
        "stats_por_etapa": stats_etapa,
        "resultados_detalhados": resultados
    }

def main():
    """Executa benchmark completo para 10, 100 e 1000 gravações"""
    
    print("=" * 70)
    print("🚀 BENCHMARK DE TEMPO DE PROCESSAMENTO")
    print("=" * 70)
    print()
    print("Este script mede o tempo médio de processamento para:")
    print("  - 10 gravações")
    print("  - 100 gravações")
    print("  - 1000 gravações")
    print()
    print("⚠️  ATENÇÃO: Este processo pode levar várias horas!")
    print()
    
    resultados_completos = {}
    
    # Benchmark 10 gravações
    print("\n" + "=" * 70)
    print("📊 TESTE 1: 10 GRAVAÇÕES")
    print("=" * 70)
    resultado_10 = benchmark_processamento(10, num_iteracoes=1)
    if resultado_10:
        resultados_completos[10] = resultado_10
    
    # Benchmark 100 gravações
    print("\n" + "=" * 70)
    print("📊 TESTE 2: 100 GRAVAÇÕES")
    print("=" * 70)
    resultado_100 = benchmark_processamento(100, num_iteracoes=1)
    if resultado_100:
        resultados_completos[100] = resultado_100
    
    # Benchmark 1000 gravações (pode ser muito longo, pergunta ao usuário)
    print("\n" + "=" * 70)
    print("📊 TESTE 3: 1000 GRAVAÇÕES")
    print("=" * 70)
    print("⚠️  Este teste pode levar várias horas. Continuar? (já iniciando...)")
    resultado_1000 = benchmark_processamento(1000, num_iteracoes=1)
    if resultado_1000:
        resultados_completos[1000] = resultado_1000
    
    # Relatório Final
    print("\n" + "=" * 70)
    print("📊 RELATÓRIO FINAL - BENCHMARK COMPLETO")
    print("=" * 70)
    print()
    
    print("⏱️  TEMPO MÉDIO POR GRAVAÇÃO:")
    print("-" * 70)
    for num_grav, stats in sorted(resultados_completos.items()):
        tempo_medio = stats["tempo_medio_por_arquivo"]
        tempo_total = stats["tempo_total_medio"]
        tempo_horas = tempo_total / 3600
        print(f"   {num_grav:4d} gravações: {tempo_medio:6.2f}s/arquivo | Total: {tempo_total:8.1f}s ({tempo_horas:5.2f}h)")
    print()
    
    print("📈 ESTATÍSTICAS DETALHADAS:")
    print("-" * 70)
    for num_grav, stats in sorted(resultados_completos.items()):
        print(f"\n   {num_grav} gravações:")
        print(f"      Média:     {stats['tempo_medio_por_arquivo']:.2f}s")
        print(f"      Mediana:   {stats['tempo_mediano_por_arquivo']:.2f}s")
        print(f"      Mínimo:    {stats['tempo_min']:.2f}s")
        print(f"      Máximo:    {stats['tempo_max']:.2f}s")
        
        if stats['stats_por_etapa']:
            print(f"      Por etapa:")
            for etapa, etapa_stats in stats['stats_por_etapa'].items():
                print(f"         {etapa:15s}: {etapa_stats['media']:6.2f}s (n={etapa_stats['count']})")
    print()
    
    # Projeções
    print("🔮 PROJEÇÕES:")
    print("-" * 70)
    if 10 in resultados_completos and 100 in resultados_completos:
        tempo_10 = resultados_completos[10]["tempo_medio_por_arquivo"]
        tempo_100 = resultados_completos[100]["tempo_medio_por_arquivo"]
        
        # Projeção linear simples
        proj_1000 = tempo_100 * 10  # Assumindo linearidade
        proj_10000 = tempo_100 * 100
        
        print(f"   Baseado em 100 gravações ({tempo_100:.2f}s/arquivo):")
        print(f"     1000 gravações: ~{proj_1000/60:.1f} minutos ({proj_1000/3600:.2f} horas)")
        print(f"     10000 gravações: ~{proj_10000/3600:.1f} horas ({proj_10000/86400:.1f} dias)")
    
    if 1000 in resultados_completos:
        tempo_1000 = resultados_completos[1000]["tempo_medio_por_arquivo"]
        proj_10000 = tempo_1000 * 10
        print(f"   Baseado em 1000 gravações ({tempo_1000:.2f}s/arquivo):")
        print(f"     10000 gravações: ~{proj_10000/3600:.1f} horas ({proj_10000/86400:.1f} dias)")
    
    print()
    print("=" * 70)
    
    # Salva resultados em arquivo
    import json
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    output_file = f"relatorios/benchmark_tempo_{timestamp}.json"
    os.makedirs("relatorios", exist_ok=True)
    
    # Converte para formato serializável
    resultados_serializaveis = {}
    for num_grav, stats in resultados_completos.items():
        resultados_serializaveis[num_grav] = {
            "num_gravacoes": stats["num_gravacoes"],
            "tempo_total_medio": stats["tempo_total_medio"],
            "tempo_medio_por_arquivo": stats["tempo_medio_por_arquivo"],
            "tempo_mediano_por_arquivo": stats["tempo_mediano_por_arquivo"],
            "tempo_min": stats["tempo_min"],
            "tempo_max": stats["tempo_max"],
            "stats_por_etapa": {k: {kk: vv for kk, vv in v.items() if kk != 'count'} 
                              for k, v in stats["stats_por_etapa"].items()}
        }
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(resultados_serializaveis, f, indent=2, ensure_ascii=False)
    
    print(f"💾 Resultados salvos em: {output_file}")

if __name__ == "__main__":
    main()




