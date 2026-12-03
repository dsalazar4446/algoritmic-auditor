"""
Fachada del Evaluador (GEE: Evaluator).
Evalúa estados finales mediante certificadores deterministas (HashValidator / BSTValidator),
contrasta hipótesis y actualiza la memoria y el almacén de evidencias.
"""
from typing import Any, Dict, List, Optional
from agent.tools.validator_tool import ValidatorTool
from agent.memory.working_memory import WorkingMemory
from agent.memory.hypothesis_tracker import HypothesisTracker
from agent.memory.audit_evidence_store import AuditEvidenceStore
from agent.schemas.hypothesis import AuditHypothesis, HypothesisStatus
from agent.schemas.verification import Verdict, VerificationCertificate


class Evaluator:
    """Verifica resultados mediante validadores formales y emite veredictos certificados."""

    def __init__(
        self,
        working_memory: WorkingMemory,
        hypothesis_tracker: HypothesisTracker,
        evidence_store: AuditEvidenceStore
    ):
        self.validator_tool = ValidatorTool()
        self.memory = working_memory
        self.tracker = hypothesis_tracker
        self.evidence_store = evidence_store

    def evaluate_state(
        self,
        target_instance: Any,
        target_type: str,
        hypothesis: AuditHypothesis,
        is_mutant: bool = False,
        mutant_id: Optional[str] = None
    ) -> VerificationCertificate:
        """
        Ejecuta el validador formal, determina si la hipótesis se sostiene
        y emite un VerificationCertificate inmutable.
        """
        cert_dict = self.validator_tool.run(target_instance, target_type)
        is_valid = cert_dict.get("is_valid", False)
        violations = cert_dict.get("violations", [])

        # Actualizar memoria de trabajo y almacén de evidencias
        self.memory.record_certificate(cert_dict)
        self.evidence_store.store_certificate(cert_dict)

        if is_mutant and mutant_id:
            # En un mutante, si el validador detecta violaciones -> detectado correctamente
            detected = not is_valid
            self.evidence_store.record_mutant_evaluation(
                mutant_id=mutant_id,
                is_mutant=True,
                detected_by_validator=detected,
                violations=violations
            )

        # Determinar veredicto sobre la hipótesis
        if is_valid:
            verdict = Verdict.CONFIRMED
            self.tracker.mark_confirmed(hypothesis.id, "Certificado determinista sin violaciones.")
        else:
            verdict = Verdict.REFUTED
            counterexample = {
                "violations": violations,
                "metrics": cert_dict.get("metrics", {})
            }
            self.tracker.mark_refuted(hypothesis.id, counterexample)
            self.evidence_store.store_counterexample(counterexample)

        return VerificationCertificate(
            target_id=target_type,
            verdict=verdict,
            violations=violations,
            metrics=cert_dict.get("metrics", {}),
            certified_by=cert_dict.get("validator", "UnknownValidator"),
            timestamp=cert_dict.get("timestamp", "")
        )
