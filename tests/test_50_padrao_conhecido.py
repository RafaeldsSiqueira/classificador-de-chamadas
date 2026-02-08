#!/usr/bin/env python3
"""
Teste de validação: ATENDIMENTO DE PADRÃO CONHECIDO (50 arquivos aleatórios)
Pasta: Audio de atendimento de padrão conhecido (já classificada - ground truth)
"""
import sys
import os
import random
from pathlib import Path
import time
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from classifier import CallClassifier

PASTA_ORIGEM = "/home/rafael/meu_classificador/Audio de atendimento de padrão conhecido"
GROUND_TRUTH = "atendimento de padrão conhecido"
N_AMOSTRA = 50


def run_test():
    print("=" * 70)
    print("🧪 VALIDAÇÃO: ATENDIMENTO DE PADRÃO CONHECIDO (50 arquivos aleatórios)")
    print("=" * 70)

    pasta = Path(PASTA_ORIGEM)
    if not pasta.exists():
        print(f"❌ Erro: Diretório não encontrado: {PASTA_ORIGEM}")
        return

    # Lista todos os WAV recursivamente (inclui subpastas padrao114, padrao18, etc.)
    arquivos_wav = list(pasta.rglob("*.WAV")) + list(pasta.rglob("*.wav"))
    arquivos_wav = [str(f) for f in arquivos_wav if f.is_file()]
    total = len(arquivos_wav)

    if total == 0:
        print("❌ Nenhum arquivo .WAV encontrado.")
        return

    if total < N_AMOSTRA:
        print(f"⚠️ Só há {total} arquivos. Usando todos.")
        amostra = arquivos_wav
    else:
        amostra = random.sample(arquivos_wav, N_AMOSTRA)

    print(f"📂 Pasta: {PASTA_ORIGEM}")
    print(f"📊 Total disponível: {total} arquivos")
    print(f"🎲 Amostra: {len(amostra)} arquivos aleatórios")
    print("-" * 70)

    clf = CallClassifier()
    results = []

    for i, arquivo_path in enumerate(amostra, 1):
        arquivo_nome = os.path.basename(arquivo_path)
        subpasta = Path(arquivo_path).parent.name  # ex: padrao114
        print(f"[{i}/{len(amostra)}] {subpasta}/{arquivo_nome}")

        try:
            result = clf.classify(arquivo_path)
            predicted = result["classificacao"].lower()
            is_correct = predicted == GROUND_TRUTH

            if is_correct:
                print(f"   ✅ CORRETO: {predicted}")
                if result.get("padrao_identificado"):
                    print(f"      📝 Padrão: {result['padrao_identificado']}")
            else:
                print(f"   ❌ ERRO: Esperado '{GROUND_TRUTH}', obteve '{predicted}'")
                if result.get("padrao_identificado"):
                    print(f"      📝 Padrão: {result['padrao_identificado']}")

            results.append(
                {
                    "arquivo": arquivo_nome,
                    "subpasta": subpasta,
                    "ground_truth": GROUND_TRUTH,
                    "predicted": predicted,
                    "correct": is_correct,
                    "padrao_identificado": result.get("padrao_identificado", ""),
                    "transcricao": result.get("transcricao", ""),
                    "rms": result.get("rms", 0.0),
                    "duracao": result.get("duracao", 0.0),
                    "beep": result.get("is_beep", False),
                    "detalhes": result.get("detalhes", ""),
                    "requer_auditoria": result.get("requer_auditoria", False),
                    "motivo_auditoria": result.get("motivo_auditoria", ""),
                }
            )

        except Exception as e:
            print(f"   ❌ ERRO: {e}")
            results.append(
                {
                    "arquivo": arquivo_nome,
                    "subpasta": Path(arquivo_path).parent.name,
                    "ground_truth": GROUND_TRUTH,
                    "predicted": "erro",
                    "correct": False,
                    "padrao_identificado": "",
                    "transcricao": "",
                    "rms": 0,
                    "duracao": 0,
                    "beep": False,
                    "detalhes": str(e),
                    "requer_auditoria": False,
                    "motivo_auditoria": "Erro de execução",
                }
            )

    df = pd.DataFrame(results)
    accuracy = df["correct"].mean() * 100

    print("=" * 70)
    print("📊 RESULTADOS FINAIS")
    print("=" * 70)
    print(f"🎯 ACURÁCIA: {accuracy:.2f}%")
    print(f"   ✅ Corretos: {df['correct'].sum()}/{len(amostra)}")
    print(f"   ❌ Erros: {(~df['correct']).sum()}/{len(amostra)}")

    if accuracy < 100:
        print("\n❌ ANÁLISE DOS ERROS:")
        erros = df[~df["correct"]]
        for _, row in erros.iterrows():
            print(f"   {row['subpasta']}/{row['arquivo']} → {row['predicted']}")

    timestamp = time.strftime("%Y%m%d_%H%M%S")
    os.makedirs("relatorios", exist_ok=True)
    report_path = f"relatorios/validacao_padrao_conhecido_50_{timestamp}.csv"
    df.to_csv(report_path, index=False)
    print(f"\n💾 Relatório: {report_path}")
    print("=" * 70)


if __name__ == "__main__":
    run_test()
