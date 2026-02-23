#!/usr/bin/env python3
"""
Teste Isolado do Módulo Forense (forensic_analyzer.py)
=====================================================
Executa APENAS a análise forense em todos os arquivos de uma pasta,
sem RAG, sem LLM, sem classificador — somente as camadas forenses:

  1. Espectral (librosa) — rolloff, flatness, centroid
  2. Diarização (pyannote) — falantes, overlap, turnos
  3. Transcrição (whisper) — para keywords
  4. Score Sintético — fusão de todas as camadas

Uso:
  python3 scripts/teste_forense.py --pasta "/caminho/dos/audios"
"""

import os
import sys
import time
import argparse
import logging

# Adiciona raiz ao path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.forensic_analyzer import analyze_spectral_features, compute_forensic_score
from src.diarization import SpeakerDiarizer

# Configura logging
logging.basicConfig(level=logging.WARNING, format='%(levelname)s: %(message)s')

def classify_verdict(score):
    if score >= 0.4:
        return "🤖 ROBÔ (Alta Confiança)"
    elif score >= 0.15:
        return "🤖 ROBÔ (Moderada)"
    elif score > -0.15:
        return "❓ INCERTO"
    elif score > -0.3:
        return "👤 HUMANO (Moderada)"
    else:
        return "👤 HUMANO (Alta Confiança)"


