"""
forensic_calibration.py — Fase 2 do Roadmap Anti-Spoofing
=========================================================
Objetivo: Descobrir thresholds reais para as features de 2ª geração
          (HNR, F0 Jitter, MFCC Variance) usando SEUS áudios de produção.

Estrutura de diretórios esperada:
  amostras/
    humano/     ← WAVs de chamadas humanas confirmadas (PABX Stoco)
    maquinas/   ← WAVs de URAs/TTS/caixa-postal confirmadas

Como usar:
  1. Copiar ~20+ WAVs de cada classe para as pastas acima
  2. Rodar da raiz do projeto:
       python scripts/forensic_calibration.py
  3. Ver os scatter plots em relatorios/forensic_*.png
  4. Anotar os thresholds sugeridos no output do terminal
"""

import os
import glob
import sys
import warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
import librosa
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import seaborn as sns

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# ─────────────────────────────────────────────────────────────────────────────
# ETAPA 1: Extração das Features Anti-Spoofing
# ─────────────────────────────────────────────────────────────────────────────

def extract_anti_spoof_features(audio_path, duration_limit=15.0):
    """
    Extrai as 3 features forenses de 2ª geração:
      - hnr_proxy_db     : HNR aproximado via HPSS (alto = robótico)
      - f0_delta_std     : Variância do Jitter de Pitch (baixo = robótico)
      - mfcc_temporalvar : Variância temporal dos MFCC delta (baixo = robótico)

    Também mantém as features existentes para comparação:
      - centroid_std, flatness_mean, zcr_std, rolloff_mean
    """
    try:
        y, sr = librosa.load(audio_path, duration=duration_limit, sr=None)
    except Exception as e:
        print(f"   ⚠️  Falha ao carregar {os.path.basename(audio_path)}: {e}")
        return None

    if len(y) < sr * 0.5:   # menos de 0.5s → ignora
        return None

    feats = {"arquivo": os.path.basename(audio_path), "duracao_s": len(y) / sr}

    # ── Features legadas (manter para rastreabilidade) ────────────────────
    try:
        rolloff    = librosa.feature.spectral_rolloff(y=y, sr=sr, roll_percent=0.85)
        centroid   = librosa.feature.spectral_centroid(y=y, sr=sr)
        flatness   = librosa.feature.spectral_flatness(y=y)
        zcr        = librosa.feature.zero_crossing_rate(y=y)

        feats["rolloff_mean"]   = float(np.mean(rolloff))
        feats["centroid_std"]   = float(np.std(centroid))
        feats["flatness_mean"]  = float(np.mean(flatness))
        feats["zcr_std"]        = float(np.std(zcr))
    except Exception as e:
        print(f"   ⚠️  Features legadas falhou em {feats['arquivo']}: {e}")
        feats.update({"rolloff_mean": 0, "centroid_std": 0,
                      "flatness_mean": 0, "zcr_std": 0})

    # ── Feature 1: HNR Proxy via HPSS ────────────────────────────────────
    # Separa componente harmônica (voz tonal) da percussiva (ruído+consoantes).
    # TTS tem componente harmônica EXCESSIVAMENTE alta → HNR muito alto.
    # Humano em call center tem ruído de fundo, respiração → HNR mais sujinho.
    try:
        y_harm, y_perc = librosa.effects.hpss(y)
        e_harm = float(np.mean(y_harm ** 2))
        e_perc = float(np.mean(y_perc ** 2))
        hnr_db = 10 * np.log10(e_harm / (e_perc + 1e-9))
        feats["hnr_proxy_db"] = round(hnr_db, 3)
    except Exception as e:
        print(f"   ⚠️  HPSS falhou em {feats['arquivo']}: {e}")
        feats["hnr_proxy_db"] = 0.0

    # ── Feature 2: F0 Jitter (variância da derivada do pitch) ────────────
    # Corda vocal humana oscila de forma orgânica ciclo-a-ciclo (jitter).
    # TTS neural é excessivamente suave → baixo std da derivada de F0.
    try:
        # Usa apenas a componente harmônica (mais limpa para YIN)
        y_for_f0 = y_harm if "y_harm" in dir() else y
        f0 = librosa.yin(y_for_f0, fmin=60, fmax=400, sr=sr)
        f0_voiced = f0[~np.isnan(f0) & (f0 > 60)]   # remove silêncios e NaN

        if len(f0_voiced) > 20:
            f0_delta = np.diff(f0_voiced)
            feats["f0_delta_std"] = round(float(np.std(f0_delta)), 4)
            feats["f0_mean_hz"]   = round(float(np.mean(f0_voiced)), 2)
            feats["f0_n_frames"]  = int(len(f0_voiced))
        else:
            # Poucos frames vozeados → inconclusivo (curto demais ou silêncio)
            feats["f0_delta_std"] = -1.0   # sentinela: dados insuficientes
            feats["f0_mean_hz"]   = 0.0
            feats["f0_n_frames"]  = int(len(f0_voiced)) if len(f0_voiced) > 0 else 0
    except Exception as e:
        print(f"   ⚠️  F0/YIN falhou em {feats['arquivo']}: {e}")
        feats["f0_delta_std"] = -1.0
        feats["f0_mean_hz"]   = 0.0
        feats["f0_n_frames"]  = 0

    # ── Feature 3: MFCC Temporal Variance ────────────────────────────────
    # Mede a dinâmica de articulação temporal dos formantes.
    # TTS tem coarticulação excessivamente regular → variance MFCC baixa.
    # Humano tem variância naturalmente alta (tropeços, ritmo variável).
    try:
        y_for_mfcc = y_harm if "y_harm" in dir() else y
        mfcc       = librosa.feature.mfcc(y=y_for_mfcc, sr=sr, n_mfcc=13)
        mfcc_delta = librosa.feature.delta(mfcc)
        # Média do desvio padrão temporal de cada coeficiente delta
        mfcc_temporal_var = float(np.mean(np.std(mfcc_delta, axis=1)))
        feats["mfcc_temporal_var"] = round(mfcc_temporal_var, 4)
    except Exception as e:
        print(f"   ⚠️  MFCC falhou em {feats['arquivo']}: {e}")
        feats["mfcc_temporal_var"] = 0.0

    return feats


