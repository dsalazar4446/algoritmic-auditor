"""
Clase base abstracta para herramientas del agente auditor.
Define el contrato de invocación segura, validación de parámetros y manejo de excepciones.
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from pydantic import BaseModel


class BaseTool(ABC):
    """Interfaz estándar para herramientas invocables por el agente."""

    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description

    @abstractmethod
    def run(self, **kwargs) -> Dict[str, Any]:
        """Ejecuta la herramienta con los parámetros provistos."""
        pass

    def safe_run(self, **kwargs) -> Dict[str, Any]:
        """Ejecución protegida que captura excepciones y retorna un diccionario estructurado."""
        try:
            return {
                "success": True,
                "tool": self.name,
                "output": self.run(**kwargs),
                "error": None
            }
        except Exception as e:
            return {
                "success": False,
                "tool": self.name,
                "output": None,
                "error": f"{type(e).__name__}: {str(e)}"
            }
