#!/usr/bin/env python3
"""
Teste de Escalação para LLM - Casos Problemáticos
"""
import sys
sys.path.insert(0, 'src')

from pathlib import Path
from classifier import CallClassifier

print("="*70)
print("🧪 TESTE DE ESCALAÇÃO PARA LLM - 8 CASOS PROBLEMÁTICOS")
print("="*70)
print()

# Lista de arquivos problemáticos identificados
casos_problematicos = [
    '1761825841.47174962.WAV',   # erro - "legenda por sônia ruberti"
    '1761825956.47176404.WAV',   # atend máquina - "abertura"
    '1761827288.47193435.WAV',   # atend máquina - "legenda adriana zanotto"
    '1761827505.47198634.WAV',   # atend máquina - "legenda por sônia ruberti"
    '1761828536.47212408.WAV',   # atend máquina - "legenda por sônia ruberti"
    '1761829155.47222738.WAV',   # atend máquina - "legenda por sônia ruberti"
    '1761829232.47223991.WAV',   # atend máquina - "legenda por sônia ruberti"
    '1761829482.47226603.WAV',   # atend máquina - "boa noite."
]

pasta = Path('gravações tratadas para comparativo/thd_-_cliente_mudo')
clf = CallClassifier()

marcados_llm = 0
marcados_auditoria = 0

for idx, arquivo_nome in enumerate(casos_problematicos, 1):
    arquivo_path = pasta / arquivo_nome
    
    if not arquivo_path.exists():
        print(f"[{idx}/8] ❌ Arquivo não encontrado: {arquivo_nome}")
        continue
    
    print(f"[{idx}/8] 📂 {arquivo_nome}")
    result = clf.classify(str(arquivo_path))
    
    print(f"   Classificação: {result['classificacao']}")
    print(f"   Transcrição: {result.get('transcricao', '(vazia)')[:50]}")
    print(f"   RMS: {result['rms']:.5f} | Duração: {result['duracao']:.1f}s | Beep: {result.get('is_beep', False)}")
    
    if result.get('requer_auditoria'):
        motivo = result.get('motivo_auditoria', '')
        if 'LLM' in motivo:
            marcados_llm += 1
            print(f"   🚨 MARCADO PARA LLM: {motivo}")
        else:
            marcados_auditoria += 1
            print(f"   ⚠️  MARCADO PARA AUDITORIA: {motivo}")
    else:
        print(f"   ✅ Não requer auditoria")
    print()

print("="*70)
print("📊 RESUMO")
print("="*70)
print(f"Total de arquivos testados: {len(casos_problematicos)}")
print(f"🚨 Marcados para LLM: {marcados_llm}")
print(f"⚠️  Marcados para Auditoria (não LLM): {marcados_auditoria}")
print(f"✅ Sem flag: {len(casos_problematicos) - marcados_llm - marcados_auditoria}")
print("="*70)
