"""
Esquema de Hipótesis Algorítmicas y Casos Límite.
"""
from enum import Enum
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field


class HypothesisType(str, Enum):
    INVARIANT = "INVARIANT"
    COMPLEXITY = "COMPLEXITY"
    BOUNDARY_CASE = "BOUNDARY_CASE"
    MUTATION_DETECTION = "MUTATION_DETECTION"


class AlgorithmTarget(str, Enum):
    HASH_TABLE = "HASH_TABLE"
    BST = "BST"


class HypothesisStatus(str, Enum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    REFUTED = "REFUTED"
    INCONCLUSIVE = "INCONCLUSIVE"


class AuditHypothesis(BaseModel):
    id: str = Field(description="Identificador único de la hipótesis (ej. HYP-HT-01)")
    target: AlgorithmTarget = Field(description="Algoritmo o estructura objetivo")
    hypothesis_type: HypothesisType = Field(description="Tipo de hipótesis formulada")
    statement: str = Field(description="Enunciado formal en lenguaje natural")
    formal_invariant: str = Field(description="Expresión matemática o lógica del invariante")
    test_strategy: str = Field(description="Estrategia propuesta para falsación o verificación")
    status: HypothesisStatus = Field(default=HypothesisStatus.PENDING, description="Estado de verificación")
    counterexample: Optional[Dict[str, Any]] = Field(default=None, description="Contraejemplo en caso de refutación")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Metadatos adicionales (semilla, iteración)")
