import os
import glob
import numpy as np
import pandas as pd
import librosa
import matplotlib.pyplot as plt
import seaborn as sns

# Ajuste do caminho de importação assumindo execução da raiz do repositório
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from src.thd.thd_engine import layer_4_spectral_features

# =====================================================================
# ETAPA 1: Ingestão de Dados (WAV to PCM)
# =====================================================================
def load_audio(file_path):
    """
    Carrega até 2.5s do áudio forçando padronização: 8000Hz, Mono, float32 (-1.0 to 1.0).
    Ignora librosa resampling caro onde desnecessário.
    """
    try:
        y, sr = librosa.load(file_path, sr=8000, mono=True, duration=2.5)
        return y, sr
    except Exception as e:
        print(f"Erro processando {file_path}: {e}")
        return np.array([]), 8000

# =====================================================================
# ETAPA 2: Extração Massiva em Lote via THD_ENGINE
# =====================================================================
def extract_features(base_dir="amostras"):
    """
    Varre os diretórios organizados de amostras do Call Center.
    Itera sobre o sub-diretório de Máquinas (URA/Caixa) e Humanos.
    """
    human_dir = os.path.join(base_dir, "humano")
    machine_dir = os.path.join(base_dir, "maquinas")
    
    data = []
    
    def process_dir(directory, category):
        if not os.path.exists(directory):
            print(f"⚠️ [WARNING] Diretório não encontrado: {directory}")
            print("   -> Por favor, crie as pastas e adicione arquivos .wav de 2.5s antes da rodada.")
            return
            
        files = glob.glob(os.path.join(directory, "*.[wW][aA][vV]"))
        print(f"🔍 [{category}] Escaneando {len(files)} áudios em {directory}...")
        
        for file in files:
            y, sr = load_audio(file)
            if len(y) == 0:
                continue
                
            # 1. Usando a Camada do THD (Engine Real de Produção)
            flatness_std, centroid_std, zcr_std = layer_4_spectral_features(y, sr)
            
            # 2. Extração de métricas adicionais requeridas para calibração passiva:
            # rolloff_mean e flatness_mean não vão na engine de ultra latência, mas usamos no estudo
            n_fft = 512
            if len(y) < n_fft:
                y = np.pad(y, (0, n_fft - len(y)), mode='constant')
                
            rolloff = librosa.feature.spectral_rolloff(y=y, sr=sr, n_fft=n_fft)[0]
            rolloff_mean = float(np.mean(rolloff))
            
            flatness = librosa.feature.spectral_flatness(y=y, n_fft=n_fft)[0]
            flatness_mean = float(np.mean(flatness))
            
            data.append({
                "arquivo": os.path.basename(file),
                "categoria_real": category,
                "rolloff_mean": rolloff_mean,
                "flatness_mean": flatness_mean,
                "flatness_std": flatness_std,
                "centroid_std": centroid_std,
                "zcr_std": zcr_std
            })
            
    # Rodar Extração
    process_dir(human_dir, "HUMANO")
    process_dir(machine_dir, "MAQUINA")
    
    df = pd.DataFrame(data)
    return df

