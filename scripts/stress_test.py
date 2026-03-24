import os
import time
import requests
import concurrent.futures
import random
import argparse

def send_file(file_path, api_url, api_key=None):
    filename = os.path.basename(file_path)
    start_time = time.time()
    headers = {"X-API-Key": api_key} if api_key else {}
    try:
        with open(file_path, "rb") as f:
            response = requests.post(
                f"{api_url}/v1/classify",
                files={"file": (filename, f, "audio/wav")},
                headers=headers
            )
        elapsed = time.time() - start_time
        return response.status_code, elapsed
    except Exception as e:
        return str(e), time.time() - start_time

def stress_test(input_folder, api_url, concurrent_users, total_requests):
    files = [os.path.join(input_folder, f) for f in os.listdir(input_folder) if f.lower().endswith(('.wav', '.mp3'))]
    if not files:
        print("❌ Nenhum arquivo encontrado n a pasta de entrada.")
        return

    print(f"🚀 Iniciando Stress Test com {concurrent_users} usuários simultâneos.")
    print(f"📂 Arquivos disponíveis: {len(files)}")
    print(f"🎯 Total de requisições planejadas: {total_requests}")

    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrent_users) as executor:
        futures = []
        for _ in range(total_requests):
            file_to_send = random.choice(files)
            futures.append(executor.submit(send_file, file_to_send, api_url, args.api_key))

        results = []
        for future in concurrent.futures.as_completed(futures):
            status, time_taken = future.result()
            results.append((status, time_taken))
            print(f"   Status: {status} | Tempo: {time_taken:.2f}s")

    success = [r for r in results if r[0] in (200, 202)]
    avg_time = sum([r[1] for r in results]) / len(results)
    
    print("\n📊 Resultados do Stress Test:")
    print(f"✅ Sucessos: {len(success)}/{total_requests}")
    print(f"❌ Falhas: {total_requests - len(success)}")
    print(f"⏱️ Tempo Médio por Request: {avg_time:.2f}s")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Stress Test para API de Classificação")
    parser.add_argument("--input", required=True, help="Pasta com áudios de teste")
    parser.add_argument("--url", default="http://localhost:8000", help="URL da API")
    parser.add_argument("--api-key", default=None, help="X-API-Key para autenticação (opcional)")
    parser.add_argument("--users", type=int, default=5, help="Simultaneidade")
    parser.add_argument("--requests", type=int, default=20, help="Total de requests")
    
    args = parser.parse_args()
    stress_test(args.input, args.url, args.users, args.requests)
