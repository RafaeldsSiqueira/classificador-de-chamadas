
import os
import shutil
import sys
import argparse
import pandas as pd
from datetime import datetime

# Adiciona src ao path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))
from classifier_llm import SmartCallClassifier

def clean_folder(pattern_folder, quarantine_base_dir, dry_run=False):
    """
    Processa uma pasta de padrão, identificando arquivos humanos vs máquina.
    Usa LLM e Diarização (RAG desativado).
    """
    folder_name = os.path.basename(pattern_folder)
    print(f"\n📂 Processando Pasta: {folder_name}")
    print(f"   Caminho: {pattern_folder}")
    
    # 1. Configura Classificador SEM RAG
    classifier = SmartCallClassifier(model_size="large-v3-turbo")
    # Força desativação do RAG limpando a lista de padrões
    classifier.patterns = [] 
    classifier.vector_store_data = {}
    print("   🚫 RAG Desativado para auditoria imparcial.")
    
    # 2. Lista arquivos recursivamente
    files = []
    for root, dirs, filenames in os.walk(pattern_folder):
        for f in filenames:
            if f.lower().endswith(('.wav', '.mp3', '.ogg', '.m4a')):
                files.append(os.path.join(root, f))
    
    print(f"   Arquivos encontrados: {len(files)}")
    
    results = []
    moved_count = 0
    kept_count = 0
    
    quarantine_dir = os.path.join(quarantine_base_dir, folder_name)
    if not dry_run and not os.path.exists(quarantine_dir):
        os.makedirs(quarantine_dir)

    for i, file_path in enumerate(files):
        print(f"\n   [{i+1}/{len(files)}] Analisando: {os.path.basename(file_path)}")
        res = classifier.classify(file_path)
        
        # Lógica de Decisão
        is_human = False
        reason = ""
        
        # Checa Classificação LLM
        cls_llm = res.get("classificacao_llm", "").upper()
        if "HUMANO" in cls_llm or "ATENDIMENTO HUMANO" in res.get("classificacao", "").upper():
            is_human = True
            reason = f"LLM: {cls_llm}"
        
        # Checa Diarização (Backup)
        elif res.get("num_speakers", 0) >= 2 and res.get("trocas_turno", 0) >= 3:
             is_human = True
             reason = f"Diarização: {res['num_speakers']} falantes, {res['trocas_turno']} turnos"
             
        # Checa Transcrição (Keywords Humanas Fortes)
        elif "eu te amo" in res.get("transcricao", "").lower() or "carente" in res.get("transcricao", "").lower():
             is_human = True
             reason = "Keyword Humana Forte"

        res["is_human"] = is_human
        res["reason"] = reason
        results.append(res)
        
        if is_human:
            print(f"     ❌ HUMANO DETECTADO! ({reason})")
            if not dry_run:
                dest = os.path.join(quarantine_dir, os.path.basename(file_path))
                shutil.move(file_path, dest)
                print(f"     🚚 Movido para quarentena")
            else:
                print(f"     🚚 [Dry Run] Seria movido para quarentena")
            moved_count += 1
        else:
            print(f"     ✅ MÁQUINA/MUDO (Mantido).")
            kept_count += 1
            
    return results, moved_count, kept_count

def main():
    parser = argparse.ArgumentParser(description="Limpa pastas de padrões.")
    parser.add_argument("folders", nargs="+", help="Pastas ou IDs de padrão (ex: padrao983)")
    parser.add_argument("--dry-run", action="store_true", help="Não move arquivos, apenas simula")
    args = parser.parse_args()
    
    base_dir = "/home/rafael/meu_classificador/Audio de atendimento de padrão conhecido"
    quarantine_base = "/home/rafael/meu_classificador/quarentena_humanos"
    
    total_moved = 0
    total_kept = 0
    full_report = []
    
    for item in args.folders:
        # Tenta achar pasta completa ou pelo ID
        target_path = item
        if not os.path.exists(target_path):
             target_path = os.path.join(base_dir, item)
        
        if os.path.exists(target_path) and os.path.isdir(target_path):
            res, m, k = clean_folder(target_path, quarantine_base, args.dry_run)
            full_report.extend(res)
            total_moved += m
            total_kept += k
        else:
            print(f"⚠️ Pasta não encontrada: {item}")

    # Salva relatório CSV
    if full_report:
        df = pd.DataFrame(full_report)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        csv_path = f"relatorios/limpeza_padroes_{timestamp}.csv"
        cols = ['arquivo', 'is_human', 'reason', 'classificacao', 'transcricao', 'num_speakers', 'trocas_turno']
        for c in cols:
            if c not in df.columns: df[c] = ""
        df[cols].to_csv(csv_path, index=False)
        print(f"\n📊 Relatório salvo em: {csv_path}")

    print("\n--- RESUMO FINAL ---")
    print(f"Total Mantidos (Máquina): {total_kept}")
    print(f"Total Quarentena (Humanos): {total_moved}")

if __name__ == "__main__":
    main()
