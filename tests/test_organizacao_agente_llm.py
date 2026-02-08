#!/usr/bin/env python3
"""
Teste da nova organização de arquivos quando o agente LLM é usado
"""

import os
import random
from classifier_llm import SmartCallClassifier

def test_organizacao_agente():
    """Testa se os arquivos classificados pelo agente LLM vão para pasta correta"""
    
    print("=" * 70)
    print("🧪 TESTE: Organização de Arquivos - Agente LLM")
    print("=" * 70)
    print()
    
    # Inicializa classificador
    print("🔄 Inicializando classificador...")
    classifier = SmartCallClassifier(model_size="small")
    print()
    
    # Pega alguns arquivos para testar
    base_dir = "/home/rafael/meu_classificador/amostras/gravações"
    all_files = []
    for root, dirs, files in os.walk(base_dir):
        for f in files:
            if f.lower().endswith(('.wav', '.WAV')):
                all_files.append(os.path.join(root, f))
    
    if len(all_files) == 0:
        print("❌ Nenhum arquivo encontrado!")
        return
    
    # Seleciona 10 arquivos aleatórios
    sample_files = random.sample(all_files, min(10, len(all_files)))
    
    print(f"📁 Testando com {len(sample_files)} arquivos")
    print("=" * 70)
    print()
    
    results = []
    
    for i, file_path in enumerate(sample_files, 1):
        file_name = os.path.basename(file_path)
        print(f"[{i}/{len(sample_files)}] {file_name[:50]}")
        
        try:
            result = classifier.classify(file_path)
            results.append(result)
            
            classificacao = result.get("classificacao", "")
            detalhes = result.get("detalhes", "")
            
            # Verifica se foi classificado pelo agente LLM
            is_llm = classificacao.startswith("IA:") or "IA Raw" in detalhes
            
            if is_llm:
                print(f"   🤖 Classificado pelo Agente LLM: {classificacao}")
            else:
                print(f"   📋 Classificado por regras: {classificacao}")
            
        except Exception as e:
            print(f"   ❌ Erro: {e}")
        
        print()
    
    # Testa organização
    print("=" * 70)
    print("📂 Testando organização de arquivos...")
    print("=" * 70)
    
    output_dir = "/tmp/test_organizacao_agente"
    if os.path.exists(output_dir):
        import shutil
        shutil.rmtree(output_dir)
    
    classifier.organize_files(results, output_dir)
    
    # Verifica estrutura criada
    print()
    print("=" * 70)
    print("📁 Estrutura de Pastas Criada:")
    print("=" * 70)
    
    if os.path.exists(output_dir):
        for root, dirs, files in os.walk(output_dir):
            level = root.replace(output_dir, '').count(os.sep)
            indent = ' ' * 2 * level
            print(f"{indent}{os.path.basename(root)}/")
            subindent = ' ' * 2 * (level + 1)
            for file in files[:5]:  # Mostra apenas primeiros 5 arquivos
                print(f"{subindent}{file}")
            if len(files) > 5:
                print(f"{subindent}... e mais {len(files) - 5} arquivos")
    
    # Verifica se pasta do agente foi criada
    agente_dir = os.path.join(output_dir, "CLASSIFICADOS_PELO_AGENTE_LLM")
    if os.path.exists(agente_dir):
        print()
        print("✅ Pasta do Agente LLM criada corretamente!")
        print(f"   📁 {agente_dir}")
        subdirs = [d for d in os.listdir(agente_dir) if os.path.isdir(os.path.join(agente_dir, d))]
        print(f"   📊 Subpastas: {len(subdirs)}")
        for subdir in subdirs[:5]:
            print(f"      - {subdir}")
    else:
        print()
        print("⚠️  Pasta do Agente LLM não foi criada (nenhum arquivo foi classificado pelo LLM)")
    
    print()
    print("=" * 70)
    print("✅ Teste concluído!")
    print(f"📁 Arquivos de teste em: {output_dir}")
    print("=" * 70)

if __name__ == "__main__":
    test_organizacao_agente()




