from fastapi import FastAPI
from src.api.routes.thd_router import router as thd_router
import anyio
from contextlib import asynccontextmanager
import numpy as np
import time

try:
    from src.thd.thd_engine import classify_realtime
except ImportError:
    pass

@asynccontextmanager
async def lifespan(app: FastAPI):
    limiter = anyio.to_thread.current_default_thread_limiter()
    limiter.total_tokens = 4
    
    print("♨️ [MLOps] Iniciando Warm-up da Engine Acústica no Worker (Numba JIT/ONNX)...")
    t0 = time.time()
    try:
        # Gera 2.5s de ruído PCM fictício (impede Early Exit - força Goertzel e espectral)
        noise = np.random.normal(0, 0.1, int(8000 * 2.5))
        dummy_audio = (noise * 32767).astype(np.int16).tobytes()
        
        # Chama síncrono para forçar o JIT Compiler a travar essa thread agora
        if 'classify_realtime' in locals() or 'classify_realtime' in globals():
            classify_realtime(dummy_audio)
            
        print(f"✅ Warm-up concluído de forma invisível em {time.time() - t0:.2f}s. Worker aceitando tráfego sem Cold-Start.")
    except Exception as e:
        print(f"⚠️ Falha branda no Warm-up (Ignorada): {e}")
        
    yield

app = FastAPI(
    title="T.H.D. Motor Engine",
    description="True Human Detection via Acoustic Processing (< 2.5s Ultra-Low Latency)",
    version="2.0-THD-UltraLowLatency",
    lifespan=lifespan
)

# Adicionamos nosso micro-roteador isolado
app.include_router(thd_router)

# Para uso de debug pontual 
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("src.main:app", host="0.0.0.0", port=8000)