# =====================================================================
# ETAPA 3: Matriz de Busca / Machine Learning Limits (In Dubio Pro Humano)
# =====================================================================
def search_optimal_thresholds(df):
    """
    Testa múltiplas combinações de thresholds (Grid Search).
    Objetivo: Maximizar Taxa de Acerto de Máquinas sem Falsos Positivos em Humanos.
    Constraint Rígida: Falso Positivo (Humano->Máquina) tem que ser < 1.0%.
    """
    if df.empty:
        return
        
    print(f"\n📊 Total de Registros Consolidados: {len(df)}")
    if 'HUMANO' not in df['categoria_real'].values or 'MAQUINA' not in df['categoria_real'].values:
         print("❌ Erro de Calibração: Necessário pelo menos 1 amostra de cada tipo para o balanceamento algébrico.")
         return
         
    # Máquinas (sintéticas) possuem desvios padrão minúsculos (som robótico uniforme)
    # Criamos o Grid em base nos quartis locais
    f_stds = np.linspace(df['flatness_std'].min(), df['flatness_std'].quantile(0.8), 30)
    c_stds = np.linspace(df['centroid_std'].min(), df['centroid_std'].quantile(0.8), 30)
    
    melhor_config = None
    max_acerto_maquina = 0.0
    
    total_humanos = len(df[df['categoria_real'] == 'HUMANO'])
    total_maquinas = len(df[df['categoria_real'] == 'MAQUINA'])
    
    print("⏳ Executando hiper-varredura Bayesiana/Grid...")
    
    for f in f_stds:
        for c in c_stds:
            # Regra Combinada Hipotética:
            # SE flatness_std E centroid_std são muito baixos -> ENTÃO É MAQUINA
            df['pred_maquina_teste'] = (df['flatness_std'] <= f) & (df['centroid_std'] <= c)
            
            # Cálculo do Falso Positivo (Crucial - In dubio pro Humano)
            falso_pos_humano = df[(df['categoria_real'] == 'HUMANO') & df['pred_maquina_teste']]
            taxa_falha_lead = len(falso_pos_humano) / total_humanos
            
            # Cálculo de True Positive de Máquina
            true_pos_maquina = df[(df['categoria_real'] == 'MAQUINA') & df['pred_maquina_teste']]
            taxa_acerto_maquina = len(true_pos_maquina) / total_maquinas
            
            # Barreira de contenção: A tolerância máxima para perda de lead humano é de 1%
            if taxa_falha_lead <= 0.01:
                if taxa_acerto_maquina > max_acerto_maquina:
                    max_acerto_maquina = taxa_acerto_maquina
                    melhor_config = (f, c, taxa_falha_lead)

    print("\n🎯 | RESULTADOS DE TRAMA DE LIMIARES (LIMITS)")
    print("-" * 50)
    if melhor_config:
        f_ideal, c_ideal, fp_rate = melhor_config
        print(f" [V] Ajuste Flatness (Variance Entropy) : <= {f_ideal:.5f}")
        print(f" [V] Ajuste Centroid (Spectral Mass)  : <= {c_ideal:.5f}")
        print("-" * 50)
        print(f" 🤖 Acerto Genuíno em Máquinas : {max_acerto_maquina*100:.1f}% detectadas com certeza absoluta.")
        print(f" 👤 Perda Marginal de Leads Hum.: {fp_rate*100:.2f}% (Teto preservado < 1.0%)")
        print(" -> Sugestão: Atualize os operadores da 'Camada 4' de thd_engine.py com estes valores.")
    else:
        print(" [X] O Grid Search não achou um separador limpo linear sob a restrição de <1% perda.")

    return melhor_config

# =====================================================================
# ETAPA 4: Relatório Visual Matricial (Data Science Plot)
# =====================================================================
def generate_reports(df):
    """
    Gera as visualizações solicitadas criando Mapas 2D coloridos
    """
    if df.empty: return
    
    print("\n📈 Renderizando Matrizes Visuais (Seaborn)...")
    os.makedirs('relatorios', exist_ok=True)
    
    # Paleta Telecom (Humano = Sangue/Vermelho, Máquina = Cobalt/Azul)
    custom_palette = {'HUMANO': '#E63946', 'MAQUINA': '#1D3557'}
    
    # 1. Centroid STD vs Rolloff Mean
    plt.figure(figsize=(10, 6))
    sns.scatterplot(data=df, x='centroid_std', y='rolloff_mean', hue='categoria_real', palette=custom_palette, alpha=0.8)
    plt.title('Calibração THD Acústica - Assinatura Ruidosa vs Frequência de Queda')
    plt.xlabel('Centroid Variance (Variação Espectral da Voz)')
    plt.ylabel('Rolloff Mean')
    plt.grid(True, alpha=0.3)
    plt.savefig('relatorios/thd_scatter_centroid_rolloff.png', dpi=150)
    plt.close()
    
    # 2. Flatness STD vs ZCR STD (Principais ofensores de Robô)
    plt.figure(figsize=(10, 6))
    sns.scatterplot(data=df, x='flatness_std', y='zcr_std', hue='categoria_real', palette=custom_palette, alpha=0.8)
    plt.title('Calibração THD Espectral - Wiener Entropy vs Passagem de Zeros')
    plt.xlabel('Flatness Variance (Distorção da Voz Sintética)')
    plt.ylabel('ZCR Variance (Variação Monotônica)')
    plt.grid(True, alpha=0.3)
    plt.savefig('relatorios/thd_scatter_flatness_zcr.png', dpi=150)
    plt.close()
    
    print(" ✅ Snapshots salvos com sucesso na pasta /relatorios/")


if __name__ == "__main__":
    print("="*60)
    print(" 🛠️  THD ULTRA-LOW LATENCY: LABORATÓRIO DE CALIBRAÇÃO 🛠️")
    print("="*60)
    
    df_metricas = extract_features("amostras")
    
    if not df_metricas.empty:
        search_optimal_thresholds(df_metricas)
        generate_reports(df_metricas)
    else:
        print("\n⏳ Sem dados para analisar. Operação suspensa.")
