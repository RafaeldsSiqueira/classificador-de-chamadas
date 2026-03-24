import os
import shutil
import argparse
import tempfile
import subprocess
import pandas as pd
import numpy as np
import librosa
import traceback
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm
import sys
import logging
# Variáveis Globais para Workers (Multiprocessamento)
worker_classifier = None
worker_diarizer = None

# Adiciona diretório raiz e src ao path para encontrar src.forensic_analyzer
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

# Importa a função de análise refatorada para MP
from src.forensic_analyzer import analyze_file

def move_to_error_quarantine(file_path, error_msg, base_folder):
    """Move um arquivo para uma pasta de quarentena de erros."""
    error_quarantine_dir = os.path.join(os.path.dirname(base_folder), "quarentena_erros", os.path.basename(base_folder))
    os.makedirs(error_quarantine_dir, exist_ok=True)
    
    dest_path = os.path.join(error_quarantine_dir, os.path.basename(file_path))
    try:
        shutil.move(file_path, dest_path)
        print(f"⚠️ Arquivo movido para quarentena de erros: {os.path.basename(file_path)} - Motivo: {error_msg}")
    except Exception as e:
        print(f"❌ Erro ao mover {file_path} para quarentena de erros: {e}")

def init_worker(model_size):
    """Inicializa os modelos dentro de cada processo worker"""
    global worker_classifier, worker_diarizer
    import logging
    import sys
    import os
    
    # Re-adiciona paths para garantir (contexto spawn)
    sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
    sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))
    
    # Silencia logs ruidosos
    logging.getLogger("speechbrain").setLevel(logging.ERROR)
    
    try:
        # Importa localmente para garantir visibilidade no worker
        try:
            from classifier_llm import SmartCallClassifier
            print(f"🔧 Worker PID {os.getpid()} carregando Classificador ({model_size})...")
            worker_classifier = SmartCallClassifier(model_size=model_size, device="cpu", use_groq_first=False)
        except ImportError as e:
            print(f"⚠️ Worker {os.getpid()} sem Classificador: {e}")
            worker_classifier = None
        
        # Inicializa Diarizador
        try:
            from diarization import SpeakerDiarizer
            print(f"🔧 Worker PID {os.getpid()} carregando Diarizador...")
            worker_diarizer = SpeakerDiarizer()
        except ImportError:
            pass
            
    except Exception as e:
        print(f"❌ Erro de init no worker {os.getpid()}: {e}")

def analyze_file_wrapper(file_path):
    """Wrapper para ser chamado pelo ProcessPoolExecutor"""
    global worker_classifier, worker_diarizer
    try:
        # Se por acaso não inicializou (ex: erro no init), tenta recuperar ou roda sem
        if worker_diarizer is None: 
            from diarization import SpeakerDiarizer
            worker_diarizer = SpeakerDiarizer()
            
        return analyze_file(file_path, worker_classifier, worker_diarizer)
    except Exception as e:
        # Retorna estrutura de erro compatível
        return {
            "arquivo": os.path.basename(file_path),
            "nova_classificacao": "ERRO",
            "motivo": f"Crash no worker: {str(e)}",
            "caminho_completo": file_path
        }


