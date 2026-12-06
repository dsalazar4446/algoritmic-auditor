"""
Esquema de reporte final de auditoría y hallazgos.

Extended with root cause analysis for hybrid AI-enhanced auditor.
"""
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from agent.schemas.hypothesis import AuditHypothesis
from agent.schemas.formal_spec import Identifier, LLMOutputModel, OutputCode, OutputText
from agent.schemas.run_types import AuditStepRecord, WorkerRecord, OutputLanguage, RunStatus
from agent.schemas.coverage import CoveragePlan, CoverageResult, CaseExecutionRecord, ReproductionRecord
from agent.schemas.audit_narrative import NarrativeResult


class DetectionMatrix(BaseModel):
    true_positives: int = Field(default=0, description="Verdaderos Positivos: mutantes detectados")
    false_positives: int = Field(default=0, description="Falsos Positivos: código sano erróneamente rechazado")
    false_negatives: int = Field(default=0, description="Falsos Negativos: mutantes que pasaron inadvertidos")
    true_negatives: int = Field(default=0, description="Verdaderos Negativos: código sano correctamente aprobado")


class AuditFinding(BaseModel):
    finding_id: Optional[str] = None
    case_id: Optional[str] = None
    checker_id: Optional[str] = None
    violation_type: Optional[str] = None
    operation_index: Optional[int] = None
    occurrences: List[str] = Field(default_factory=list)
    replay: Optional[ReproductionRecord] = None
    mutant_id: Optional[str] = Field(default=None, description="Identificador del mutante evaluado")
    expected_behavior: str = Field(description="Comportamiento formal esperado")
    observed_behavior: str = Field(description="Comportamiento o violaciones observadas")
    classification: str = Field(description="Clasificación en la matriz (VP, FP, FN, VN)")
    counterexample: Optional[Dict[str, Any]] = Field(default=None, description="Datos del contraejemplo")

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for LLM processing."""
        return self.model_dump()


class RootCauseAnalysis(LLMOutputModel):
    """Bounded LLM explanation; general audit report models remain unchanged."""
    finding_id: Identifier = Field(description="Identifier of the finding this analysis belongs to")
    root_cause: OutputText = Field(description="Natural language explanation of the root cause")
    violated_invariant: OutputText = Field(description="Which formal property/invariant was violated")
    counterexample_explanation: OutputText = Field(description="Why this specific input triggers the bug")
    suggested_fix: OutputCode = Field(description="Concrete code change suggestion")
    fix_confidence: float = Field(default=0.5, ge=0.0, le=1.0, description="Confidence in the fix suggestion (0-1)")
    related_patterns: List[Identifier] = Field(default_factory=list, max_length=50, description="Known bug patterns (e.g., 'off-by-one in rotation')")
    prevention_advice: OutputText = Field(description="How to avoid this class of bug in future")


class EnhancedAuditReport(BaseModel):
    """Enhanced audit report with formal spec and root cause analyses."""
    schema_version: str = '2'
    run_id: Optional[str] = None
    output_language: OutputLanguage = 'es'
    status: RunStatus = 'completed'
    steps: List[AuditStepRecord] = Field(default_factory=list)
    workers: List[WorkerRecord] = Field(default_factory=list)
    reason_code: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)
    coverage_plan: Optional[CoveragePlan] = None
    coverage_result: Optional[CoverageResult] = None
    cases: List[CaseExecutionRecord] = Field(default_factory=list)
    reproductions: List[ReproductionRecord] = Field(default_factory=list)
    narrative: NarrativeResult = Field(default_factory=NarrativeResult)
    base_report: 'AuditReport' = Field(description="Original audit report")
    formal_spec: Optional[Any] = Field(default=None, description="Formal specification used (FormalSpec)")
    root_cause_analyses: List[RootCauseAnalysis] = Field(default_factory=list, description="Root cause analyses for findings")


class AuditReport(BaseModel):
    session_id: str = Field(description="Identificador único de la sesión de auditoría")
    algorithm: str = Field(description="Nombre del algoritmo auditado")
    iterations_count: int = Field(description="Número de iteraciones completadas en el ciclo")
    ai_generation_succeeded: bool = False
    ai_proposals: List['AuditHypothesis'] = Field(default_factory=list)
    verification_scope: str = "Validación estructural determinista; las propuestas IA en lenguaje natural no se ejecutan ni certifican."
    total_hypotheses: int = Field(default=0, description="Total de hipótesis formuladas")
    accepted_count: int = Field(default=0, description="Hipótesis confirmadas como válidas")
    refuted_count: int = Field(default=0, description="Hipótesis refutadas con contraejemplo")
    findings: List[AuditFinding] = Field(default_factory=list, description="Lista de hallazgos y anomalías")
    summary: str = Field(description="Resumen ejecutivo del dictamen")
    detection_matrix: DetectionMatrix = Field(default_factory=DetectionMatrix, description="Matriz de detección resultante")


# Resolve forward reference
EnhancedAuditReport.model_rebuild()