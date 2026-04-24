#!/usr/bin/env python3
"""
Validação em lote: Pasta thd_-_cliente_mudo
Objetivo: conferir se a nova lógica CHAMADA NÃO ATENDIDA está correta
e não quebrou CLIENTE MUDO legítimo.
"""
import sys, os
sys.path.insert(0, 'src')

from pathlib import Path
from classifier_llm import SmartCallClassifier
from datetime import datetime
from collections import Counter

PASTA = Path('/home/rafael/gravações_para_analise/gravacoes_stoccopbx2/tmp/thd_-_cliente_mudo')
MAX_ARQUIVOS = 30  # Limita para não demorar demais

arquivos = sorted(list(PASTA.glob('*.WAV')) + list(PASTA.glob('*.wav')))[:MAX_ARQUIVOS]

print("=" * 70)
print(f"🧪 VALIDAÇÃO EM LOTE — {PASTA.name}")
print(f"📊 Processando {len(arquivos)} arquivos de {len(list(PASTA.glob('*.WAV')))} totais")
print("=" * 70)

clf = SmartCallClassifier()
resultados = []
contagem = Counter()

for idx, arq in enumerate(arquivos, 1):
    try:
        r = clf.classify(str(arq))
        classe = r.get('classificacao', 'ERRO')
        rms    = r.get('rms', 0)
        dur    = r.get('duracao', 0)
        beep   = r.get('is_beep', False)
        freq   = r.get('detalhes', '')
        contagem[classe] += 1

        icone = {
            'CHAMADA NÃO ATENDIDA': '📵',
            'CLIENTE MUDO':         '🤫',
            'LIGAÇÃO MUDA':         '🔇',
            'ATENDIMENTO DE MÁQUINA': '🤖',
            'ATENDIMENTO HUMANO':   '👤',
        }.get(classe, '❓')

        print(f"[{idx:02d}/{len(arquivos)}] {arq.name[:45]:<45} {icone} {classe}")
        print(f"         RMS={rms:.5f} | Dur={dur:.1f}s | Beep={'✔' if beep else '✗'}")

        resultados.append({
            'arquivo': arq.name,
            'classificacao': classe,
            'rms': round(rms, 5),
            'duracao': round(dur, 1),
            'beep': beep,
            'detalhes': r.get('detalhes', '')[:80]
        })
    except Exception as e:
        print(f"[{idx:02d}] ERRO em {arq.name}: {e}")
        contagem['ERRO'] += 1

print()
print("=" * 70)
print("📊 RESUMO DE CLASSIFICAÇÕES")
print("=" * 70)
total = len(resultados)
for classe, qtd in sorted(contagem.items(), key=lambda x: -x[1]):
    pct = qtd / total * 100 if total else 0
    print(f"  {classe:<35} {qtd:>3}x  ({pct:.1f}%)")

# Salva CSV
os.makedirs('relatorios', exist_ok=True)
ts = datetime.now().strftime("%Y%m%d_%H%M%S")
csv = f"relatorios/validacao_ringback_{ts}.csv"
import csv as csvlib
with open(csv, 'w', newline='', encoding='utf-8') as f:
    w = csvlib.DictWriter(f, fieldnames=resultados[0].keys())
    w.writeheader()
    w.writerows(resultados)

print(f"\n💾 Relatório salvo: {csv}")
print("=" * 70)
