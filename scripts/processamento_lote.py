#!/usr/bin/env python3
import os
import sys
import pandas as pd
import time
from datetime import datetime
import signal
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing



# Adiciona src ao path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))
from classifier_llm import SmartCallClassifier

# Global variable for worker processes
classifier = None

def init_worker(model_size, api_key=None):
    """Inicializa o classificador apenas uma vez por processo worker"""
    global classifier
    print(f"🔧 Worker PID {os.getpid()} inicializando classificador (API Key: {'Sim' if api_key else 'Não'})...")
    try:
        # Silencia logs do worker para não poluir
        import logging
        logging.getLogger("speechbrain").setLevel(logging.ERROR)
        
        # Passa a API Key para o worker ter acesso ao LLM
        # ATENÇÃO: use_groq_first=True define Groq como padrão para classificação (Speed/Reliability)
        classifier = SmartCallClassifier(model_size=model_size, api_key=api_key, use_groq_first=True)
    except Exception as e:
        print(f"❌ Erro ao inicializar worker {os.getpid()}: {e}")

def process_file_wrapper(file_path):
    """Função wrapper executada pelo worker"""
    global classifier
    if classifier is None:
        return {
            "arquivo": os.path.basename(file_path),
            "classificacao": "ERRO_INIT",
            "detalhes": "Classificador não inicializado no worker",
            "arquivo_full_path": file_path
        }
    
    t0 = datetime.now()
    try:
        res = classifier.classify(file_path)
        res['arquivo_full_path'] = file_path
    except Exception as e:
        res = {
            "arquivo": os.path.basename(file_path),
            "classificacao": "ERRO",
            "detalhes": str(e),
            "arquivo_full_path": file_path
        }
    
    res['elapsed_seconds'] = (datetime.now() - t0).total_seconds()
    return res

