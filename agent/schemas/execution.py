"""
Esquemas para Entrada y Salida de Ejecución Aislada (Sandbox).
"""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class OperationStep(BaseModel):
    op: str = Field(description="Nombre de la operación: put, get, delete, insert, search, etc.")
    args: List[Any] = Field(default_factory=list, description="Argumentos posicionales de la operación")
    kwargs: Dict[str, Any] = Field(default_factory=dict, description="Argumentos por clave")
    expected_output: Optional[Any] = Field(default=None, description="Salida esperada según el oráculo")


class ExecutionInput(BaseModel):
    target_class: str = Field(description="Ruta o nombre de la clase bajo prueba (ej. algorithms.hash_table.ChainingHashTable)")
    operations: List[OperationStep] = Field(description="Secuencia ordenada de operaciones a ejecutar")
    seed: Optional[int] = Field(default=42, description="Semilla pseudoaleatoria para reproducibilidad")
    timeout_seconds: float = Field(default=3.0, description="Límite de tiempo por subproceso en segundos")
    memory_limit_mb: int = Field(default=128, description="Límite de memoria en MB")


class ExecutionResult(BaseModel):
    success: bool = Field(description="Indica si la secuencia de operaciones completó sin excepciones no controladas")
    results: List[Any] = Field(default_factory=list, description="Valores retornados por cada operación")
    execution_time_ms: float = Field(description="Tiempo total de ejecución en milisegundos")
    memory_used_kb: float = Field(default=0.0, description="Memoria utilizada estimada")
    error: Optional[str] = Field(default=None, description="Detalle del error o timeout si falló")
    traceback: Optional[str] = Field(default=None, description="Traza de la excepción si la hubo")
    final_state_summary: Dict[str, Any] = Field(default_factory=dict, description="Resumen del estado final de la estructura")