def load_all_samples(base_dir="amostras"):
    """Varre humano/ e maquinas/ extraindo features de todos os WAVs."""
    rows = []
    for categoria, subdir in [("HUMANO", "humano"), ("MAQUINA", "maquinas")]:
        path = os.path.join(base_dir, subdir)
        if not os.path.exists(path):
            print(f"⚠️  Diretório não encontrado: {path}")
            print(f"   Crie a pasta e adicione WAVs de chamadas {categoria}.")
            continue

        files = glob.glob(os.path.join(path, "*.[wW][aA][vV]"))
        print(f"\n🔍 [{categoria}] {len(files)} arquivo(s) em {path}")

        for fpath in files:
            print(f"   ⚙️  {os.path.basename(fpath)}...", end=" ")
            feats = extract_anti_spoof_features(fpath)
            if feats:
                feats["categoria_real"] = categoria
                rows.append(feats)
                print(f"HNR={feats['hnr_proxy_db']:.1f}dB  "
                      f"F0Δσ={feats['f0_delta_std']:.2f}  "
                      f"MFCC_var={feats['mfcc_temporal_var']:.4f}")
            else:
                print("IGNORADO")

    return pd.DataFrame(rows)


# ─────────────────────────────────────────────────────────────────────────────
# ETAPA 2: Scatter Plots — Visualização da Separação entre Classes
# ─────────────────────────────────────────────────────────────────────────────

PALETTE = {"HUMANO": "#E63946", "MAQUINA": "#1D3557"}

