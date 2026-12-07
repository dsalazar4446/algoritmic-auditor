"""
Ensamblador del contexto operativo del agente auditor.
Combina especificaciones formales, estado del entorno y metas de auditoría.
"""
import sys
from typing import Dict, Any, Optional
from agent.context.algorithm_specs import AlgorithmSpecs
from agent.schemas.hypothesis import AlgorithmTarget


class ContextBuilder:
    """Construye el contexto operacional estructurado para el bucle de auditoría."""

    def __init__(self, target: AlgorithmTarget):
        self.target = target
        self._environment_info = {
            "python_version": sys.version.split()[0],
            "platform": sys.platform,
            "timeout_seconds": 3.0,
            "memory_limit_mb": 128,
            "deterministic_mode": True
        }

    def get_algorithm_specs(self) -> Dict[str, Any]:
        """Obtiene las especificaciones matemáticas del algoritmo seleccionado."""
        if self.target == AlgorithmTarget.HASH_TABLE:
            return AlgorithmSpecs.get_hash_table_specs()
        elif self.target == AlgorithmTarget.BST:
            return AlgorithmSpecs.get_bst_specs()
        else:
            raise ValueError(f"Algoritmo objetivo no soportado: {self.target}")

    def build_context(self, iteration: int = 1, extra_evidence: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Ensambla el contexto completo para la iteración actual."""
        specs = self.get_algorithm_specs()
        context = {
            "target_algorithm": specs["name"],
            "target_type": self.target.value,
            "category": specs["category"],
            "formal_invariants": specs["formal_invariants"],
            "complexity_bounds": specs["complexity_bounds"],
            "critical_edge_cases": specs["critical_edge_cases"],
            "iteration": iteration,
            "environment": self._environment_info,
            "evidence_accumulated": extra_evidence or {}
        }
        return context

    def get_system_role(self) -> str:
        """Devuelve el rol deontológico del agente auditor para el contexto."""
        return (
            "Eres un Agente Auditor Algorítmico Formal y Riguroso. Tu objetivo es "
            "formular hipótesis de falsación, diseñar contraejemplos adversarios y "
            "verificar invariantes matemáticos con certificadores deterministas sin tolerar "
            "alucinaciones ni resultados no comprobados formalmente."
        )
