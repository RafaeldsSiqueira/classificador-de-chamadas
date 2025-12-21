
import pandas as pd
import os
import glob

search_path = "/home/rafael/meu_classificador/anlise_comparativa"
files = glob.glob(os.path.join(search_path, "*.xlsx"))

for f in files:
    print(f"\n--- Arquivo: {os.path.basename(f)} ---")
    try:
        df = pd.read_excel(f, nrows=5)
        print("Colunas:", df.columns.tolist())
        print("Primeiras 3 linhas:")
        print(df.head(3).to_string())
    except Exception as e:
        print(f"Erro ao ler: {e}")
