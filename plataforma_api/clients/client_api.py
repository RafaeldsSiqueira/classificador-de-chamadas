import os
import requests
import argparse
import time
from glob import glob

def process_folder(input_folder, api_url, args=None, extensions=[".wav", ".mp3", ".ogg", ".WAV", ".MP3", ".OGG"]):
    print(f"🚀 Iniciando cliente de API...")
    print(f"📂 Pasta alvo: {input_folder}")
    print(f"🔗 Target API: {api_url}")

    files = []
    for ext in extensions:
        files.extend(glob(os.path.join(input_folder, f"*{ext}")))
    
    print(f"📄 Arquivos encontrados: {len(files)}")
    
    total = len(files)
    jobs = []
    failed = 0
    
    # 1. ENVIO (Upload)
    print(f"\n🚀 [Fase 1] Enviando {len(files)} arquivos para processamento...")
    for i, file_path in enumerate(files):
        filename = os.path.basename(file_path)
        print(f"   [{i+1}/{total}] Uploading {filename}...", end=" ", flush=True)
        
        try:
            with open(file_path, "rb") as f:
                response = requests.post(
                    f"{api_url}/v1/classify",
                    files={"file": (filename, f, "audio/wav")}
                )
            
            if response.status_code == 200:
                data = response.json()
                job_id = data.get("job_id")
                jobs.append({
                    "job_id": job_id,
                    "filename": filename,
                    "status": "queued",
                    "result": None
                })
                print(f"✅ Job: {job_id}")
            else:
                print(f"❌ Erro API: {response.status_code}")
                failed += 1
        except Exception as e:
            print(f"❌ Erro Conexão: {e}")
            failed += 1
        
        # Rate limit preventivo
        time.sleep(0.05)

    if not jobs:
        print("❌ Nenhum job enfileirado. Encerrando.")
        return

    # 2. MONITORAMENTO (Polling)
    print(f"\n⏳ [Fase 2] Aguardando processamento da API (Polling)...")
    import sys
    
    completed_jobs = []
    pending_jobs = [j for j in jobs]
    
    while pending_jobs:
        # Verifica status de cada job pendente
        still_pending = []
        print(f"\r   🔄 Processando... Restam {len(pending_jobs)} arquivos.", end="")
        
        for job in pending_jobs:
            try:
                # Consulta status
                res = requests.get(f"{api_url}/v1/jobs/{job['job_id']}")
                if res.status_code == 200:
                    info = res.json()
                    status = info.get("status")
                    
                    if status == "completed":
                        job["result"] = info.get("result")
                        job["status"] = "completed"
                        completed_jobs.append(job)
                    elif status == "failed":
                        job["result"] = {"error": info.get("error")}
                        job["status"] = "failed"
                        completed_jobs.append(job)
                    else:
                        # queued ou processing
                        still_pending.append(job)
                else:
                    # Erro na consulta, tenta depois
                    still_pending.append(job)
            except:
                still_pending.append(job)
        
        pending_jobs = still_pending
        if pending_jobs:
            time.sleep(2) # Espera 2s antes de checar de novo

    print("\n\n✅ Todos os arquivos processados!")

    # 3. RELATÓRIO (CSV Local)
    print(f"\n📝 [Fase 3] Gerando Relatório Local (MÁQUINA DO CLIENTE)...")
    
    # Preparar dados para CSV
    csv_rows = []
    # Header simples
    header = ["arquivo", "classificacao", "transcricao", "metodo", "duracao", "detalhes"]
    
    for job in completed_jobs:
        res = job.get("result", {})
        if not res: res = {}
        
        row = {
            "arquivo": job["filename"],
            "classificacao": res.get("classificacao", "ERRO/FALHA"),
            "transcricao": res.get("transcricao", ""),
            "metodo": res.get("metodo", ""),
            "duracao": res.get("duration", 0),
            "detalhes": res.get("detalhes", "")
        }
        csv_rows.append(row)

    # Salvar CSV usando pandas se tiver, ou csv nativo
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    os.makedirs("relatorios_cliente", exist_ok=True)
    csv_path = f"relatorios_cliente/relatorio_api_{timestamp}.csv"
    
    try:
        import pandas as pd
        df = pd.DataFrame(csv_rows)
        df.to_csv(csv_path, index=False)
        print(f"📊 CSV salvo com sucesso: {os.path.abspath(csv_path)}")
        
        # 3.1 RELATÓRIO JSON (Raw Data)
        json_path = f"relatorios_cliente/relatorio_api_{timestamp}.json"
        import json
        with open(json_path, "w", encoding="utf-8") as f:
            # Salva a lista completa de jobs com todos os detalhes técnicos
            json.dump(completed_jobs, f, indent=2, ensure_ascii=False)
        print(f"📄 JSON salvo com sucesso: {os.path.abspath(json_path)}")
        
        # 4. AI REVIEWER (Opcional)
        if hasattr(args, 'review') and args.review:
            print("\n🤖 [Fase 4] Iniciando AI Reviewer Automático...")
            
            # Tenta localizar o script ai_reviewer.py
            reviewer_script = os.path.join("scripts", "ai_reviewer.py")
            
            if not os.path.exists(reviewer_script):
                current_dir = os.path.dirname(os.path.abspath(__file__))
                reviewer_script = os.path.join(current_dir, "..", "..", "scripts", "ai_reviewer.py")
            
            if os.path.exists(reviewer_script):
                try:
                    import subprocess
                    cmd = ["python3", reviewer_script, csv_path]
                    print(f"   Executando: {' '.join(cmd)}")
                    subprocess.run(cmd, check=True)
                    print("✅ Relatórios de IA gerados com sucesso!")
                except Exception as e:
                    print(f"❌ Erro ao executar AI Reviewer: {e}")
            else:
                print(f"⚠️ Script {reviewer_script} não encontrado. Pulei a revisão.")

    except ImportError:
        import csv
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=header)
            writer.writeheader()
            for r in csv_rows:
                # Filtra chaves extras
                safe_row = {k: r.get(k, "") for k in header}
                writer.writerow(safe_row)
        print(f"📊 CSV salvo (modo nativo): {os.path.abspath(csv_path)}")

    print("\n✅ Fluxo Completo Finalizado.")


def main():
    parser = argparse.ArgumentParser(description="Cliente de Envio para API de Classificação")
    parser.add_argument("--input", required=True, help="Pasta com arquivos de áudio")
    parser.add_argument("--url", default="http://localhost:8000", help="URL da API")
    parser.add_argument("--review", action="store_true", help="Rodar AI Reviewer após conclusão")
    
    args = parser.parse_args()
    process_folder(args.input, args.url, args)

if __name__ == "__main__":
    main()
