import pandas as pd
import glob
import os

def consolidar():
    files = glob.glob("relatorios/limpeza_espectral_padrao*.csv")
    summary = []
    
    for f in files:
        try:
            df = pd.read_csv(f)
            # Extrair nome do padrão do nome do arquivo
            basename = os.path.basename(f)
            parts = basename.split("_")
            padrao = next((p for p in parts if p.startswith("padrao")), "desconhecido")
            
            # Algumas versões antigas podem ter colunas diferentes
            col = "nova_classificacao" if "nova_classificacao" in df.columns else None
            if not col:
                # Tenta achar uma coluna que contenha classificações
                for c in df.columns:
                    sample = df[c].dropna().head(5).astype(str).str.upper()
                    if any(sample.str.contains("HUMANO|ROBÔ")):
                        col = c
                        break
            
            if col:
                total = len(df)
                humanos = len(df[df[col].fillna('').astype(str).str.upper().str.contains('HUMANO')])
                robos = len(df[df[col].fillna('').astype(str).str.upper().str.contains('ROBÔ')])
                
                summary.append({
                    "padrao": padrao,
                    "total_arquivos": total,
                    "humanos_detectados": humanos,
                    "robos_confirmados": robos,
                    "percentual_humano": (humanos / total * 100) if total > 0 else 0,
                    "arquivo_relatorio": basename
                })
        except Exception as e:
            print(f"Erro ao ler {f}: {e}")

    df_summary = pd.DataFrame(summary)
    if not df_summary.empty:
        # Agrupa por padrão (caso haja múltiplos arquivos para o mesmo padrão)
        df_grouped = df_summary.groupby("padrao").agg({
            "total_arquivos": "sum",
            "humanos_detectados": "sum",
            "robos_confirmados": "sum"
        }).reset_index()
        
        df_grouped["percentual_humano"] = (df_grouped["humanos_detectados"] / df_grouped["total_arquivos"] * 100)
        df_grouped = df_grouped.sort_values(by="percentual_humano", ascending=False)
        
        output_path = "relatorios/resumo_consolidado_limpeza.csv"
        df_grouped.to_csv(output_path, index=False)
        
        print("\n=== RESUMO CONSOLIDADO DA LIMPEZA (DRY-RUN) ===\n")
        print(df_grouped[["padrao", "total_arquivos", "humanos_detectados", "percentual_humano"]].to_string(index=False))
        print(f"\nTotal de arquivos auditados: {df_grouped['total_arquivos'].sum()}")
        print(f"Total de humanos identificados: {df_grouped['humanos_detectados'].sum()}")
        print(f"Relatório completo salvo em: {output_path}")
    else:
        print("Nenhum dado encontrado.")

if __name__ == "__main__":
    consolidar()
