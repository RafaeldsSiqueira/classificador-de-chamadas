#!/usr/bin/env python3
"""
Teste rápido da função organize_files com nomenclatura melhorada
"""

import os
import tempfile
import shutil
from classifier_llm import SmartCallClassifier

def test_organize_files():
    """Testa a organização de arquivos com diferentes classificações"""
    
    # Cria diretório temporário para teste
    test_dir = tempfile.mkdtemp(prefix="test_organize_")
    print(f"📁 Diretório de teste: {test_dir}")
    
    # Simula resultados com diferentes classificações
    test_results = [
        {
            "arquivo": "test1.wav",
            "classificacao": "ATENDIMENTO DE MÁQUINA",
            "caminho_completo": "/tmp/test1.wav"
        },
        {
            "arquivo": "test2.wav",
            "classificacao": "IA: ATENDIMENTO_MAQUINA",
            "caminho_completo": "/tmp/test2.wav"
        },
        {
            "arquivo": "test3.wav",
            "classificacao": "LIGAÇÃO MUDA",
            "caminho_completo": "/tmp/test3.wav"
        },
        {
            "arquivo": "test4.wav",
            "classificacao": "IA: HUMANO",
            "caminho_completo": "/tmp/test4.wav"
        },
        {
            "arquivo": "test5.wav",
            "classificacao": "cliente mudo",
            "caminho_completo": "/tmp/test5.wav"
        }
    ]
    
    # Cria arquivos temporários vazios para teste
    for res in test_results:
        test_file = os.path.join("/tmp", res["arquivo"])
        with open(test_file, 'w') as f:
            f.write("fake audio content")
    
    # Inicializa classificador
    classifier = SmartCallClassifier()
    
    # Testa organização
    output_dir = os.path.join(test_dir, "organizados")
    print(f"\n🔄 Testando organização...")
    classifier.organize_files(test_results, output_dir)
    
    # Lista estrutura criada
    print(f"\n📂 Estrutura criada:")
    print("=" * 60)
    if os.path.exists(output_dir):
        for root, dirs, files in os.walk(output_dir):
            level = root.replace(output_dir, '').count(os.sep)
            indent = ' ' * 2 * level
            print(f"{indent}{os.path.basename(root)}/")
            subindent = ' ' * 2 * (level + 1)
            for file in files:
                print(f"{subindent}{file}")
    
    # Limpa arquivos temporários
    for res in test_results:
        test_file = os.path.join("/tmp", res["arquivo"])
        if os.path.exists(test_file):
            os.remove(test_file)
    
    print("\n✅ Teste concluído!")
    print(f"💡 Verifique a estrutura em: {output_dir}")

if __name__ == "__main__":
    test_organize_files()




