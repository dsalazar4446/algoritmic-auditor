"""
Esquemas de verificación y resultados de validación formal.
"""
from enum import Enum
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field


class Verdict(str, Enum):
    CONFIRMED = "CONFIRMED"
    REFUTED = "REFUTED"
    INCONCLUSIVE = "INCONCLUSIVE"


class VerificationCertificate(BaseModel):
    certificate_id: Optional[str] = None
    case_id: Optional[str] = None
    checker_id: Optional[str] = None
    operation_index: Optional[int] = None
    target_id: str = Field(description="Identificador del objetivo o estructura validada")
    verdict: Verdict = Field(description="Veredicto formal del validador")
    violations: List[str] = Field(default_factory=list, description="Lista de invariantes violados")
    metrics: Dict[str, Any] = Field(default_factory=dict, description="Métricas de estado (factor de carga, altura, etc.)")
    certified_by: str = Field(description="Validador determinista emisor")
    timestamp: str = Field(description="Marca temporal ISO de emisión")


class VerificationResult(BaseModel):
    passed: bool = Field(description="Indica si la verificación fue exitosa")
    message: str = Field(description="Mensaje descriptivo del resultado")
    certificate: Optional[Dict[str, Any]] = Field(default=None, description="Certificado lógico de la verificación")


class VerificationMetrics(BaseModel):
    execution_time: float = Field(description="Tiempo de ejecución en segundos")
    memory_usage: float = Field(description="Uso de memoria aproximado")
    operations_count: int = Field(description="Conteo de operaciones fundamentales ejecutadas")
