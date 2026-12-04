"""
Esquema de reporte final de auditoría y hallazgos.

Extended with root cause analysis for hybrid AI-enhanced auditor.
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

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for LLM processing."""
        return self.model_dump()


class RootCauseAnalysis(BaseModel):
    """Root cause analysis for a single audit finding."""
    finding_id: str = Field(description="Identifier of the finding this analysis belongs to")
    root_cause: str = Field(description="Natural language explanation of the root cause")
    violated_invariant: str = Field(description="Which formal property/invariant was violated")
    counterexample_explanation: str = Field(description="Why this specific input triggers the bug")
    suggested_fix: str = Field(description="Concrete code change suggestion")
    fix_confidence: float = Field(default=0.5, ge=0.0, le=1.0, description="Confidence in the fix suggestion (0-1)")
    related_patterns: List[str] = Field(default_factory=list, description="Known bug patterns (e.g., 'off-by-one in rotation')")
    prevention_advice: str = Field(description="How to avoid this class of bug in future")


class EnhancedAuditReport(BaseModel):
    """Enhanced audit report with formal spec and root cause analyses."""
    base_report: 'AuditReport' = Field(description="Original audit report")
    formal_spec: Optional[Any] = Field(default=None, description="Formal specification used (FormalSpec)")
    root_cause_analyses: List[RootCauseAnalysis] = Field(default_factory=list, description="Root cause analyses for findings")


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


# Resolve forward reference
EnhancedAuditReport.model_rebuild()