def generate_scatter_plots(df, out_dir="relatorios"):
    """Gera 4 scatter plots para visualizar separação das classes."""
    os.makedirs(out_dir, exist_ok=True)

    # Filtra sentinelas de F0 inconclusivo
    df_f0 = df[df["f0_delta_std"] >= 0].copy()

    fig = plt.figure(figsize=(18, 12))
    fig.suptitle("Calibração Forense Anti-Spoofing — Humano vs Máquina",
                 fontsize=16, fontweight="bold", y=1.01)
    gs = gridspec.GridSpec(2, 3, figure=fig, hspace=0.4, wspace=0.35)

    # Plot 1: HNR vs Centroid STD
    ax1 = fig.add_subplot(gs[0, 0])
    sns.scatterplot(data=df, x="centroid_std", y="hnr_proxy_db",
                    hue="categoria_real", palette=PALETTE, alpha=0.85, ax=ax1)
    ax1.set_title("HNR Proxy vs Variância Tonal")
    ax1.set_xlabel("Centroid STD (Variância tonal)")
    ax1.set_ylabel("HNR Proxy (dB) ← TTS alto")
    ax1.axhline(y=15, color="orange", linestyle="--", alpha=0.7, label="limiar sugerido 15dB")
    ax1.legend(fontsize=7)
    ax1.grid(True, alpha=0.3)

    # Plot 2: F0 Jitter vs HNR
    ax2 = fig.add_subplot(gs[0, 1])
    sns.scatterplot(data=df_f0, x="f0_delta_std", y="hnr_proxy_db",
                    hue="categoria_real", palette=PALETTE, alpha=0.85, ax=ax2)
    ax2.set_title("F0 Jitter vs HNR Proxy")
    ax2.set_xlabel("F0 Δ STD (Jitter) ← TTS baixo")
    ax2.set_ylabel("HNR Proxy (dB)")
    ax2.axvline(x=2.5, color="orange", linestyle="--", alpha=0.7, label="limiar sugerido 2.5")
    ax2.legend(fontsize=7)
    ax2.grid(True, alpha=0.3)

    # Plot 3: MFCC Temporal Variance vs F0 Jitter
    ax3 = fig.add_subplot(gs[0, 2])
    sns.scatterplot(data=df_f0, x="f0_delta_std", y="mfcc_temporal_var",
                    hue="categoria_real", palette=PALETTE, alpha=0.85, ax=ax3)
    ax3.set_title("MFCC Variance vs F0 Jitter")
    ax3.set_xlabel("F0 Δ STD (Jitter)")
    ax3.set_ylabel("MFCC Temporal Variance ← TTS baixo")
    ax3.legend(fontsize=7)
    ax3.grid(True, alpha=0.3)

    # Plot 4: MFCC Variance vs HNR (a combinação mais poderosa)
    ax4 = fig.add_subplot(gs[1, 0])
    sns.scatterplot(data=df, x="mfcc_temporal_var", y="hnr_proxy_db",
                    hue="categoria_real", palette=PALETTE, alpha=0.85, ax=ax4)
    ax4.set_title("★ MFCC Variance vs HNR (Combinação Principal)")
    ax4.set_xlabel("MFCC Temporal Variance")
    ax4.set_ylabel("HNR Proxy (dB)")
    ax4.legend(fontsize=7)
    ax4.grid(True, alpha=0.3)

    # Plot 5: Heatmap de distribuição por categoria
    ax5 = fig.add_subplot(gs[1, 1])
    metrics = ["hnr_proxy_db", "f0_delta_std", "mfcc_temporal_var", "centroid_std"]
    metrics_valid = [m for m in metrics if m in df.columns]
    summary = df.groupby("categoria_real")[metrics_valid].median()
    sns.heatmap(summary.T, annot=True, fmt=".2f", cmap="RdYlGn_r", ax=ax5, linewidths=0.5)
    ax5.set_title("Mediana por Categoria")

    # Plot 6: Box plots por feature
    ax6 = fig.add_subplot(gs[1, 2])
    df_melt = df[["categoria_real", "mfcc_temporal_var"]].copy()
    sns.boxplot(data=df_melt, x="categoria_real", y="mfcc_temporal_var",
                palette=PALETTE, ax=ax6)
    ax6.set_title("MFCC Variance — Distribuição")
    ax6.set_xlabel("")
    ax6.set_ylabel("MFCC Temporal Variance")
    ax6.grid(True, alpha=0.3)

    out_path = os.path.join(out_dir, "forensic_calibration.png")
    plt.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"\n✅ Scatter plots salvos em: {out_path}")
    return out_path


# ─────────────────────────────────────────────────────────────────────────────
# ETAPA 3: Grid Search de Thresholds com Restrição < 1% Falso Positivo
# ─────────────────────────────────────────────────────────────────────────────

