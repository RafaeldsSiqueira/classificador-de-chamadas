import pandas as pd
import glob
import os
import sys

def analyze_times():
    # 1. Pegar CSV mais recente
    list_of_files = glob.glob('relatorios/resultado_lote_*.csv') 
    if not list_of_files: return
    latest_file = max(list_of_files, key=os.path.getctime)
    
    print(f"⏱️  Analisando tempos de: {latest_file}")
    df = pd.read_csv(latest_file)
    pd.set_option('display.max_columns', None)
    pd.set_option('display.width', 1000)

    
    if 'elapsed_seconds' not in df.columns:
        print("❌ Coluna 'elapsed_seconds' não encontrada.")
        return

    # 2. Limpar Nomes
    def simplify(x):
        x = str(x).upper()
        if "MÁQUINA" in x or "CONHECIDO" in x or "MAQUINA" in x: return "MÁQUINA (RAG/Mono)"
        if "HUMANO" in x: return "HUMANO (Complexo)"
        if "MUDO" in x or "SILENCIO" in x: return "MUDO (Rápido)"
        if "OPERADORA" in x: return "OPERADORA"
        return "OUTROS"
        
    df['tipo'] = df['classificacao'].apply(simplify)
    
    # 3. Agrupar
    stats = df.groupby('tipo')['elapsed_seconds'].agg(['count', 'mean', 'min', 'max'])
    stats['mean'] = stats['mean'].round(2)
    
    print("\n⚡ Performance por Categoria:")
    print(stats.sort_values('mean'))
    
    # 4. Tempo Total Estimado
    total_files = 813
    processed = len(df)
    avg_global = df['elapsed_seconds'].mean()
    
    remaining = total_files - processed
    time_left_sec = remaining * (avg_global / 4) # /4 workers approx
    
    print(f"\n📊 Global:")
    print(f"- Processados: {processed}/{total_files} ({processed/total_files:.1%})")
    print(f"- Média Geral: {avg_global:.2f}s por arquivo")
    print(f"- Estimativa para terminar: {time_left_sec/60:.1f} minutos")

if __name__ == "__main__":
    analyze_times()