def process_csv_or_folder(target_folder=None, target_csv=None, dry_run=False):
    """
    Processa uma pasta de padrões ou uma lista extraída de um CSV de relatório.
    """
    files = []
    
    if target_csv:
        print(f"\n🔍 Analisando lista do arquivo CSV: {target_csv}")
        try:
            df_csv = pd.read_csv(target_csv)
            # Tenta encontrar a coluna com o caminho
            col_path = "caminho_completo" if "caminho_completo" in df_csv.columns else "arquivo"
            
            for path in df_csv[col_path].dropna():
                if os.path.exists(path) and path.lower().endswith(('.wav', '.mp3')):
                    files.append(path)
                    
            folder_basename = "CSV_Upload"
            base_folder = os.path.dirname(files[0]) if files else "/tmp"
        except Exception as e:
            print(f"❌ Erro ao ler CSV: {e}")
            sys.exit(1)
    else:
        print(f"\n🔍 Analisando pasta inteira: {target_folder}")
        files = [os.path.join(target_folder, f) for f in os.listdir(target_folder) 
                 if f.lower().endswith(('.wav', '.mp3'))]
        folder_basename = os.path.basename(target_folder)
        base_folder = target_folder
        
    print(f"Encontrados {len(files)} arquivos válidos para higienização.")
    if not files:
        print("Nenhum arquivo válido encontrado. Encerrando.")
        return
    
    results = []
    quarentena_dir = os.path.join(os.path.dirname(base_folder), "quarentena_humanos", folder_basename)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    os.makedirs("relatorios", exist_ok=True)
    report_path = f"relatorios/limpeza_espectral_{os.path.basename(folder_path)}_{timestamp}.csv"
    
    # Configuração N-1 / 70% Capacity
    import multiprocessing
    cpu_cores = os.cpu_count() or 1
    # Regra do Sistema Principal: 70% da capacidade para evitar travamento
    max_workers = max(1, int(cpu_cores * 0.70))
    
    print(f"🚀 Iniciando Processamento OTIMIZADO (Multiprocessamento Real)")
    print(f"ℹ️  CPUs: {cpu_cores} | Workers Ativos: {max_workers} (Padrão Sistema Principal)")
    
    # Se classifier foi passado externamente (ex: single thread debug), usa ele.
    # Mas aqui vamos focar no MP.
    
    # Usa 'spawn' ou 'fork' dependendo do OS/Libs. 
    # Pyannote/Torch as vezes trava com fork. Vamos tentar safe spawn se der, ou fork com cuidado.
    # Linux Fork é ok se feito antes de carregar muita coisa, mas aqui já carregamos modulos.
    ctx = multiprocessing.get_context('spawn')
    
    from concurrent.futures import ProcessPoolExecutor
    
    # Modelo a ser usado nos workers (Tiny para validação rápida)
    model_size_for_workers = "tiny" 
    
    with ProcessPoolExecutor(max_workers=max_workers, mp_context=ctx, initializer=init_worker, initargs=(model_size_for_workers,)) as executor:
        # Submit tasks
        future_to_file = {executor.submit(analyze_file_wrapper, f): f for f in files}
        
        for future in tqdm(as_completed(future_to_file), total=len(files), desc="Processando (MP)"):
            f = future_to_file[future]
            try:
                res = future.result()
                results.append(res)
                
                # Feedback em Tempo Real
                try:
                    emo = "🤖" if "ROBÔ" in res["nova_classificacao"] else "👤" if "HUMANO" in res["nova_classificacao"] else "❓"
                    print(f"   👉 {emo} {os.path.basename(f)}: {res['nova_classificacao']}")
                except:
                    pass

                if res["nova_classificacao"] == "ERRO":
                   if not dry_run:
                       move_to_error_quarantine(f, res["motivo"], folder_path)
                   continue

                if "HUMANO" in str(res["nova_classificacao"]):
                   if not dry_run:
                       os.makedirs(quarentena_dir, exist_ok=True)
                       try:
                           shutil.move(f, os.path.join(quarentena_dir, os.path.basename(f)))
                       except Exception as e:
                           print(f"Erro ao mover {f}: {e}")

                if len(results) % 10 == 0:
                    pd.DataFrame(results).to_csv(report_path, index=False)
                    
            except Exception as exc:
                print(f'{f} gerou uma exceção: {exc}')

    df = pd.DataFrame(results)
    if not df.empty:
        df.to_csv(report_path, index=False)
    
    print(f"\n✅ Concluído!")
    print(f"📄 Relatório salvo em: {report_path}")
    
    humanos = df[df["nova_classificacao"].str.contains("HUMANO", na=False)].shape[0] if not df.empty else 0
    robos = df[df["nova_classificacao"].str.contains("ROBÔ", na=False)].shape[0] if not df.empty else 0
    
    print(f"📊 Resumo do Descarte:")
    print(f"   👤 Detectados Humanos (Movidos p/ Quarentena): {humanos}")
    print(f"   🤖 Confirmados Robôs (Retidos no Local): {robos}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Limpeza Cirúrgica de Padrões através de CSV ou Pasta")
    parser.add_argument("folder", nargs="?", default=None, help="Pasta do padrão a ser limpo (opcional se usar CSV)")
    parser.add_argument("--target_csv", default=None, help="Caminho do CSV de relatório para limpeza guiada")
    parser.add_argument("--dry-run", action="store_true", help="Simula sem mover os arquivos")
    args = parser.parse_args()
    
    if not args.folder and not args.target_csv:
        print("❌ Informe uma pasta posicional ou a flag --target_csv!")
        sys.exit(1)
        
    target_folder = args.folder
    if target_folder and not os.path.isabs(target_folder) and not os.path.exists(target_folder):
        possible_path = os.path.join("Audio de atendimento de padrão conhecido", target_folder)
        if os.path.exists(possible_path):
            target_folder = possible_path
    
    if target_folder and not os.path.exists(target_folder):
        print(f"❌ Pasta não encontrada: {target_folder}")
        sys.exit(1)
        
    process_csv_or_folder(target_folder=target_folder, target_csv=args.target_csv, dry_run=args.dry_run)
