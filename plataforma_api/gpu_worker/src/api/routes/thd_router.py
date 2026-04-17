from fastapi import APIRouter, Body, HTTPException
from src.api.schemas import THDResponse
from src.thd.thd_engine import classify_realtime

# Cria o roteador unificado para o escopo do THD
router = APIRouter()

@router.post("/v1/thd", response_model=THDResponse)
def evaluate_thd(raw_bytes: bytes = Body(..., media_type="application/octet-stream")):
    """
    Ponto de Entrada (Ingestion) Síncrono.
    Recebe corpo requisição inteiramente em binário [application/octet-stream].
    A função "def" (sem async) empurra a execução matemática para as threads de CPU do FastAPI.
    """
    
    # Validação do Frame Acústico de 1 segundo (Mínimo de Segurança)
    # Taxa Padrão: 8kHz * 1 canal * 2 bytes por amostra (PCM 16-bit) = 16.000 bytes por segundo
    MINIMO_BYTES = 16000
    
    if not raw_bytes or len(raw_bytes) < MINIMO_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"Payload descartado. Foram recebidos {len(raw_bytes) if raw_bytes else 0} bytes. "
                   f"O motor T.H.D exige no mínimo 1 segundo de áudio ({MINIMO_BYTES} bytes, 8kHz Mono 16-bit)."
        )
    
    # Delegação matemática (Offloading $O(N)$ / Librosa / Scipy Goertzel)
    result_dict = classify_realtime(raw_bytes)
    
    # Valida a saída contra nosso Contrato de Interface (Pydantic V2)
    return THDResponse(**result_dict)
