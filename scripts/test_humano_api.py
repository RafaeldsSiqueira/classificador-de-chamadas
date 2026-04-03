import os
import glob
import time
import requests

API_URL_CLASSIFY = "http://127.0.0.1:8000/v1/classify"
API_URL_STATUS = "http://127.0.0.1:8000/v1/jobs"
PASTA = "/home/rafael/gravações_para_analise/teste_humano"
API_KEY = "cct-api-bc777078e8eb1e43704a6a2000ac44cf"

def main():
    arquivos = sorted(glob.glob(os.path.join(PASTA, "*.WAV")) +
                      glob.glob(os.path.join(PASTA, "*.wav")))
                      
    if not arquivos:
        print(f"❌ Nenhum arquivo encontrado em {PASTA}")
        return

    print(f"\n========================================================")
    print(f"  TESTE DE CARGA REAL VIA API (WORKERS/REDIS)")
    print(f"  Total de Arquivos: {len(arquivos)}")
    print(f"========================================================\n")

    resultados = []
    sucessos = 0
    t0 = time.time()
    headers = {"X-API-Key": API_KEY}

    for i, file_path in enumerate(arquivos, 1):
        nome = os.path.basename(file_path)
        print(f"[{i:02d}/{len(arquivos)}] 📤 Enviando {nome}...")
        
        try:
            with open(file_path, 'rb') as f:
                files = {'file': (nome, f, 'audio/wav')}
                data = {'batch_name': 'Teste_Humano_Live'}
                response = requests.post(API_URL_CLASSIFY, files=files, data=data, headers=headers, timeout=60)
            
            if response.status_code == 202:
                resp_data = response.json()
                job_id = resp_data.get("job_id")
                
                print(f"   ⏳ Na fila (Job: {job_id[:8]}...). Aguardando o worker no Docker/Minikube...")
                
                # Polling
                while True:
                    time.sleep(2)
                    st_resp = requests.get(f"{API_URL_STATUS}/{job_id}", headers=headers)
                    if st_resp.status_code == 200:
                        st_data = st_resp.json()
                        if st_data.get("status") == "completed":
                            result = st_data.get("result", {})
                            classe = result.get("classificacao") or result.get("classificacao_final", "N/A")
                            is_humano = "humano" in str(classe).lower()
                            
                            status_icon = "✅" if is_humano else "❌"
                            if is_humano: sucessos += 1
                            
                            print(f"   {status_icon} Concluído: {classe}")
                            print(f"      Descoberto por: {result.get('metodo', 'N/A')}")
                            
                            trans = result.get('transcricao', '') or result.get('transcricao_formatada', '')
                            print(f"      Transcrição: '{trans[:60]}...'" if len(trans) > 60 else f"      Transcrição: '{trans}'")
                            
                            resultados.append({"arquivo": nome, "classificacao": classe, "is_humano": is_humano, "trans": trans})
                            break
                        elif st_data.get("status") == "failed":
                            print(f"   ❌ ERRO NO WORKER: {st_data.get('error')}")
                            resultados.append({"arquivo": nome, "is_humano": False, "trans": ""})
                            break
                    else:
                        print(f"   ❌ Falha ao consultar status: {st_resp.status_code}")
                        break
            else:
                print(f"   ❌ Erro HTTP {response.status_code}: {response.text}")
        except Exception as e:
            print(f"   ❌ Exceção na requisição: {e}")
            
    print("\n--------------------------------------------------------")
    print(f"📊 RESULTADO DA API REAL (WORKER): {sucessos}/{len(arquivos)} Humanos classificados corretamente.")
    print(f"⏱️ Tempo total: {time.time() - t0:.1f}s")
    
    if len(arquivos) - sucessos > 0:
        print("\n⚠️ FALSOS POSITIVOS (Classificações incorretas da API):")
        for res in resultados:
            if not res['is_humano']:
                print(f" - {res['arquivo']} → {res.get('classificacao')} (Trasc: '{res.get('trans')}')")

if __name__ == "__main__":
    main()
