#!/usr/bin/env python3
"""
Auditoria Rápida de TODOS os Padrões RAG
=========================================
Pega 1 arquivo representativo de cada pasta padrao*, 
roda apenas a análise forense (sem classificador completo),
e gera um relatório mostrando quais padrões contêm voz humana.

Modo rápido: ~30-60s por padrão (vs ~5min do script completo)

Uso:
  python3 scripts/auditoria_rag.py
  python3 scripts/auditoria_rag.py --amostras 3  # 3 arquivos por padrão
"""

import os
import sys
import time
import csv
import argparse
import logging
import random

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.forensic_analyzer import analyze_spectral_features, compute_forensic_score
from src.diarization import SpeakerDiarizer

logging.basicConfig(level=logging.WARNING, format='%(levelname)s: %(message)s')

PATTERNS_DIR = "Audio de atendimento de padrão conhecido"


def get_verdict(score):
    if score >= 0.4:
        return "ROBÔ"
    elif score >= 0.15:
        return "ROBÔ?"
    elif score > -0.15:
        return "INCERTO"
    elif score > -0.3:
        return "HUMANO?"
    else:
        return "HUMANO"


def audit_pattern(folder_path, diarizer, num_samples=1):
    """Audita um padrão pegando N amostras e fazendo análise forense."""
    folder_name = os.path.basename(folder_path)
    
    files = [os.path.join(folder_path, f) for f in os.listdir(folder_path)
             if f.lower().endswith(('.wav', '.mp3'))]
    
    if not files:
        return {"padrao": folder_name, "total_files": 0, "arquivo_amostrado": "",
                "score_medio": 0, "veredicto": "VAZIO", "detalhes": "Nenhum arquivo"}
    
    # Pega amostras (meio da lista para evitar bias)
    samples = random.sample(files, min(num_samples, len(files)))
    
    scores = []
    all_details = []
    speakers_list = []
    overlaps_list = []
    
    for fp in samples:
        try:
            # Spectral
            spectral = analyze_spectral_features(fp)
            
            # Diarização
            diar = diarizer.process_file(fp)
            num_speakers = diar.get("num_speakers", 0)
            overlap_ratio = diar.get("overlap_ratio", 0.0)
            turns = diar.get("turns", 0)
            is_human = diar.get("is_likely_human_dialogue", False)
            
            speakers_list.append(num_speakers)
            overlaps_list.append(overlap_ratio)
            
            # Score (sem transcrição para velocidade)
            score, details = compute_forensic_score(
                overlap_ratio=overlap_ratio, turns=turns,
                spectral=spectral, num_speakers=num_speakers,
                transcricao="", is_likely_human_dialogue=is_human
            )
            scores.append(score)
            all_details.extend(details)
            
        except Exception as e:
            logging.warning(f"Erro em {os.path.basename(fp)}: {e}")
            scores.append(0.0)
    
    avg_score = sum(scores) / len(scores) if scores else 0.0
    avg_speakers = sum(speakers_list) / len(speakers_list) if speakers_list else 0
    avg_overlap = sum(overlaps_list) / len(overlaps_list) if overlaps_list else 0
    
    sample_names = ", ".join([os.path.basename(s) for s in samples])
    
    return {
        "padrao": folder_name,
        "total_files": len(files),
        "arquivo_amostrado": sample_names,
        "amostras": len(samples),
        "score_medio": round(avg_score, 2),
        "veredicto": get_verdict(avg_score),
        "falantes_medio": round(avg_speakers, 1),
        "overlap_medio": round(avg_overlap * 100, 2),
        "detalhes": "; ".join(set(all_details)) if all_details else "N/A"
    }


def main():
    parser = argparse.ArgumentParser(description="Auditoria rápida dos padrões RAG")
    parser.add_argument("--amostras", type=int, default=1, help="Arquivos por padrão (default: 1)")
    args = parser.parse_args()
    
    patterns_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), PATTERNS_DIR)
    
    folders = sorted([
        os.path.join(patterns_path, d) for d in os.listdir(patterns_path)
        if d.startswith("padrao") and os.path.isdir(os.path.join(patterns_path, d))
    ])
    
    print(f"=" * 80)
    print(f"🔬 AUDITORIA RÁPIDA DOS PADRÕES RAG")
    print(f"=" * 80)
    print(f"📂 {len(folders)} padrões encontrados")
    print(f"🎯 Amostras por padrão: {args.amostras}")
    print(f"=" * 80)
    
    # Inicializa diarizador uma vez
    print(f"\n⏳ Carregando diarizador...")
    t0 = time.time()
    diarizer = SpeakerDiarizer()
    diarizer.load_model()
    print(f"✅ Pronto em {time.time() - t0:.1f}s\n")
    
    results = []
    humanos = 0
    robos = 0
    incertos = 0
    
    for i, folder in enumerate(folders, 1):
        nome = os.path.basename(folder)
        t_start = time.time()
        
        result = audit_pattern(folder, diarizer, num_samples=args.amostras)
        elapsed = time.time() - t_start
        
        emoji = "👤" if "HUMANO" in result["veredicto"] else ("🤖" if "ROBÔ" in result["veredicto"] else "❓")
        print(f"  [{i:2d}/{len(folders)}] {emoji} {nome:<15} Score: {result['score_medio']:+5.2f} ({result['veredicto']:<8}) "
              f"Falantes: {result['falantes_medio']:.0f}  Overlap: {result['overlap_medio']:.1f}%  "
              f"Files: {result['total_files']}  ({elapsed:.1f}s)")
        
        if "HUMANO" in result["veredicto"]:
            humanos += 1
        elif "ROBÔ" in result["veredicto"]:
            robos += 1
        else:
            incertos += 1
        
        results.append(result)
    
    # Salva CSV
    report_path = "relatorios/auditoria_rag_padroes.csv"
    os.makedirs("relatorios", exist_ok=True)
    with open(report_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)
    
    # Resumo
    print(f"\n{'=' * 80}")
    print(f"📊 RESUMO DA AUDITORIA")
    print(f"{'=' * 80}")
    print(f"🤖 Robôs confirmados:      {robos}")
    print(f"👤 Humanos detectados:      {humanos}")
    print(f"❓ Incertos:                {incertos}")
    print(f"📊 Total padrões:           {len(folders)}")
    print(f"📄 Relatório salvo em:      {report_path}")
    print(f"{'=' * 80}")
    
    if humanos > 0:
        print(f"\n⚠️  PADRÕES HUMANOS ENCONTRADOS:")
        for r in results:
            if "HUMANO" in r["veredicto"]:
                print(f"   👤 {r['padrao']} (Score: {r['score_medio']:+.2f}, {r['total_files']} arquivos)")
        print(f"\n💡 Para limpar, rode: python3 scripts/limpar_padroes_humanos.py <padrao> --dry-run")


if __name__ == "__main__":
    main()
