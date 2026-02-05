#!/usr/bin/env python3
"""
Teste de Validação Final v3.1
==============================
Testa todas as melhorias implementadas incluindo proteção de voicemail.
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from classifier import CallClassifier

# Arquivos de teste
ARQUIVOS_TESTE = {
    # Alucinações (devem ser MUDO)
    "alucinacao_texto_repetido": [
        "/home/rafael/meu_classificador/amostras/gravações/1761938830.47639171.WAV",  # "e aí e aí e aí"
        "/home/rafael/meu_classificador/amostras/gravações/1761835450.47261512.WAV",  # "e aí e aí e aí"
    ],
    # Voicemail (deve ser MÁQUINA, não mudo!)
    "voicemail_protegido": [
        "/home/rafael/meu_classificador/relatorios/arquivos_organizados/atendimento_humano/1761822468.47131255.WAV",
    ],
}

def test_all(classifier):
    """Testa todos os filtros"""
    print("\n" + "="*70)
    print("TESTE FINAL v3.1 - Voicemail Protection")
    print("="*70)
    
    total = 0
    corretos = 0
    
    # Teste 1: Texto repetido (deve ser ligação muda)
    print("\n📍 Teste 1: Filtro de Texto Repetido")
    print("-"*50)
    for f in ARQUIVOS_TESTE["alucinacao_texto_repetido"]:
        if not os.path.exists(f):
            print(f"   ⚠️  Arquivo não encontrado: {os.path.basename(f)}")
            continue
        
        total += 1
        result = classifier.classify(f)
        classificacao = result['classificacao'].lower()
        transcricao = result.get('transcricao', '')
        
        is_mudo = "mudo" in classificacao or "muda" in classificacao
        
        status = "✅" if is_mudo else "❌"
        print(f"   {status} {os.path.basename(f)}")
        print(f"      Classificação: {result['classificacao']}")
        print(f"      Transcrição: '{transcricao[:40]}'" if transcricao else "      Transcrição: [vazia - filtrada]")
        print(f"      Esperado: ligação muda")
        
        if is_mudo:
            corretos += 1
    
    # Teste 2: Voicemail protegido (deve ser MÁQUINA, não mudo!)
    print("\n📍 Teste 2: Voicemail Protegido")
    print("-"*50)
    for f in ARQUIVOS_TESTE["voicemail_protegido"]:
        if not os.path.exists(f):
            print(f"   ⚠️  Arquivo não encontrado: {os.path.basename(f)}")
            continue
        
        total += 1
        result = classifier.classify(f)
        classificacao = result['classificacao'].lower()
        transcricao = result.get('transcricao', '')
        rms = result.get('rms', 0)
        
        # Deve ser máquina ou padrão conhecido (não mudo!)
        is_maquina = "maquina" in classificacao or "máquina" in classificacao or "padrão conhecido" in classificacao
        
        status = "✅" if is_maquina else "❌"
        print(f"   {status} {os.path.basename(f)}")
        print(f"      Classificação: {result['classificacao']}")
        print(f"      RMS: {rms:.5f}")
        print(f"      Transcrição: '{transcricao[:60]}...'" if len(transcricao) > 60 else f"      Transcrição: '{transcricao}'")
        print(f"      Esperado: atendimento de maquina (voicemail)")
        
        if is_maquina:
            corretos += 1
    
    print(f"\n📊 Resultado: {corretos}/{total} corretos")
    
    # Teste 3: Padrões de operadora
    print("\n📍 Teste 3: Padrões de Operadora/Voicemail Expandidos")
    print("-"*50)
    from padroes_operadoras import detectar_padrao_operadora
    
    test_voicemail = [
        ("sua chamada está sendo encaminhada para a caixa postal", "voicemail"),
        ("deixe seu recado após o sinal", "voicemail"),
        ("grave seu recado", "voicemail"),
        ("a caixa postal está cheia", "voicemail"),
        ("seus créditos terminaram", "bloqueio_restricao"),
    ]
    
    for texto, tipo_esperado in test_voicemail:
        tipo, _ = detectar_padrao_operadora(texto)
        is_correct = tipo == tipo_esperado
        status = "✅" if is_correct else "❌"
        print(f"   {status} '{texto[:40]}...' → {tipo} (esperado: {tipo_esperado})")
        if is_correct:
            corretos += 1
        total += 1
    
    return corretos, total

if __name__ == "__main__":
    print("🧪 Teste Final v3.1 - Voicemail Protection")
    print("Carregando classificador...")
    
    classifier = CallClassifier(model_size="medium")
    
    corretos, total = test_all(classifier)
    
    print("\n" + "="*70)
    print("RESUMO FINAL")
    print("="*70)
    print(f"Total: {corretos}/{total} ({100*corretos/total:.0f}%)")
    
    if corretos == total:
        print("\n🎉 Todos os testes passaram!")
    else:
        print("\n⚠️  Alguns testes precisam de revisão")
