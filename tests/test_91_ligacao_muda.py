#!/usr/bin/env python3
"""
Teste de validação APENAS para os 91 arquivos de ligação muda
"""
import sys
sys.path.insert(0, 'src')

from pathlib import Path
from classifier import CallClassifier
import pandas as pd
from datetime import datetime

print("="*70)
print("🧪 VALIDAÇÃO: LIGAÇÃO MUDA (91 arquivos)")
print("="*70)

# Pasta específica
pasta = Path('gravações tratadas para comparativo/thd_-_ligação_muda')
arquivos = sorted(list(pasta.glob('*.WAV')) + list(pasta.glob('*.wav')))

print(f"\n📂 Pasta: {pasta}")
print(f"📊 Total de arquivos: {len(arquivos)}\n")

# Inicializa classificador
clf = CallClassifier()

# Processa cada arquivo
results = []
corretos = 0
erros = 0

for idx, arquivo in enumerate(arquivos, 1):
    print(f"[{idx}/{len(arquivos)}] {arquivo.name}")
    
    result = clf.classify(str(arquivo))
    
    predicted = result['classificacao'].lower()
    ground_truth = 'ligação muda'
    
    is_correct = predicted == ground_truth
    
    if is_correct:
        corretos += 1
        print(f"   ✅ CORRETO: {predicted}")
    else:
        erros += 1
        print(f"   ❌ ERRO: Esperado '{ground_truth}', obteve '{predicted}'")
        print(f"      Transcrição: '{result.get('transcricao', '')}'")
        print(f"      RMS: {result['rms']:.6f}, Duração: {result['duracao']:.1f}s")
    
    results.append({
        'arquivo': arquivo.name,
        'ground_truth': ground_truth,
        'predicted': predicted,
        'correct': is_correct,
        'transcricao': result.get('transcricao', ''),
        'rms': result['rms'],
        'duracao': result['duracao']
    })
    print()

# Salva resultados
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
df = pd.DataFrame(results)
csv_path = f'relatorios/validacao_ligacao_muda_91_{timestamp}.csv'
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
    print("❌ ARQUIVOS COM ERRO:")
    print("-" * 70)
    for _, row in df[df['correct'] == False].iterrows():
        print(f"   {row['arquivo']}: {row['predicted']}")
        print(f"      Trans: '{row['transcricao']}'  RMS: {row['rms']:.4f}")
else:
    print("🎉 PERFEITO! Todos os arquivos classificados corretamente!")

print()
print(f"💾 Relatório salvo: {csv_path}")
print("="*70)
