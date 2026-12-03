"""
Esquema de reporte final de auditoría y hallazgos.
"""
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class DetectionMatrix(BaseModel):
    true_positives: int = Field(default=0, description="Verdaderos Positivos: mutantes detectados")
    false_positives: int = Field(default=0, description="Falsos Positivos: código sano erróneamente rechazado")
    false_negatives: int = Field(default=0, description="Falsos Negativos: mutantes que pasaron inadvertidos")
    true_negatives: int = Field(default=0, description="Verdaderos Negativos: código sano correctamente aprobado")


class AuditFinding(BaseModel):
    mutant_id: Optional[str] = Field(default=None, description="Identificador del mutante evaluado")
    expected_behavior: str = Field(description="Comportamiento formal esperado")
    observed_behavior: str = Field(description="Comportamiento o violaciones observadas")
    classification: str = Field(description="Clasificación en la matriz (VP, FP, FN, VN)")
    counterexample: Optional[Dict[str, Any]] = Field(default=None, description="Datos del contraejemplo")


class AuditReport(BaseModel):
    session_id: str = Field(description="Identificador único de la sesión de auditoría")
    algorithm: str = Field(description="Nombre del algoritmo auditado")
    iterations_count: int = Field(description="Número de iteraciones completadas en el ciclo")
    total_hypotheses: int = Field(default=0, description="Total de hipótesis formuladas")
    accepted_count: int = Field(default=0, description="Hipótesis confirmadas como válidas")
    refuted_count: int = Field(default=0, description="Hipótesis refutadas con contraejemplo")
    findings: List[AuditFinding] = Field(default_factory=list, description="Lista de hallazgos y anomalías")
    summary: str = Field(description="Resumen ejecutivo del dictamen")
    detection_matrix: DetectionMatrix = Field(default_factory=DetectionMatrix, description="Matriz de detección resultante")
