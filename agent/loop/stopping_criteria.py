"""
Criterios formales de parada para el bucle de auditoría algorítmica.
Evita bucles infinitos y garantiza que se alcancen al menos 2 iteraciones
y que las decisiones de parada estén fundamentadas matemáticamente.
"""
from enum import Enum
from typing import Tuple, Optional, List, Dict, Any


class StopReason(str, Enum):
    MIN_ITERATIONS_NOT_MET = "MIN_ITERATIONS_NOT_MET"
    MAX_ITERATIONS_REACHED = "MAX_ITERATIONS_REACHED"
    REFUTATION_CONFIRMED = "REFUTATION_CONFIRMED"
    CONVERGENCE_ACHIEVED = "CONVERGENCE_ACHIEVED"
    TIMEOUT_BUDGET_EXCEEDED = "TIMEOUT_BUDGET_EXCEEDED"
    SAFETY_ABORT = "SAFETY_ABORT"
    COVERAGE_COMPLETE = "COVERAGE_COMPLETE"
    CANDIDATES_EXHAUSTED = "CANDIDATES_EXHAUSTED"


class StoppingCriteria:
    """Evalúa las condiciones formales de terminación del bucle de auditoría."""

    def __init__(
        self,
        min_iterations: int = 2,
        max_iterations: int = 5,
        stop_on_first_refutation: bool = True,
        allow_early_convergence: bool = True
    ):
        self.min_iterations = min_iterations
        self.max_iterations = max_iterations
        self.stop_on_first_refutation = stop_on_first_refutation
        self.allow_early_convergence = allow_early_convergence

    def evaluate(
        self,
        current_iteration: int,
        counterexamples_count: int,
        certificates: List[Dict[str, Any]],
        elapsed_seconds: float = 0.0,
        max_seconds: float = 30.0
    ) -> Tuple[bool, StopReason, str]:
        """
        Determina si el bucle de auditoría debe detenerse.
        Retorna: (debe_parar, razon, mensaje_explicativo).
        """
        # Regla 1: Respetar siempre el mínimo de iteraciones configurado
        if current_iteration < self.min_iterations:
            return False, StopReason.MIN_ITERATIONS_NOT_MET, f"Iteración {current_iteration} < mínimo requerido ({self.min_iterations}). Continuando."

        # Regla 2: Límite de tiempo global de seguridad
        if elapsed_seconds >= max_seconds:
            return True, StopReason.TIMEOUT_BUDGET_EXCEEDED, f"Presupuesto temporal excedido ({elapsed_seconds:.2f}s >= {max_seconds}s)."

        # Regla 3: Refutación confirmada (hallazgo de contraejemplo verificable)
        if self.stop_on_first_refutation and counterexamples_count > 0:
            return True, StopReason.REFUTATION_CONFIRMED, f"Refutación confirmada con {counterexamples_count} contraejemplo(s) certificado(s)."

        # Regla 4: Límite superior de iteraciones alcanzado
        if current_iteration >= self.max_iterations:
            return True, StopReason.MAX_ITERATIONS_REACHED, f"Alcanzado el número máximo de iteraciones ({self.max_iterations})."

        # Regla 5: Convergencia de certificados (todos los invariantes verificados sin violación)
        if self.allow_early_convergence and len(certificates) >= self.min_iterations and all(c.get("is_valid", False) for c in certificates):
            return True, StopReason.CONVERGENCE_ACHIEVED, f"Convergencia lograda: {len(certificates)} certificados válidos consecutivos."

        return False, StopReason.MIN_ITERATIONS_NOT_MET, "Criterios no alcanzados aún. Continuando ciclo."