def search_thresholds(df, fp_constraint=0.01):
    """
    Grid search para encontrar thresholds que:
      - detectam MAX% de máquinas (TTS/URA)
      - com MENOS de fp_constraint% de falso positivo em humanos

    Testa combinações de HNR + MFCC variance + F0 jitter.
    """
    if df.empty:
        print("❌ Sem dados para grid search.")
        return

    hum = df[df["categoria_real"] == "HUMANO"]
    maq = df[df["categoria_real"] == "MAQUINA"]

    if len(hum) == 0 or len(maq) == 0:
        print("❌ Necessário pelo menos 1 amostra de cada classe.")
        return

    print(f"\n{'─'*60}")
    print(f"   GRID SEARCH — Constraint: ≤ {fp_constraint*100:.1f}% Falso Positivo")
    print(f"   Humanos: {len(hum)}  |  Máquinas: {len(maq)}")
    print(f"{'─'*60}")

    # Ranges para busca
    hnr_min    = df["hnr_proxy_db"].quantile(0.30)
    hnr_max    = df["hnr_proxy_db"].quantile(0.90)
    mfcc_min   = df["mfcc_temporal_var"].min()
    mfcc_max   = df["mfcc_temporal_var"].quantile(0.70)

    hnr_range  = np.linspace(hnr_min, hnr_max, 25)
    mfcc_range = np.linspace(mfcc_min, mfcc_max, 25)

    melhor = None
    melhor_taxa = 0.0

    for hnr_t in hnr_range:
        for mfcc_t in mfcc_range:
            # Predição: HNR alto E MFCC var baixo → máquina
            pred_maq = (df["hnr_proxy_db"] >= hnr_t) & (df["mfcc_temporal_var"] <= mfcc_t)

            fp = len(df[(df["categoria_real"] == "HUMANO") & pred_maq]) / len(hum)
            tp = len(df[(df["categoria_real"] == "MAQUINA") & pred_maq]) / len(maq)

            if fp <= fp_constraint and tp > melhor_taxa:
                melhor_taxa = tp
                melhor = {"hnr_threshold": hnr_t, "mfcc_threshold": mfcc_t,
                          "tp_maquina": tp, "fp_humano": fp}

    print("\n🎯 THRESHOLDS ÓTIMOS ENCONTRADOS:")
    if melhor:
        print(f"   HNR Proxy    ≥ {melhor['hnr_threshold']:.2f} dB")
        print(f"   MFCC Var     ≤ {melhor['mfcc_threshold']:.4f}")
        print(f"   ✅ Acerto Máquina : {melhor['tp_maquina']*100:.1f}%")
        print(f"   ✅ Falso Positivo : {melhor['fp_humano']*100:.2f}%")
        print(f"\n   → Copie esses valores para compute_forensic_score() em forensic_analyzer.py")
    else:
        print("   ⚠️  Nenhum threshold limpo encontrado com a constraint atual.")
        print("   → Adicione mais amostras ou relaxe fp_constraint para 0.03")

    # Sumário estatístico por feature
    print(f"\n{'─'*60}")
    print("   MEDIANA DAS FEATURES POR CLASSE:")
    print(f"{'─'*60}")
    features_show = ["hnr_proxy_db", "f0_delta_std", "mfcc_temporal_var",
                     "centroid_std", "rolloff_mean"]
    features_show = [f for f in features_show if f in df.columns]
    summary = df.groupby("categoria_real")[features_show].median().round(4)
    print(summary.to_string())
    print(f"{'─'*60}")

    return melhor


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("  🔬 CALIBRAÇÃO FORENSE ANTI-SPOOFING v2.0")
    print("  Fase 2 do Roadmap: HNR + F0 Jitter + MFCC Variance")
    print("=" * 60)

    # Verifica diretórios
    BASE = "amostras"
    if not os.path.exists(BASE):
        os.makedirs(os.path.join(BASE, "humano"), exist_ok=True)
        os.makedirs(os.path.join(BASE, "maquinas"), exist_ok=True)
        print(f"\n📁 Pastas criadas em '{BASE}/'")
        print("   Adicione WAVs e rode novamente:")
        print("     amostras/humano/   ← chamadas humanas confirmadas")
        print("     amostras/maquinas/ ← URAs/TTS confirmadas")
        sys.exit(0)

    df = load_all_samples(BASE)

    if df.empty:
        print("\n⏳ Nenhum arquivo processado.")
        print("   Adicione WAVs nas pastas amostras/humano/ e amostras/maquinas/")
        sys.exit(0)

    # Salva CSV bruto para análise
    os.makedirs("relatorios", exist_ok=True)
    csv_path = "relatorios/forensic_features.csv"
    df.to_csv(csv_path, index=False)
    print(f"\n💾 Features salvas em: {csv_path}")

    # Grid search
    thresholds = search_thresholds(df)

    # Scatter plots
    generate_scatter_plots(df)

    print("\n" + "=" * 60)
    print("  ✅ Calibração concluída.")
    print("  Próximo passo (Fase 3):")
    print("    Integrar HNR + MFCC + F0 em forensic_analyzer.py")
    print("    com os thresholds revelados acima.")
    print("=" * 60)
