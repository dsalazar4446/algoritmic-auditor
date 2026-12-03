"""
Ejecutor de operaciones en entorno aislado (Sandbox Runner).
Provee control de tiempo de ejecución (timeout), medición de latencia
y aislamiento de fallos para evitar que mutantes bloqueen el proceso principal.
"""
import time
import traceback
from typing import Dict, Any, List, Optional
from agent.tools.base_tool import BaseTool
from agent.schemas.execution import ExecutionResult, OperationStep


class SandboxRunner(BaseTool):
    """Ejecuta secuencias de operaciones sobre clases bajo auditoría con protecciones."""

    def __init__(self, default_timeout: float = 3.0):
        super().__init__(
            name="sandbox_runner",
            description="Ejecuta operaciones algorítmicas con medición de tiempo y captura de excepciones."
        )
        self.default_timeout = default_timeout

    def run(
        self,
        target_instance: Any,
        operations: List[Dict[str, Any]],
        timeout: Optional[float] = None
    ) -> ExecutionResult:
        """
        Ejecuta una lista de operaciones [{'op': 'put', 'args': [k, v]}, ...]
        sobre target_instance.
        """
        t_limit = timeout or self.default_timeout
        start_time = time.perf_counter()
        results: List[Any] = []
        op_count = 0

        try:
            for op_info in operations:
                # Comprobar límite de tiempo de seguridad en bucles
                if (time.perf_counter() - start_time) > t_limit:
                    raise TimeoutError(f"Operación abortada por exceder tiempo límite de {t_limit}s.")

                op_name = op_info.get("op")
                args = op_info.get("args", [])
                kwargs = op_info.get("kwargs", {})

                if not hasattr(target_instance, op_name):
                    raise AttributeError(f"El método '{op_name}' no existe en {type(target_instance).__name__}.")

                method = getattr(target_instance, op_name)
                res = method(*args, **kwargs)
                results.append(res)
                op_count += 1

            elapsed_ms = (time.perf_counter() - start_time) * 1000.0

            # Obtener resumen de estado final si está disponible
            summary = {}
            if hasattr(target_instance, "size"):
                summary["size"] = target_instance.size
            if hasattr(target_instance, "capacity"):
                summary["capacity"] = target_instance.capacity
            if hasattr(target_instance, "height"):
                summary["height"] = target_instance.height

            return ExecutionResult(
                success=True,
                results=results,
                execution_time_ms=round(elapsed_ms, 3),
                final_state_summary=summary
            )

        except Exception as e:
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            return ExecutionResult(
                success=False,
                results=results,
                execution_time_ms=round(elapsed_ms, 3),
                error=f"{type(e).__name__}: {str(e)}",
                traceback=traceback.format_exc(),
                final_state_summary={"failed_at_step": op_count}
            )
