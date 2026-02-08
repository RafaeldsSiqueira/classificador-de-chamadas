#!/usr/bin/env python3
"""
Teste de validação para CLIENTE MUDO (20 arquivos)
"""
import sys
sys.path.insert(0, 'src')

from pathlib import Path
from classifier import CallClassifier
import pandas as pd
from datetime import datetime

print("="*70)
print("🧪 VALIDAÇÃO: CLIENTE MUDO (20 arquivos)")
print("="*70)

# Pasta específica
pasta = Path('gravações tratadas para comparativo/thd_-_cliente_mudo')
arquivos = sorted(list(pasta.glob('*.WAV')) + list(pasta.glob('*.wav')))[:20]  # Apenas 20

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
    ground_truth = 'cliente mudo'
    
    is_correct = predicted == ground_truth
    
    if is_correct:
        corretos += 1
        print(f"   ✅ CORRETO: {predicted}")
    else:
        erros += 1
        print(f"   ❌ ERRO: Esperado '{ground_truth}', obteve '{predicted}'")
        print(f"      Transcrição: '{result.get('transcricao', '')}'")
        print(f"      RMS: {result['rms']:.6f}, Duração: {result['duracao']:.1f}s")
        if result.get('is_beep'):
            print(f"      Beep: Detectado")
    
    results.append({
        'arquivo': arquivo.name,
        'ground_truth': ground_truth,
        'predicted': predicted,
        'correct': is_correct,
        'transcricao': result.get('transcricao', ''),
        'rms': result['rms'],
        'duracao': result['duracao'],
        'beep': result.get('is_beep', False)
    })
    print()

# Salva resultados
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
df = pd.DataFrame(results)
csv_path = f'relatorios/validacao_cliente_mudo_20_{timestamp}.csv'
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
    print("❌ ANÁLISE DE ERROS:")
    print("-" * 70)
    
    # Agrupa erros por classificação predita
    erros_df = df[df['correct'] == False]
    confusoes = erros_df.groupby('predicted').size().sort_values(ascending=False)
    
    print("\nConfusões mais frequentes:")
    for pred_class, count in confusoes.items():
        print(f"   cliente mudo → {pred_class}: {count} vezes")
    
    print("\nDetalhes dos erros:")
    for _, row in erros_df.iterrows():
        print(f"\n   {row['arquivo']}:")
        print(f"      Predição: {row['predicted']}")
        print(f"      Trans: '{row['transcricao']}'")
        print(f"      RMS: {row['rms']:.4f}, Duração: {row['duracao']:.1f}s")
        if row['beep']:
            print(f"      Beep: Sim")
else:
    print("🎉 PERFEITO! Todos os arquivos classificados corretamente!")

print()
print(f"💾 Relatório salvo: {csv_path}")
print("="*70)
