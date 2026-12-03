"""
Herramienta para invocación de validadores deterministas y emisión de certificados.
"""
from typing import Dict, Any, Optional
from agent.tools.base_tool import BaseTool
from validators.hash_validator import HashValidator
from validators.bst_validator import BSTValidator


class ValidatorTool(BaseTool):
    """Invoca validadores deterministas sobre instancias de Tabla Hash o BST."""

    def __init__(self):
        super().__init__(
            name="validator_tool",
            description="Ejecuta validaciones deterministas matemáticas y retorna certificados formales."
        )

    def run(self, target_instance: Any, target_type: str) -> Dict[str, Any]:
        """
        Ejecuta el validador correspondiente según target_type ('HASH_TABLE' o 'BST').
        Retorna el certificado como un diccionario estructurado.
        """
        if target_type.upper() in ["HASH_TABLE", "HASH"]:
            cert = HashValidator.validate(target_instance)
            metrics = {
                "size_reported": cert.size_reported,
                "size_actual": cert.size_actual,
                "capacity": cert.capacity,
                "load_factor": cert.load_factor,
                "max_chain_length": cert.max_chain_length,
                "empty_buckets": cert.empty_buckets,
            }
            return {
                "validator": "HashValidator",
                "is_valid": cert.is_valid,
                "violations": cert.violations,
                "metrics": metrics,
                "timestamp": str(cert.timestamp)
            }
        elif target_type.upper() in ["BST", "BINARY_SEARCH_TREE"]:
            cert = BSTValidator.validate(target_instance)
            metrics = {
                "size_reported": cert.size_reported,
                "size_actual": cert.size_actual,
                "height_reported": cert.height_reported,
                "height_actual": cert.height_actual,
                "min_key": cert.min_key,
                "max_key": cert.max_key,
            }
            return {
                "validator": "BSTValidator",
                "is_valid": cert.is_valid,
                "violations": cert.violations,
                "metrics": metrics,
                "timestamp": str(cert.timestamp)
            }
        else:
            raise ValueError(f"Tipo de estructura '{target_type}' no reconocida por el validador.")
