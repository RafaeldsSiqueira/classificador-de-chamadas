#!/usr/bin/env python3
"""
Teste de validação COMPLETO para CLIENTE MUDO (TODOS os 201 arquivos)
"""
import sys
sys.path.insert(0, 'src')

from pathlib import Path
from classifier import CallClassifier
import pandas as pd
from datetime import datetime

print("="*70)
print("🧪 VALIDAÇÃO COMPLETA: CLIENTE MUDO (201 arquivos)")
print("="*70)

# Pasta específica
pasta = Path('gravações tratadas para comparativo/thd_-_cliente_mudo')
arquivos = sorted(list(pasta.glob('*.WAV')) + list(pasta.glob('*.wav')))

print(f"\n📂 Pasta: {pasta}")
print(f"📊 Total de arquivos: {len(arquivos)}\n")

# Inicializa classificador
clf = CallClassifier()

# Processa cada arquivo
results = []
corretos = 0
erros = 0
erros_por_tipo = {}

for idx, arquivo in enumerate(arquivos, 1):
    print(f"[{idx}/{len(arquivos)}] {arquivo.name}", flush=True)
    
    result = clf.classify(str(arquivo))
    
    predicted = result['classificacao'].lower()
    ground_truth = 'cliente mudo'
    
    is_correct = predicted == ground_truth
    
    if is_correct:
        corretos += 1
        print(f"   ✅ CORRETO: {predicted}")
    else:
        erros += 1
        erros_por_tipo[predicted] = erros_por_tipo.get(predicted, 0) + 1
        print(f"   ❌ ERRO: Esperado '{ground_truth}', obteve '{predicted}'")
    
    results.append({
        'arquivo': arquivo.name,
        'ground_truth': ground_truth,
        'predicted': predicted,
        'correct': is_correct,
        'transcricao': result.get('transcricao', ''),
        'rms': result['rms'],
        'duracao': result['duracao'],
        'beep': result.get('is_beep', False),
        'detalhes': result.get('detalhes', ''),
        'requer_auditoria': result.get('requer_auditoria', False),
        'motivo_auditoria': result.get('motivo_auditoria', '')
    })
    
    # Mostra progresso a cada 20 arquivos
    if idx % 20 == 0:
        acuracia_parcial = (corretos / idx) * 100
        print(f"\n   📊 Progresso: {idx}/{len(arquivos)} - Acurácia: {acuracia_parcial:.1f}%\n")

# Salva resultados
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
df = pd.DataFrame(results)
csv_path = f'relatorios/validacao_cliente_mudo_201_{timestamp}.csv'
df.to_csv(csv_path, index=False)

# Estatísticas
acuracia = (corretos / len(arquivos)) * 100

print()
print("="*70)
print("📊 RESULTADOS FINAIS")
print("="*70)
print(f"\n🎯 ACURÁCIA: {acuracia:.2f}%")
print(f"   ✅ Corretos: {corretos}/{len(arquivos)}")
print(f"   ❌ Erros: {erros}/{len(arquivos)}")
print()

if erros > 0:
    print("❌ DISTRIBUIÇÃO DE ERROS:")
    print("-" * 70)
    for pred_class, count in sorted(erros_por_tipo.items(), key=lambda x: x[1], reverse=True):
        pct = (count / erros) * 100
        print(f"   cliente mudo → {pred_class}: {count} vezes ({pct:.1f}%)")
    
    # Análise detalhada dos erros
    erros_df = df[df['correct'] == False]
    
    print(f"\n📊 ANÁLISE DOS ERROS:")
    print(f"   Erros com RMS < 0.002: {(erros_df['rms'] < 0.002).sum()}")
    print(f"   Erros sem beep: {(erros_df['beep'] == False).sum()}")
    print(f"   Erros com duração < 3s: {(erros_df['duracao'] < 3.0).sum()}")
else:
    print("🎉 PERFEITO! Todos os arquivos classificados corretamente!")

print()
print(f"💾 Relatório salvo: {csv_path}")
print("="*70)
