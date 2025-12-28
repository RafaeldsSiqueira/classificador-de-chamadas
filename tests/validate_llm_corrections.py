
import os
from classifier_llm import SmartCallClassifier
from tenacity import  RetryError

def validate_failures_with_llm():
    # Lista dos 7 arquivos que falharam no teste base (LIGAÇÃO MUDA -> MÁQUINA)
    failed_files = [
        "gravações tratadas para comparativo/thd_-_ligação_muda/1761909793.47494721.WAV",
        "gravações tratadas para comparativo/thd_-_ligação_muda/1761944977.47676103.WAV",
        "gravações tratadas para comparativo/thd_-_ligação_muda/1761943603.47669083.WAV",
        "gravações tratadas para comparativo/thd_-_ligação_muda/1761863041.47475918.WAV",
        "gravações tratadas para comparativo/thd_-_ligação_muda/1761947662.47694036.WAV",
        "gravações tratadas para comparativo/thd_-_ligação_muda/1761947260.47691525.WAV",
        "gravações tratadas para comparativo/thd_-_ligação_muda/1761938129.47633051.WAV"
    ]
    
    print(f"Tentando corrigir {len(failed_files)} erros com IA (SmartCallClassifier)...")
    print("-" * 100)
    print(f"{'Arquivo'.ljust(40)} | {'Class. Base'.ljust(25)} | {'Class. com IA'}")
    print("-" * 100)
    
    classifier = SmartCallClassifier()
    
    corrected = 0
    
    for relative_path in failed_files:
        full_path = os.path.abspath(relative_path)
        fname = os.path.basename(full_path)
        
        if not os.path.exists(full_path):
            print(f"Arquivo não encontrado: {full_path}")
            continue
            
        try:
            # O classifier.classify já chama a LLM internamente se configurar
            result = classifier.classify(full_path)
            final_class = result["classificacao"]
            
            # Checa se corrigiu
            # Se virou algo diferente de "ATENDIMENTO DE MÁQUINA", consideramos correção potencial (ex: IA: OUTRO, CLIENTE MUDO, etc)
            is_corrected = final_class != "ATENDIMENTO DE MÁQUINA"
            status = "✅ CORRIGIDO" if is_corrected else "❌ AINDA MÁQUINA"
            
            if is_corrected: corrected += 1
            
            print(f"{fname[:38].ljust(40)} | {'ATENDIMENTO DE MÁQUINA'.ljust(25)} | {final_class} {status}")
            
        except RetryError:
             print(f"{fname.ljust(40)} | {'???'.ljust(25)} | ⚠️ ERRO API (COTA)")
        except Exception as e:
             print(f"{fname.ljust(40)} | {'ERROR'.ljust(25)} | {str(e)}")

    print("-" * 100)
    print(f"Correção IA: {corrected}/{len(failed_files)} ({corrected/len(failed_files):.0%})")

if __name__ == "__main__":
    validate_failures_with_llm()
