#!/usr/bin/env python3
"""
Auditoria de Alucinações: Analisa padrões suspeitos nas transcrições

Compara:
- Arquivos classificados CORRETAMENTE (sem transcrição)
- Arquivos INCORRETOS (com transcrições suspeitas)

Detecta possíveis alucinações do Whisper.
"""

import pandas as pd
from collections import Counter
import sys

def analyze_hallucinations(csv_path):
    """Analisa padrões de alucinação em transcrições"""
    
    df = pd.read_csv(csv_path)
    
    print("="*70)
    print("🔍 AUDITORIA DE ALUCINAÇÕES - LIGAÇÃO MUDA")
    print("="*70)
    print()
    
    # Separa corretos vs incorretos
    correct = df[df['correct'] == True].copy()
    incorrect = df[df['correct'] == False].copy()
    
    print(f"✅ Classificações CORRETAS: {len(correct)}")
    print(f"❌ Classificações INCORRETAS: {len(incorrect)}")
    print()
    
    # Análise dos CORRETOS
    print("="*70)
    print("✅ ARQUIVOS CORRETOS (Verdadeiramente mudos)")
    print("="*70)
    print()
    
    print(f"Total: {len(correct)} arquivos")
    print()
    
    if len(correct) > 0:
        print("Características:")
        print(f"   RMS Médio: {correct['rms'].mean():.6f}")
        print(f"   RMS Máximo: {correct['rms'].max():.6f}")
        print(f"   Duração Média: {correct['duracao'].mean():.2f}s")
        print()
        
        print("Exemplos:")
        for idx, row in correct.head(5).iterrows():
            print(f"   {row['arquivo']}")
            print(f"      RMS: {row['rms']:.6f} | Duração: {row['duracao']:.1f}s")
            print(f"      Transcrição: '{row['transcricao']}'")
            print()
    
    # Análise dos INCORRETOS
    print("="*70)
    print("❌ ARQUIVOS INCORRETOS (Classificados como mudo mas têm transcrição)")
    print("="*70)
    print()
    
    print(f"Total: {len(incorrect)} arquivos")
    print()
    
    if len(incorrect) > 0:
        print("Características:")
        print(f"   RMS Médio: {incorrect['rms'].mean():.6f}")
        print(f"   RMS Mínimo: {incorrect['rms'].min():.6f}")
        print(f"   RMS Máximo: {incorrect['rms'].max():.6f}")
        print(f"   Duração Média: {incorrect['duracao'].mean():.2f}s")
        print()
        
        # ANÁLISE DE PADRÕES SUSPEITOS
        print("="*70)
        print("🚨 PADRÕES SUSPEITOS DE ALUCINAÇÃO")
        print("="*70)
        print()
        
        # Conta frases repetidas
        transcriptions = incorrect['transcricao'].tolist()
        transcription_counts = Counter(transcriptions)
        
        print("📊 Transcrições Mais Frequentes:")
        print()
        
        for transcription, count in transcription_counts.most_common(10):
            if count > 1:  # Só mostra repetições
                percentage = count / len(incorrect) * 100
                print(f"   \"{transcription}\"")
                print(f"      Ocorrências: {count}/{len(incorrect)} ({percentage:.1f}%)")
                print(f"      🚩 SUSPEITA: {'ALTA' if count >= 5 else 'MÉDIA' if count >= 3 else 'BAIXA'}")
                print()
        
        # Análise de palavras-chave suspeitas
        print("="*70)
        print("🔎 PALAVRAS-CHAVE SUSPEITAS")
        print("="*70)
        print()
        
        suspicious_keywords = [
            "se inscreva no canal",
            "a cidade no brasil",
            "transcrição e legendas",
            "pedro negri",
            "obrigado por assistir",
            "tchau, tchau"
        ]
        
        for keyword in suspicious_keywords:
            count = sum(1 for t in transcriptions if keyword in str(t).lower())
            if count > 0:
                percentage = count / len(incorrect) * 100
                print(f"   \"{keyword}\"")
                print(f"      Ocorrências: {count}/{len(incorrect)} ({percentage:.1f}%)")
                print()
        
        # Comparação RMS: Corretos vs Incorretos
        print("="*70)
        print("📊 COMPARAÇÃO RMS: Corretos vs Incorretos")
        print("="*70)
        print()
        
        if len(correct) > 0:
            print(f"✅ Corretos:   RMS médio = {correct['rms'].mean():.6f}")
            print(f"❌ Incorretos: RMS médio = {incorrect['rms'].mean():.6f}")
            print()
            
            if incorrect['rms'].mean() > 0.01:
                print("⚠️  CONCLUSÃO: Incorretos têm RMS ALTO demais para serem mudos!")
                print("   Hipóteses:")
                print("   1. 🎤 Áudio tem FALA REAL (classificação manual errada)")
                print("   2. 📻 Áudio tem ruído/música de fundo")
                print("   3. 🤖 Whisper está alucinando (improvável com RMS alto)")
            else:
                print("✅ CONCLUSÃO: RMS baixo - possível alucinação do Whisper")
        
        # Exemplos detalhados
        print()
        print("="*70)
        print("📋 EXEMPLOS DETALHADOS (Primeiros 10 incorretos)")
        print("="*70)
        print()
        
        for idx, row in incorrect.head(10).iterrows():
            predicted = row['predicted']
            print(f"Arquivo: {row['arquivo']}")
            print(f"   Ground Truth: ligação muda")
            print(f"   Predição: {predicted}")
            print(f"   RMS: {row['rms']:.6f}")
            print(f"   Duração: {row['duracao']:.1f}s")
            print(f"   Transcrição: \"{row['transcricao']}\"")
            
            # Analisa se é provável alucinação
            rms = row['rms']
            trans = str(row['transcricao']).lower()
            
            is_hallucination = False
            reason = []
            
            # Critérios de alucinação
            if rms < 0.02:
                is_hallucination = True
                reason.append("RMS muito baixo")
            
            if any(kw in trans for kw in ['se inscreva', 'a cidade', 'transcrição e legendas']):
                is_hallucination = True
                reason.append("Frase suspeita repetida")
            
            if is_hallucination:
                print(f"   🚨 PROVÁVEL ALUCINAÇÃO: {', '.join(reason)}")
            else:
                print(f"   🎤 PROVÁVEL ÁUDIO REAL (RMS alto = {rms:.6f})")
            
            print()
    
    # RECOMENDAÇÕES
    print("="*70)
    print("💡 RECOMENDAÇÕES")
    print("="*70)
    print()
    
    # Conta alucinações prováveis
    if len(incorrect) > 0:
        hallucination_count = sum(1 for _, row in incorrect.iterrows() 
                                   if row['rms'] < 0.02 or 
                                   any(kw in str(row['transcricao']).lower() 
                                       for kw in ['se inscreva', 'a cidade', 'transcrição e legendas']))
        
        real_audio_count = len(incorrect) - hallucination_count
        
        print(f"🤖 Prováveis ALUCINAÇÕES: {hallucination_count}/{len(incorrect)}")
        print(f"🎤 Provável ÁUDIO REAL: {real_audio_count}/{len(incorrect)}")
        print()
        
        if hallucination_count > len(incorrect) * 0.5:
            print("⚠️  AÇÃO NECESSÁRIA:")
            print("   1. Atualizar lista de alucinações em classifier.py")
            print("   2. Adicionar filtros para frases repetidas")
            print("   3. Aumentar threshold de RMS para descartar alucinações")
        
        if real_audio_count > len(incorrect) * 0.3:
            print()
            print("⚠️  AÇÃO NECESSÁRIA:")
            print("   1. Revisar classificação manual de 'ligação muda'")
            print("   2. Esses arquivos TÊM FALA - precisam ser reclassificados")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        csv_path = sys.argv[1]
    else:
        # Usa o mais recente
        import glob
        files = glob.glob("relatorios/validacao_ground_truth_*.csv")
        if files:
            csv_path = max(files, key=lambda x: x)
        else:
            print("❌ Nenhum arquivo de validação encontrado!")
            sys.exit(1)
    
    print(f"📂 Analisando: {csv_path}")
    print()
    
    analyze_hallucinations(csv_path)
