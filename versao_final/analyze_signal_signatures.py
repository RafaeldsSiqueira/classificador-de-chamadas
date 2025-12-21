
import subprocess
import os
import librosa
import numpy as np
import pandas as pd
import glob

def load_audio_safely(file_path):
    # Converte para WAV PCM 16bit temporário usando ffmpeg
    temp_wav = "temp_analysis.wav"
    try:
        subprocess.run([
            "ffmpeg", "-y", "-i", file_path, 
            "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", 
            temp_wav
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        
        y, sr = librosa.load(temp_wav, sr=None)
        return y, sr
    finally:
        if os.path.exists(temp_wav):
            os.remove(temp_wav)

def analyze_category_signatures():
    base_dir = "/home/rafael/meu_classificador/gravações tratadas para comparativo"
    
    # Mapear pastas para categorias
    categories = {
        "LIGACAO_MUDA": "thd_-_ligação_muda",
        "CLIENTE_MUDO": "thd_-_cliente_mudo",
    }
    # Adicionando verificação para pastas que podem ter nomes diferentes
    if os.path.exists(os.path.join(base_dir, "thd_-_falha_de_sinal")):
         categories["FALHA_SINAL"] = "thd_-_falha_de_sinal"
    
    if os.path.exists(os.path.join(base_dir, "thd_-_linha_presa")):
         categories["LINHA_PRESA"] = "thd_-_linha_presa"

    results = []

    print("🔬 Iniciando Análise de Assinatura de Sinal (RMS e Duração)...")
    print("="*60)

    for cat_name, folder_name in categories.items():
        folder_path = os.path.join(base_dir, folder_name)
        if not os.path.exists(folder_path):
            # Tenta busca fuzzy se o nome exato não bater
            found = False
            for d in os.listdir(base_dir):
                if folder_name.replace("thd_-_", "") in d:
                    folder_path = os.path.join(base_dir, d)
                    found = True
                    break
            if not found:
                print(f"⚠️ Pasta não encontrada: {folder_name} (Pulando)")
                continue
            
        files = glob.glob(os.path.join(folder_path, "*.wav")) + glob.glob(os.path.join(folder_path, "*.WAV"))
        print(f"📂 Analisando {len(files)} arquivos de {cat_name}...")

        rms_values = []
        durations = []

        for f in files:
            try:
                # Carrega áudio seguro
                y, sr = load_audio_safely(f)
                
                # Calcula RMS Médio (Energia)
                rms = np.sqrt(np.mean(y**2))
                
                # Duração
                dur = librosa.get_duration(y=y, sr=sr)
                
                rms_values.append(rms)
                durations.append(dur)
                
                # Raw data para scatter plot se quiser
                results.append({
                    "categoria": cat_name,
                    "arquivo": os.path.basename(f),
                    "rms": rms,
                    "duracao": dur
                })
            except Exception as e:
                print(f"Erro em {f}: {e}")

        # Estatísticas da Categoria
        if rms_values:
            print(f"   📊 Estatísticas {cat_name}:")
            print(f"      RMS Médio: {np.mean(rms_values):.6f} (Min: {np.min(rms_values):.6f}, Max: {np.max(rms_values):.6f})")
            print(f"      Duração Média: {np.mean(durations):.2f}s (Min: {np.min(durations):.2f}s, Max: {np.max(durations):.2f}s)")
            
            # Cálculo de Percentis para Limiar Seguro (95%)
            rms_95 = np.percentile(rms_values, 95)
            rms_05 = np.percentile(rms_values, 5)
            print(f"      💡 Intervalo Típico RMS (5%-95%): {rms_05:.6f} a {rms_95:.6f}") # type: ignore
    
    print("="*60)
    
    # Salva CSV bruto para análise posterior
    df = pd.DataFrame(results)
    df.to_csv("analise_assinaturas_sinal.csv", index=False)
    print("💾 Dados brutos salvos em 'analise_assinaturas_sinal.csv'")

if __name__ == "__main__":
    analyze_category_signatures()
