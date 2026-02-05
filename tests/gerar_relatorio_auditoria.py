#!/usr/bin/env python3
"""
Gera relatório de auditoria manual organizado por categoria
"""

import pandas as pd
import sys

csv_path = "relatorios/validacao_ground_truth_20260131_235440.csv"

df = pd.read_csv(csv_path)

print("# RELATÓRIO DE AUDITORIA MANUAL - Ligação Muda")
print("\n**Total**: 30 arquivos testados")
print(f"**Corretos**: {df['correct'].sum()} | **Incorretos**: {(~df['correct']).sum()}")
print("\n---\n")

# Separa corretos e incorretos
correct_df = df[df['correct'] == True].sort_values('arquivo')
incorrect_df = df[df['correct'] == False].sort_values('rms', ascending=False)

# CORRETOS
print("## ✅ ARQUIVOS CORRETOS (18)")
print("\n**Ground Truth**: ligação muda")
print("**Predição**: ligação muda")
print("**Transcrição**: (vazia - áudio mudo)")
print()

for idx, row in correct_df.iterrows():
    print(f"### {idx+1}. {row['arquivo']}")
    print(f"- **Caminho**: `{row['caminho_completo']}`")
    print(f"- **RMS**: {row['rms']:.6f}")
    print(f"- **Duração**: {row['duracao']:.1f}s")
    print()

# INCORRETOS
print("\n---\n")
print("## ❌ ARQUIVOS INCORRETOS (12)")
print("\n**Ground Truth**: ligação muda")
print("**Predição**: OUTRA categoria")
print()
print("⚠️ **Ação**: Ouça cada áudio e confirme se realmente é 'ligação muda' ou se tem fala/ruído")
print()

for idx, row in incorrect_df.iterrows():
    predicted = row['predicted']
    trans = row['transcricao']
    
    # Marca suspeitas de alucinação
    suspicious_phrases = ['se inscreva', 'a cidade', 'transcrição e legendas', 'pedro negri']
    is_hallucination = any(p in str(trans).lower() for p in suspicious_phrases)
    
    print(f"### {idx+1}. {row['arquivo']}")
    print(f"- **Caminho**: `{row['caminho_completo']}`")
    print(f"- **Predição do Sistema**: {predicted}")
    print(f"- **Transcrição**: \"{trans}\"")
    print(f"- **RMS**: {row['rms']:.6f}")
    print(f"- **Duração**: {row['duracao']:.1f}s")
    
    if is_hallucination:
        print(f"- **⚠️ Status**: PROVÁVEL ALUCINAÇÃO (frase suspeita + filtros não pegaram)")
    else:
        print(f"- **⚠️ Status**: PROVÁVEL ÁUDIO REAL (RMS alto + fala simples)")
    
    print()
    print("**Avalie**: [ ] É realmente MUDO | [ ] Tem FALA | [ ] É ALUCINAÇÃO")
    print()

print("\n---\n")
print("## 📋 Instruções de Auditoria")
print()
print("1. **Ouça cada arquivo** dos INCORRETOS")
print("2. **Confirme** se é realmente 'ligação muda' ou se há áudio")
print("3. **Se tiver fala clara**: A classificação manual está errada")
print("4. **Se for silêncio/ruído**: O sistema errou (melhorar filtros)")
print("5. **Se for frase repetida suspeita**: Alucinação (ajustar filtros)")

if __name__ == "__main__":
    pass
