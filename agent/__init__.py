"""
Paquete principal del Agente de Auditoría Algorítmica (Grupo 2: Búsqueda).
Implementa la arquitectura en 6 pilares: Contexto, Prompts, Loop, Tools, Memoria y Esquemas,
más las fachadas Generador, Ejecutor, Evaluador y el Logger de auditoría.
"""
from agent.generator import Generator
from agent.executor import Executor
from agent.evaluator import Evaluator
from agent.logger import AuditLogger
from agent.loop.audit_loop import AuditLoop
from agent.loop.stopping_criteria import StoppingCriteria, StopReason

__all__ = [
    "Generator",
    "Executor",
    "Evaluator",
    "AuditLogger",
    "AuditLoop",
    "StoppingCriteria",
    "StopReason"
]
