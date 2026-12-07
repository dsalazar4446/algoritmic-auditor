"""
Registro y seguimiento del ciclo de vida de hipótesis algorítmicas (Hypothesis Tracker).
Evita repetir hipótesis ya refutadas y organiza la evidencia acumulada.
"""
from typing import Dict, List, Optional, Any
from agent.schemas.hypothesis import AuditHypothesis, HypothesisStatus


class HypothesisTracker:
    """Gestiona el inventario de hipótesis y su transición de estados."""

    def __init__(self):
        self._hypotheses: Dict[str, AuditHypothesis] = {}

    def register(self, hypothesis: AuditHypothesis) -> None:
        """Registra una nueva hipótesis en estado PENDING."""
        self._hypotheses[hypothesis.id] = hypothesis

    def mark_confirmed(self, hypothesis_id: str, confirmation_note: Optional[str] = None) -> None:
        """Marca una hipótesis como CONFIRMED (invariante preservado)."""
        if hypothesis_id in self._hypotheses:
            hyp = self._hypotheses[hypothesis_id]
            hyp.status = HypothesisStatus.CONFIRMED
            if confirmation_note:
                hyp.metadata["confirmation_note"] = confirmation_note

    def mark_refuted(self, hypothesis_id: str, counterexample: Dict[str, Any]) -> None:
        """Marca una hipótesis como REFUTED al encontrar un contraejemplo válido."""
        if hypothesis_id in self._hypotheses:
            hyp = self._hypotheses[hypothesis_id]
            hyp.status = HypothesisStatus.REFUTED
            hyp.counterexample = counterexample

    def get(self, hypothesis_id: str) -> Optional[AuditHypothesis]:
        """Obtiene una hipótesis por su ID."""
        return self._hypotheses.get(hypothesis_id)

    def get_pending(self) -> List[AuditHypothesis]:
        """Lista todas las hipótesis pendientes de prueba."""
        return [h for h in self._hypotheses.values() if h.status == HypothesisStatus.PENDING]

    def get_confirmed(self) -> List[AuditHypothesis]:
        """Lista todas las hipótesis confirmadas como ciertas."""
        return [h for h in self._hypotheses.values() if h.status == HypothesisStatus.CONFIRMED]

    def get_refuted(self) -> List[AuditHypothesis]:
        """Lista todas las hipótesis refutadas (fallos encontrados)."""
        return [h for h in self._hypotheses.values() if h.status == HypothesisStatus.REFUTED]

    def get_all(self) -> List[AuditHypothesis]:
        """Retorna todas las hipótesis registradas."""
        return list(self._hypotheses.values())

    def to_summary_dict(self) -> Dict[str, int]:
        """Resumen numérico del estado del inventario de hipótesis."""
        return {
            "total": len(self._hypotheses),
            "pending": len(self.get_pending()),
            "confirmed": len(self.get_confirmed()),
            "refuted": len(self.get_refuted())
        }
