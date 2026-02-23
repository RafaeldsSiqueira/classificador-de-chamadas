
import os
import sys
import argparse
from tqdm import tqdm
import time

# Adiciona diretório raiz e src ao path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

from src.classifier_llm import SmartCallClassifier
from src.diarization import SpeakerDiarizer
import limpar_padroes_humanos

# Lista de padrões identificados como HUMANO na auditoria RAG
HUMAN_PATTERNS = [
    "padrao1023", "padrao1082", "padrao1121", "padrao1272", "padrao1276", 
    "padrao129", "padrao1309", "padrao135", "padrao149", "padrao164", 
    "padrao3", "padrao311", "padrao3908", "padrao393", "padrao405", 
    "padrao425", "padrao463", "padrao477", "padrao5", "padrao500", 
    "padrao57", "padrao590", "padrao73", "padrao764", "padrao78", 
    "padrao833", "padrao844", "padrao857", "padrao90", "padrao95"
]

def main():
    parser = argparse.ArgumentParser(description="Limpeza em massa de padrões humanos")
    parser.add_argument("--dry-run", action="store_true", help="Apenas simulação")
    args = parser.parse_args()

    base_dir = "/home/rafael/meu_classificador/Audio de atendimento de padrão conhecido"
    
    print("🚀 Iniciando Limpeza em Massa de Padrões Humanos")
    print(f"Modo: {'DRY-RUN (Simulação)' if args.dry_run else 'REAL (Mover Arquivos)'}")
    print(f"Alvo: {len(HUMAN_PATTERNS)} pastas")
    
    # 1. Inicializa Modelos (Uma única vez)
    print("\n⏳ Carregando modelos IA... (Isso pode levar ~30s)")
    start_time = time.time()
    
    try:
        # Usa Groq como fallback sticky se Gemini falhar
        classifier = SmartCallClassifier(device="cpu", use_groq_first=False) 
        print("✅ Classifier (Whisper + LLM) carregado.")
    except Exception as e:
        print(f"⚠️ Erro ao carregar Classifier: {e}")
        classifier = None
        
    try:
        diarizer = SpeakerDiarizer()
        print("✅ Diarizer (Pyannote) carregado.")
    except Exception as e:
        print(f"❌ Erro crítico ao carregar Diarizer: {e}")
        return

    print(f"⏱️ Modelos carregados em {time.time() - start_time:.1f}s")
    
    # 2. Itera sobre pastas
    processed_count = 0
    
    for pattern in tqdm(HUMAN_PATTERNS, desc="Pastas"):
        folder_path = os.path.join(base_dir, pattern)
        
        if not os.path.exists(folder_path):
            print(f"⚠️ Pasta não encontrada: {folder_path}")
            continue
            
        try:
            limpar_padroes_humanos.process_folder(
                folder_path, 
                dry_run=args.dry_run, 
                classifier=classifier, 
                diarizer=diarizer
            )
            processed_count += 1
        except Exception as e:
            print(f"❌ Erro ao processar {pattern}: {e}")
            
    print(f"\n✨ Processamento concluído: {processed_count}/{len(HUMAN_PATTERNS)} pastas.")

if __name__ == "__main__":
    main()
