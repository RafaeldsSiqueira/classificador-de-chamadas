import asyncio
import aiohttp
import time
import numpy as np
import sys

async def fetch(session, url, payload):
    start = time.perf_counter()
    try:
        async with session.post(url, data=payload, headers={'Content-Type': 'application/octet-stream'}) as response:
            status = response.status
            await response.read()  # Consume response body to free socket
            end = time.perf_counter()
            return status, (end - start) * 1000
    except Exception as e:
        return 500, 0.0

async def main():
    concurrency = 100
    url = "http://localhost:8000/v1/thd"
    
    # Simula um áudio cru de 2.5 Segundos PCM Linear, 16-Bit, 8kHz (40.000 bytes)
    sample_rate = 8000
    duration = 2.5
    samples = int(sample_rate * duration)
    
    # Um ruído não-silencioso gerado randomicamente para bypassar a Camada 1 RMS
    # e forçar cálculo Goertzel/Math/FFT em 100% dos workers nas requests massivas
    np.random.seed(42)
    noise = np.random.normal(0, 0.1, samples)
    audio_int16 = (noise * 32767).astype(np.int16)
    payload = audio_int16.tobytes()

    print("="*60)
    print(f" 🚀 INICIANDO TESTE DE ESTRESSE: THD ENGINE ")
    print(f" Concorrência Alvo: {concurrency} Requests Simultâneos")
    print(f" Payload de Carga: {len(payload)} bytes por request")
    print("="*60)
    
    start_total = time.perf_counter()
    
    # Limitando conexões simultâneas via TCPConnector
    connector = aiohttp.TCPConnector(limit=concurrency)
    async with aiohttp.ClientSession(connector=connector) as session:
        tasks = [fetch(session, url, payload) for _ in range(concurrency)]
        results = await asyncio.gather(*tasks)
        
    end_total = time.perf_counter()
    
    # Processa Estatísticas
    latencies = [lat for status, lat in results if status == 200]
    successes = len(latencies)
    
    print("\n📊 RESULTADO GERAL:")
    print(f" • Total de Requests: {concurrency}")
    print(f" • Sucesso Total (HTTP 200): {successes}/{concurrency} ({(successes/concurrency)*100:.1f}%)")
    print(f" • Wall-Clock Time Agregado : {end_total - start_total:.3f} segundos")
    
    if latencies:
        print("\n📈 LATÊNCIA POR REQUEST (Em processamento paralelo no Uvicorn):")
        print(f" • Mínima: {np.min(latencies):.2f} ms")
        print(f" • Média : {np.mean(latencies):.2f} ms")
        print(f" • P95   : {np.percentile(latencies, 95):.2f} ms  <-- Latência limítrofe p/ 95% das chamadas")
        print(f" • P99   : {np.percentile(latencies, 99):.2f} ms")
        print(f" • Máxima: {np.max(latencies):.2f} ms")
        
        if np.mean(latencies) < 2500:
            print("\n✅ STATUS: APROVADO. A API suportou Theading Massivo sem exceder a métrica da SLA.")
        else:
            print("\n❌ STATUS: REPROVADO. Houve exaustão Thread-pool causando lentidão na esteira.")
    else:
        print("\n⚠️ Todos os requests falharam. Certifique-se de o Docker Server já estar ativo porta 8000.")

if __name__ == "__main__":
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
