"""
Herramienta para pruebas diferenciales contra oráculos de referencia estándar.
Contrasta el comportamiento de Tabla Hash y BST frente a tipos nativos de Python (dict, list).
"""
from typing import Dict, Any, List, Tuple
from agent.tools.base_tool import BaseTool


class DifferentialTool(BaseTool):
    """Ejecuta operaciones paralelas en la estructura bajo prueba y en un oráculo estándar de Python."""

    def __init__(self):
        super().__init__(
            name="differential_tool",
            description="Compara respuestas y estado entre la implementación bajo prueba y un oráculo nativo."
        )

    def run(
        self,
        target_instance: Any,
        target_type: str,
        operations: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Ejecuta las operaciones en target_instance y en un dict nativo de referencia.
        Detecta divergencias en valores devueltos o existencia de claves.
        """
        oracle_dict = {}
        discrepancies: List[Dict[str, Any]] = []

        for step_idx, op in enumerate(operations):
            op_name = op.get("op")
            args = op.get("args", [])

            target_val = None
            target_err = None
            oracle_val = None
            oracle_err = None

            # Ejecutar en objetivo
            try:
                method = getattr(target_instance, op_name)
                target_val = method(*args)
            except Exception as e:
                target_err = f"{type(e).__name__}: {str(e)}"

            # Ejecutar en oráculo
            try:
                if op_name in ["put", "insert"]:
                    k, v = args[0], args[1] if len(args) > 1 else None
                    oracle_dict[k] = v
                    oracle_val = None
                elif op_name in ["get", "search"]:
                    k = args[0]
                    if target_type.upper() in ["HASH_TABLE", "HASH"]:
                        oracle_val = oracle_dict[k]
                    else:  # BST search retorna bool o nodo
                        oracle_val = k in oracle_dict
                        if hasattr(target_val, "key"):
                            target_val = True if target_val else False
                elif op_name == "delete":
                    k = args[0]
                    del oracle_dict[k]
                    oracle_val = None
            except Exception as e:
                oracle_err = f"{type(e).__name__}: {str(e)}"

            # Comparar comportamiento
            has_error_mismatch = (target_err is not None) != (oracle_err is not None)
            has_value_mismatch = (target_val != oracle_val) and (target_err is None and oracle_err is None)

            if has_error_mismatch or has_value_mismatch:
                discrepancies.append({
                    "step": step_idx,
                    "operation": op_name,
                    "args": args,
                    "target_result": target_val,
                    "target_error": target_err,
                    "oracle_result": oracle_val,
                    "oracle_error": oracle_err
                })

        # Comprobar consistencia de tamaño final
        oracle_size = len(oracle_dict)
        target_size = getattr(target_instance, "size", None)

        return {
            "diverged": len(discrepancies) > 0 or (target_size is not None and target_size != oracle_size),
            "discrepancies_count": len(discrepancies),
            "discrepancies": discrepancies,
            "oracle_final_size": oracle_size,
            "target_final_size": target_size
        }