def run_forensic_test(pasta, use_whisper=True):
    """Executa teste forense isolado em todos os WAV da pasta."""
    
    # Busca arquivos
    arquivos = sorted([
        f for f in os.listdir(pasta) 
        if f.lower().endswith(('.wav', '.mp3', '.ogg', '.flac'))
    ])
    
    if not arquivos:
        print(f"❌ Nenhum arquivo de áudio encontrado em: {pasta}")
        return
    
    print(f"=" * 80)
    print(f"🔬 TESTE ISOLADO DO MÓDULO FORENSE")
    print(f"=" * 80)
    print(f"📂 Pasta: {pasta}")
    print(f"📊 Arquivos: {len(arquivos)}")
    print(f"🎤 Whisper: {'Ativado' if use_whisper else 'Desativado'}")
    print(f"=" * 80)
    
    # Inicializa diarizador
    print(f"\n⏳ Carregando modelo de diarização (Community-1)...")
    t0 = time.time()
    diarizer = SpeakerDiarizer()
    diarizer.load_model()
    print(f"✅ Diarizador carregado em {time.time() - t0:.1f}s\n")
    
    # Carrega Whisper se solicitado
    whisper_model = None
    if use_whisper:
        print(f"⏳ Carregando modelo Whisper (large-v3-turbo)...")
        t0 = time.time()
        import faster_whisper
        whisper_model = faster_whisper.WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")
        print(f"✅ Whisper carregado em {time.time() - t0:.1f}s\n")
    
    # Resultados
    results = []
    
    for i, arquivo in enumerate(arquivos, 1):
        filepath = os.path.join(pasta, arquivo)
        print(f"\n{'─' * 80}")
        print(f"[{i}/{len(arquivos)}] 🔍 {arquivo}")
        print(f"{'─' * 80}")
        
        t_start = time.time()
        
        # ── Camada 1: Espectral (librosa) ──
        print(f"  📡 Camada 1: Análise Espectral...")
        spectral = analyze_spectral_features(filepath)
        if spectral:
            print(f"      Rolloff Médio:   {spectral['rolloff_mean']:.0f} Hz")
            print(f"      Rolloff STD:     {spectral['rolloff_std']:.0f}")
            print(f"      Flatness Média:  {spectral['flatness_mean']:.4f}")
            print(f"      Centroid Média:  {spectral['centroid_mean']:.0f} Hz")
            print(f"      Centroid STD:    {spectral['centroid_std']:.0f}")
            print(f"      Duração:         {spectral['duration']:.2f}s")
        else:
            print(f"      ⚠️ Análise espectral falhou")
        
        # ── Camada 2: Diarização (pyannote) ──
        print(f"  🗣️  Camada 2: Diarização...")
        diar_result = diarizer.process_file(filepath)
        num_speakers = diar_result.get("num_speakers", 0)
        overlap_ratio = diar_result.get("overlap_ratio", 0.0)
        turns = diar_result.get("turns", 0)
        is_likely_human = diar_result.get("is_likely_human_dialogue", False)
        diar_error = diar_result.get("error", None)
        
        if diar_error:
            print(f"      ⚠️ {diar_error}")
        else:
            print(f"      Falantes:        {num_speakers}")
            print(f"      Overlap:         {overlap_ratio:.2%}")
            print(f"      Turnos:          {turns}")
            print(f"      Diálogo Humano:  {'✅ SIM' if is_likely_human else '❌ NÃO'}")
        
        # ── Camada 3: Transcrição (whisper) ──
        transcricao = ""
        if whisper_model:
            print(f"  📝 Camada 3: Transcrição...")
            try:
                segments, info = whisper_model.transcribe(filepath, beam_size=1, language="pt")
                transcricao = " ".join([s.text.strip() for s in segments])
                print(f"      Texto: \"{transcricao[:120]}{'...' if len(transcricao) > 120 else ''}\"")
            except Exception as e:
                print(f"      ⚠️ Erro na transcrição: {e}")
        
        # ── Camada 4: Score Sintético (Fusão) ──
        print(f"  ⚖️  Camada 4: Score Sintético...")
        score, details = compute_forensic_score(
            overlap_ratio=overlap_ratio,
            turns=turns,
            spectral=spectral,
            num_speakers=num_speakers,
            transcricao=transcricao,
            is_likely_human_dialogue=is_likely_human
        )
        
        elapsed = time.time() - t_start
        verdict = classify_verdict(score)
        
        print(f"\n  ╔══════════════════════════════════════╗")
        print(f"  ║  SCORE: {score:+.2f}  →  {verdict}")
        print(f"  ╚══════════════════════════════════════╝")
        if details:
            for d in details:
                print(f"      • {d}")
        print(f"  ⏱️  Tempo: {elapsed:.1f}s")
        
        results.append({
            "arquivo": arquivo,
            "score": score,
            "verdict": verdict,
            "details": details,
            "num_speakers": num_speakers,
            "overlap": overlap_ratio,
            "turns": turns,
            "is_human": is_likely_human,
            "transcricao": transcricao[:80],
            "elapsed": elapsed,
        })
    
    # ── Resumo Final ──
    print(f"\n\n{'=' * 80}")
    print(f"📊 RESUMO FINAL — ANÁLISE FORENSE ISOLADA")
    print(f"{'=' * 80}")
    print(f"{'Arquivo':<45} {'Score':>6} {'Veredicto':<30}")
    print(f"{'─' * 45} {'─' * 6} {'─' * 30}")
    
    for r in results:
        nome = r['arquivo'][:44]
        print(f"{nome:<45} {r['score']:+5.2f}  {r['verdict']}")
    
    print(f"\n{'─' * 80}")
    robos = sum(1 for r in results if r['score'] >= 0.15)
    humanos = sum(1 for r in results if r['score'] <= -0.15)
    incertos = len(results) - robos - humanos
    print(f"🤖 Robôs: {robos}  |  👤 Humanos: {humanos}  |  ❓ Incertos: {incertos}")
    print(f"📊 Total: {len(results)} arquivos")
    print(f"{'=' * 80}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Teste Isolado do Módulo Forense")
    parser.add_argument("--pasta", required=True, help="Pasta com os arquivos de áudio")
    parser.add_argument("--sem-whisper", action="store_true", help="Desativa transcrição Whisper (mais rápido)")
    args = parser.parse_args()
    
    if not os.path.isdir(args.pasta):
        print(f"❌ Pasta não encontrada: {args.pasta}")
        sys.exit(1)
    
    run_forensic_test(args.pasta, use_whisper=not args.sem_whisper)
