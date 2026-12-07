"""
Almacén de evidencias deterministas y contraejemplos (Audit Evidence Store).
Mantiene registros inmutables de certificados y clasifica hallazgos para la matriz de detección.
"""
from typing import Dict, Any, List, Optional
from agent.schemas.audit_report import DetectionMatrix


class AuditEvidenceStore:
    """Almacena certificados de validación, contraejemplos y calcula métricas de detección."""

    def __init__(self):
        self._certificates: List[Dict[str, Any]] = []
        self._counterexamples: List[Dict[str, Any]] = []
        self._mutant_evaluations: List[Dict[str, Any]] = []

    def store_certificate(self, certificate: Dict[str, Any]) -> None:
        """Almacena un certificado emitido por HashValidator o BSTValidator."""
        self._certificates.append(certificate)

    def store_counterexample(self, counterexample: Dict[str, Any]) -> None:
        """Almacena una secuencia adversaria que produjo una violación."""
        self._counterexamples.append(counterexample)

    def record_mutant_evaluation(
        self,
        mutant_id: str,
        is_mutant: bool,
        detected_by_validator: bool,
        violations: List[str]
    ) -> None:
        """
        Registra la evaluación de un mutante o caso sano para la matriz de confusión:
        - is_mutant = True, detected = True  -> Verdadero Positivo (VP)
        - is_mutant = False, detected = True -> Falso Positivo (FP)
        - is_mutant = True, detected = False -> Falso Negativo (FN)
        - is_mutant = False, detected = False-> Verdadero Negativo (VN)
        """
        if is_mutant and detected_by_validator:
            classification = "VP"
        elif not is_mutant and detected_by_validator:
            classification = "FP"
        elif is_mutant and not detected_by_validator:
            classification = "FN"
        else:
            classification = "VN"

        self._mutant_evaluations.append({
            "mutant_id": mutant_id,
            "is_mutant": is_mutant,
            "detected": detected_by_validator,
            "classification": classification,
            "violations": violations
        })

    def get_detection_matrix(self) -> DetectionMatrix:
        """Calcula la matriz de confusión a partir de las evaluaciones acumuladas."""
        matrix = DetectionMatrix(
            true_positives=sum(1 for e in self._mutant_evaluations if e["classification"] == "VP"),
            false_positives=sum(1 for e in self._mutant_evaluations if e["classification"] == "FP"),
            false_negatives=sum(1 for e in self._mutant_evaluations if e["classification"] == "FN"),
            true_negatives=sum(1 for e in self._mutant_evaluations if e["classification"] == "VN")
        )
        return matrix

    def get_all_certificates(self) -> List[Dict[str, Any]]:
        """Retorna todos los certificados registrados."""
        return list(self._certificates)

    def get_all_counterexamples(self) -> List[Dict[str, Any]]:
        """Retorna todos los contraejemplos documentados."""
        return list(self._counterexamples)

    def get_evaluations(self) -> List[Dict[str, Any]]:
        """Retorna todas las evaluaciones de mutantes."""
        return list(self._mutant_evaluations)
