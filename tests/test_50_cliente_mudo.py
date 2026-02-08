#!/usr/bin/env python3
"""
Teste de validação para CLIENTE MUDO (50 arquivos)
"""
import sys
sys.path.insert(0, 'src')

from pathlib import Path
from classifier import CallClassifier
import pandas as pd
from datetime import datetime

print("="*70)
print("🧪 VALIDAÇÃO: CLIENTE MUDO (50 arquivos)")
print("="*70)

# Pasta específica
pasta = Path('gravações tratadas para comparativo/thd_-_cliente_mudo')
arquivos = sorted(list(pasta.glob('*.WAV')) + list(pasta.glob('*.wav')))[:50]  # 50 arquivos

print(f"\n📂 Pasta: {pasta}")
print(f"📊 Total de arquivos: {len(arquivos)}\n")

# Inicializa classificador
clf = CallClassifier()

# Processa cada arquivo
results = []
corretos = 0
erros = 0
erros_detalhados = []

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
        erro_info = {
            'arquivo': arquivo.name,
            'predicted': predicted,
            'rms': result['rms'],
            'duracao': result['duracao'],
            'beep': result.get('is_beep', False),
            'transcricao': result.get('transcricao', '')
        }
        erros_detalhados.append(erro_info)
        
        print(f"   ❌ ERRO: Esperado '{ground_truth}', obteve '{predicted}'")
        print(f"      RMS: {result['rms']:.6f}, Duração: {result['duracao']:.1f}s, Beep: {'Sim' if result.get('is_beep') else 'Não'}")
    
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
csv_path = f'relatorios/validacao_cliente_mudo_50_{timestamp}.csv'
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
        print(f"   cliente mudo → {pred_class}: {count} vezes ({count/erros*100:.1f}%)")
    
    print(f"\nPrimeiros 10 erros:")
    for i, erro in enumerate(erros_detalhados[:10], 1):
        print(f"\n   {i}. {erro['arquivo']}:")
        print(f"      Predição: {erro['predicted']}")
        print(f"      RMS: {erro['rms']:.6f}, Duração: {erro['duracao']:.1f}s, Beep: {'Sim' if erro['beep'] else 'Não'}")
else:
    print("🎉 PERFEITO! Todos os arquivos classificados corretamente!")

print()
print(f"💾 Relatório salvo: {csv_path}")
print("="*70)