def main():
    # Detecta CPU Count (Usa os.cpu_count que é mais robusto, fallback 1)
    cpu_cores = os.cpu_count() or 1
    
    # Limite seguro recomendado (Safe Cap) para evitar OOM (Out of Memory)
    safe_limit = max(1, int(cpu_cores * 0.70))
    default_workers = safe_limit

    print(f"🖥️  System Resource Check: CPU={cpu_cores} Cores")
    print(f"🛡️  Safe Worker Limit: {safe_limit} (70% Capacity Rule)")
    
    # --- LÓGICA DE ESCOLHA INTERATIVA (OPCIONAL/DEBUG) ---
    # Descomente abaixo se quiser perguntar ao usuário a cada execução
    # print(f"Quantos workers deseja usar? [Padrão recomendado: {safe_limit}]")
    # try:
    #     user_input = input(f"Digite o número (1-{cpu_cores}): ").strip()
    #     if user_input:
    #         chosen = int(user_input)
    #         if 1 <= chosen <= cpu_cores:
    #             default_workers = chosen
    #             print(f"🔧 Usando {default_workers} workers conforme solicitado.")
    #         else:
    #             print(f"⚠️ Valor inválido. Usando padrão seguro: {default_workers}")
    # except:
    #     pass
    # -----------------------------------------------------

    print(f"🚀 Initializing with {default_workers} workers...")

    parser = argparse.ArgumentParser(description="Processamento Paralelo de Áudios (High Performance)")
    parser.add_argument("--pasta", default="/home/rafael/meu_classificador/amostras/gravações", help="Pasta com os áudios")
    parser.add_argument("--resume", type=str, help="Arquivo CSV para continuar o processamento")
    parser.add_argument("--workers", type=int, default=default_workers, help=f"Número de processos paralelos (Padrão: {default_workers} de {cpu_cores} CPUs)")
    parser.add_argument("--organize", action="store_true", help="Organizar arquivos em pastas separadas por classificação")
    parser.add_argument("--api_key", help="Chave API Gemini (opcional, busca no .env)", default=None)
    parser.add_argument("--force_cpu", action="store_true", help="Força uso de CPU (Contexto 'fork') - Mais rápido no boot")
    args = parser.parse_args()

    input_dir = args.pasta
    
    # Configuração de saída e Resume
    processed_files = set()
    results = []
    
    if args.resume:
        output_file = args.resume
        print(f"🔄 Modo Resume: Continuando de {output_file}")
        try:
            df_existing = pd.read_csv(output_file)
            if 'arquivo_full_path' in df_existing.columns:
                processed_files = set(df_existing['arquivo_full_path'].dropna().tolist())
            else:
                # Fallback: Tenta usar nome do arquivo se full path não existir (menos preciso)
                print("⚠️ Aviso: Coluna 'arquivo_full_path' ausente. Usando 'arquivo' para deduplicação.")
                existing_names = set(df_existing['arquivo'].tolist())
                # Precisamos mapear nomes para paths depois? Vamos confiar no nome por enquanto.
                # Para ser seguro, vamos re-escanear e reconstruir processed_files baseados no nome
                pass 
            
            print(f"   Já processados: {len(processed_files)} arquivos")
            results = df_existing.to_dict('records')
        except Exception as e:
            print(f"❌ Erro ao ler arquivo de resume: {e}")
            return
    else:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = f"relatorios/resultado_lote_{timestamp}.csv"
        print(f"🆕 Novo processamento. Saída: {output_file}")

    # Encontrar arquivos
    print(f"📂 Buscando arquivos em: {input_dir}")
    all_files = []
    for root, dirs, files in os.walk(input_dir):
        for f in files:
            if f.lower().endswith(('.wav', '.mp3', '.ogg', '.m4a')):
                full_path = os.path.join(root, f)
                all_files.append(full_path)
    
    # Filtrar já processados
    # Se resume for baseado em nome, ajusta aqui
    files_to_process = []
    skipped_count = 0
    
    for f in all_files:
        if f in processed_files:
            skipped_count += 1
        else:
            files_to_process.append(f)
            
    print(f"📊 Total encontrados: {len(all_files)}")
    print(f"⏭️  Pulados (já processados): {skipped_count}")
    print(f"▶️  A processar: {len(files_to_process)}")
    print(f"🚀 Workers Paralelos: {args.workers} (CPUs Disponíveis: {cpu_cores})")
    
    if not files_to_process:
        print("✅ Todos os arquivos já foram processados!")
        return

    # Função de salvamento
    def save_results():
        if not results:
            return
        df = pd.DataFrame(results)
        cols_order = ['arquivo', 'classificacao', 'detalhes', 'transcricao', 'num_speakers', 'trocas_turno', 'duracao', 'rms', 'arquivo_full_path', 'elapsed_seconds']
        cols = [c for c in cols_order if c in df.columns] + [c for c in df.columns if c not in cols_order]
        df[cols].to_csv(output_file, index=False)
        print(f"💾 Checkpoint salvo: {len(results)} registros")

    # Execução Paralela
    print("\n🔥 Iniciando Pool de Processos...")
    start_time_all = datetime.now()
    
    try:
        # Otimização de Startup: Fork vs Spawn
        # Fork é muito mais rápido no Linux, mas pode ser perigoso se bibliotecas (como CUDA/Torch) já estiverem inicializadas no pai.
        context_name = 'spawn' # Padrão seguro
        if args.force_cpu or os.uname().sysname == 'Linux': # Linux geralmente aguenta fork se for CPU-only
             # Tenta fork para boot rápido, mas se tiver GPU, melhor spawn
             import torch
             if not torch.cuda.is_available():
                 context_name = 'fork'
                 print("⚡ Modo CPU Puro detectado: Usando contexto 'fork' para inicialização ultrarrápida.")
        
        print(f"⚙️  Multiprocessing Context: {context_name}")
        mp_context = multiprocessing.get_context(context_name)
        
        # Passa API Key para workers
        init_args = ("large-v3-turbo", args.api_key)
        
        with ProcessPoolExecutor(max_workers=args.workers, mp_context=mp_context, initializer=init_worker, initargs=init_args) as executor:
            future_to_file = {executor.submit(process_file_wrapper, f): f for f in files_to_process}
            
            completed_count = 0
            for future in as_completed(future_to_file):
                f_path = future_to_file[future]
                try:
                    res = future.result()
                    results.append(res)
                    completed_count += 1
                    
                    # Log de progresso
                    filename = os.path.basename(f_path)
                    print(f"   [{completed_count}/{len(files_to_process)}] ✅ {filename} ({res.get('elapsed_seconds', 0):.1f}s) -> {res.get('classificacao','N/A')}")
                    
                except Exception as exc:
                    print(f"❌ Exceção ao processar {f_path}: {exc}")
                
                # Salva a cada 5
                if completed_count % 5 == 0:
                    save_results()

    except KeyboardInterrupt:
        print("\n🛑 Interrupção manual (Ctrl+C). Encerrando workers...")
        # Executor fecha automaticamente no exit do with block, mas vai esperar tarefas pendentes.
        # Não temos como cancelar fácil futures rodando.
        pass
    finally:
        save_results()
        total_time = (datetime.now() - start_time_all).total_seconds()
        print(f"\nExemplo Concluído! Tempo total: {total_time:.1f}s")
        if completed_count > 0:
            print(f"⚡ Média: {total_time/completed_count:.2f}s/arquivo (com paralelismo {args.workers}x)")
        
        # Gerar Relatórios Finais Automaticamente (Excel + IA Review)
        print("\n📊 Gerando Relatórios Finais...")
        
        # 1. Excel
        xlsx_path = None
        try:
            from generate_report import generate_report
            xlsx_path = generate_report(output_file)
            print(f"✅ Arquivo Excel gerado: {xlsx_path}")
        except Exception as e:
            print(f"⚠️ Erro ao gerar Excel: {e}")

        # 2. AI Executive Reviewer (Automático)
        try:
            from ai_reviewer import run_audit
            print("🧠 Iniciando revisão automática via IA...")
            review_path = run_audit(output_file)
            if review_path:
                print(f"✅ Relatório Executivo IA gerado: {review_path}")
        except Exception as e:
            print(f"⚠️ Erro ao gerar AI Review: {e}")

        # Organizar Arquivos (Se solicitado)
        if args.organize:
            print(f"\n📂 Organizando arquivos conforme solicitado...")
            output_dir = os.path.dirname(output_file)
            base_organized_dir = os.path.join(output_dir, f"arquivos_classificados_{timestamp}")
            
            try:
                import shutil
                if not os.path.exists(base_organized_dir):
                    os.makedirs(base_organized_dir)
                
                count_org = 0
                for row in results:
                    f_path = row.get('arquivo_full_path') or row.get('caminho_completo')
                    cat = row.get('classificacao', 'ERRO')
                    
                    if f_path and os.path.exists(f_path):
                        # Normaliza pasta
                        folder_name = cat.strip()
                        for char in ["/", "\\", ":", "*", "?", "\"", "<", ">", "|"]:
                            folder_name = folder_name.replace(char, "_")
                        
                        target_dir = os.path.join(base_organized_dir, folder_name)
                        if not os.path.exists(target_dir):
                            os.makedirs(target_dir)
                            
                        try:
                            shutil.copy2(f_path, os.path.join(target_dir, os.path.basename(f_path)))
                            count_org += 1
                        except Exception as e:
                            print(f"   ⚠️ Falha ao copiar {os.path.basename(f_path)}: {e}")
                
                print(f"✅ {count_org} arquivos organizados em: {base_organized_dir}")
                
                # Copia relatórios para dentro também
                try:
                    shutil.copy2(output_file, os.path.join(base_organized_dir, os.path.basename(output_file)))
                    if xlsx_path and os.path.exists(xlsx_path):
                        shutil.copy2(xlsx_path, os.path.join(base_organized_dir, os.path.basename(xlsx_path)))
                    
                    # Copia todos os relatórios Markdown gerados (Técnico, QA, etc)
                    import glob
                    md_reports = glob.glob(os.path.join(output_dir, f"REVIEW_IA_*{timestamp}*.md"))
                    for md_path in md_reports:
                        shutil.copy2(md_path, os.path.join(base_organized_dir, os.path.basename(md_path)))
                        
                except Exception as e:
                    print(f"⚠️ Erro ao copiar relatórios: {e}")
                    
            except Exception as e:
                print(f"❌ Erro fatal na organização: {e}")


if __name__ == "__main__":
    main()
