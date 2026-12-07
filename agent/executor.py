"""
Fachada del Ejecutor (GEE: Executor).
Aísla la ejecución física de operaciones sobre instancias en el SandboxRunner
y coordina pruebas diferenciales.
"""
from typing import Any, Dict, List, Optional
from agent.tools.sandbox_runner import SandboxRunner
from agent.tools.differential_tool import DifferentialTool
from agent.schemas.execution import ExecutionResult


class Executor:
    """Ejecuta secuencias de prueba en un entorno seguro y aislado."""

    def __init__(self, timeout: float = 3.0):
        self.sandbox = SandboxRunner(default_timeout=timeout)
        self.diff_tool = DifferentialTool()

    def execute_case(self, case, adapter):
        from agent.coverage.execution import execute_case
        return execute_case(case, adapter)

    def execute_test(
        self,
        target_instance: Any,
        operations: List[Dict[str, Any]],
        run_differential: bool = True,
        target_type: str = "HASH_TABLE"
    ) -> Dict[str, Any]:
        """
        Ejecuta las operaciones en target_instance usando SandboxRunner
        y opcionalmente corre la prueba diferencial contra el oráculo estándar.
        """
        exec_result: ExecutionResult = self.sandbox.run(
            target_instance=target_instance,
            operations=operations
        )

        diff_result = None
        if run_differential and exec_result.success:
            diff_result = self.diff_tool.run(
                target_instance=target_instance,
                target_type=target_type,
                operations=operations
            )

        return {
            "execution_result": exec_result,
            "differential_result": diff_result
        }
