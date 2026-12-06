"""ExecutorAgent for the Hybrid Algorithmic Auditor."""
from typing import Any, Callable, Dict, Optional
from agent.agents.base_agent import BaseAgent, AgentState
from agent.events.schema import EventType, PhaseType
from agent.schemas.hypothesis import AlgorithmTarget, AuditHypothesis
from agent.executor import Executor


class ExecutorAgent(BaseAgent):
    """
    ExecutorAgent: Ejecuta tests en sandbox para una hipótesis dada.

    Responsable de la fase EXECUTION del ciclo GEE.
    """

    def __init__(
        self,
        agent_id: str,
        parent_id: str,
        session_id: str,
        run_id: str,
        target: AlgorithmTarget,
        instance_factory: Callable[[], Any],
        logger: Optional[Any] = None,
    ):
        super().__init__(agent_id, parent_id, session_id, run_id, logger)
        self.target = target
        self.instance_factory = instance_factory
        self.executor = Executor()

    async def run(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute test operations for a hypothesis.

        Args:
            task: Dictionary with keys:
                - hypothesis: AuditHypothesis
                - iteration: int
                - generator: Generator instance (for generating test operations)

        Returns:
            Dictionary with:
                - execution_result: ExecutionResult
                - operations: List of test operations executed
        """
        self._set_state(AgentState.RUNNING)
        iteration = task.get("iteration", 1)
        hypothesis = task.get("hypothesis")
        generator = task.get("generator")

        if not hypothesis or not generator:
            raise ValueError("ExecutorAgent requires hypothesis and generator in task")

        # Publish start event
        await self._publish_event(
            event_type=EventType.AGENT_STARTED,
            phase=PhaseType.EXECUTION,
            iteration=iteration,
            details={"hypothesis_id": hypothesis.id, "target": self.target.value},
        )

        try:
            # Generate test operations
            operations = generator.generate_test_operations(hypothesis)

            # Execute in sandbox
            instance = self.instance_factory()
            exec_output = self.executor.execute_test(
                target_instance=instance,
                operations=operations,
                run_differential=True,
                target_type=self.target.value,
            )
            exec_res = exec_output["execution_result"]

            # Publish execution completed event
            await self._publish_event(
                event_type=EventType.EXECUTION_COMPLETED,
                phase=PhaseType.EXECUTION,
                iteration=iteration,
                details={
                    "hypothesis_id": hypothesis.id,
                    "operations_count": len(operations),
                    "execution_time_ms": exec_res.execution_time_ms,
                    "success": exec_res.success,
                    "error": exec_res.error,
                },
            )

            self._set_state(AgentState.COMPLETED)
            await self._publish_event(
                event_type=EventType.AGENT_COMPLETED,
                phase=PhaseType.EXECUTION,
                iteration=iteration,
                details={"success": exec_res.success},
            )

            return {
                "execution_result": exec_res,
                "operations": operations,
                "instance": instance,
            }

        except Exception as e:
            self._set_state(AgentState.FAILED)
            await self._publish_event(
                event_type=EventType.AGENT_FAILED,
                phase=PhaseType.EXECUTION,
                iteration=iteration,
                details={"error": str(e), "hypothesis_id": hypothesis.id if hypothesis else None},
            )
            raise