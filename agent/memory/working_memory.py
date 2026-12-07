"""
Memoria de trabajo a corto plazo (Working Memory).
Mantiene el estado volátil de la sesión actual, la iteración en curso
y los resultados inmediatos de ejecución y validación.
"""
from typing import Dict, Any, Optional
import uuid
from agent.schemas.hypothesis import AuditHypothesis
from agent.schemas.execution import ExecutionResult


class WorkingMemory:
    """Gestiona el estado a corto plazo del agente durante un ciclo de auditoría."""

    def __init__(self, target_algorithm: str):
        self.session_id: str = f"AUDIT-SESSION-{uuid.uuid4().hex[:8].upper()}"
        self.target_algorithm: str = target_algorithm
        self.current_iteration: int = 0
        self.active_hypothesis: Optional[AuditHypothesis] = None
        self.last_execution_result: Optional[ExecutionResult] = None
        self.last_certificate: Optional[Dict[str, Any]] = None
        self.scratchpad: Dict[str, Any] = {}

    def next_iteration(self) -> int:
        """Avanza el contador de iteración."""
        self.current_iteration += 1
        return self.current_iteration

    def set_active_hypothesis(self, hypothesis: AuditHypothesis) -> None:
        """Establece la hipótesis bajo evaluación en el ciclo actual."""
        self.active_hypothesis = hypothesis

    def record_execution(self, result: ExecutionResult) -> None:
        """Guarda el resultado de la última ejecución en sandbox."""
        self.last_execution_result = result

    def record_certificate(self, certificate: Dict[str, Any]) -> None:
        """Guarda el certificado más reciente emitido por los validadores."""
        self.last_certificate = certificate

    def get_state_snapshot(self) -> Dict[str, Any]:
        """Retorna una instantánea del estado de la memoria de trabajo."""
        return {
            "session_id": self.session_id,
            "target_algorithm": self.target_algorithm,
            "current_iteration": self.current_iteration,
            "active_hypothesis_id": self.active_hypothesis.id if self.active_hypothesis else None,
            "last_execution_success": self.last_execution_result.success if self.last_execution_result else None,
            "last_certificate_valid": self.last_certificate.get("is_valid") if self.last_certificate else None,
            "scratchpad_keys": list(self.scratchpad.keys())
        }

    def set_hypothesis_pool(self, hypotheses) -> None:
        """Store remaining hypotheses for future iterations."""
        self.scratchpad['hypothesis_pool'] = hypotheses

    def get_hypothesis_pool(self):
        """Retrieve stored hypotheses for future iterations."""
        return self.scratchpad.get('hypothesis_pool', [])

    def reset(self) -> None:
        """Limpia el estado de trabajo para una nueva sesión."""
        self.current_iteration = 0
        self.active_hypothesis = None
        self.last_execution_result = None
        self.last_certificate = None
        self.scratchpad.clear()
