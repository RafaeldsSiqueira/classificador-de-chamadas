from pydantic import BaseModel, Field
from typing import Literal

class THDMetricsResponse(BaseModel):
    rms: float
    goertzel_snr: float
    onset_ms: float
    flatness_mean: float
    centroid_std: float
    zcr_std: float

class THDResponse(BaseModel):
    classification: Literal['HUMANO', 'MAQUINA', 'MUDA']
    score: float = Field(..., le=4.0, ge=0.0, description="Robot Score from 0.0 to 4.0")
    confidence: float = Field(..., le=1.0, ge=0.0, description="Confidence percentage [0.0 - 1.0]")
    latency_ms: int = Field(..., description="Tempo total de execução do processamento em milissegundos")
    metrics: THDMetricsResponse
