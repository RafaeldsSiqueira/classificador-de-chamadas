import os
import pandas as pd
import glob

def generate_master_list():
    # Encontra todos os CSVs de relatório
    csv_files = glob.glob("relatorios/limpeza_espectral_*.csv")
    print(f"📂 Encontrados {len(csv_files)} relatórios CSV.")
    
    all_humans = []
    
    for f in csv_files:
        try:
            df = pd.read_csv(f)
            # Filtra onde nova_classificacao contém HUMANO
            if "nova_classificacao" in df.columns:
                humans = df[df["nova_classificacao"].str.contains("HUMANO", na=False)]
                
                if not humans.empty:
                    # Adiciona coluna de origem se não tiver
                    if "arquivo_origem_csv" not in humans.columns:
                        humans["arquivo_origem_csv"] = os.path.basename(f)
                    all_humans.append(humans)
        except Exception as e:
            print(f"⚠️ Erro ao ler {f}: {e}")
            
    if all_humans:
        master_df = pd.concat(all_humans, ignore_index=True)
        
        # Seleciona colunas relevantes
        cols = ["arquivo", "nova_classificacao", "motivo", "transcricao", "score_sintetico"]
        # Garante que existem
        cols = [c for c in cols if c in master_df.columns]
        
        final_df = master_df[cols]
        
        output_path = "relatorios/lista_final_humanos_auditada.csv"
        final_df.to_csv(output_path, index=False)
        
        print(f"✅ Relatório Unificado Gerado: {output_path}")
        print(f"👥 Total de Humanos Encontrados nos CSVs: {len(final_df)}")
        
        # Amostragem de motivos para validação
        print("\n🔍 Exemplos de Motivos (Análise Combinada):")
        print(final_df["motivo"].head(5).to_string(index=False))
    else:
        print("❌ Nenhum humano encontrado nos CSVs.")

if __name__ == "__main__":
    generate_master_list()
