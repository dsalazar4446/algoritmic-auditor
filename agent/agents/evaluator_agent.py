"""EvaluatorAgent for the Hybrid Algorithmic Auditor."""
from typing import Any, Dict, Optional
from agent.agents.base_agent import BaseAgent, AgentState
from agent.events.schema import EventType, PhaseType
from agent.schemas.hypothesis import AlgorithmTarget, AuditHypothesis
from agent.schemas.verification import VerificationCertificate, Verdict
from agent.evaluator import Evaluator


class EvaluatorAgent(BaseAgent):
    """
    EvaluatorAgent: Verifica el estado usando validadores deterministas.

    Responsable de la fase VERIFICATION del ciclo GEE.
    """

    def __init__(
        self,
        agent_id: str,
        parent_id: str,
        session_id: str,
        run_id: str,
        target: AlgorithmTarget,
        evaluator: Optional[Evaluator] = None,
        logger: Optional[Any] = None,
    ):
        super().__init__(agent_id, parent_id, session_id, run_id, logger)
        self.target = target
        self.evaluator = evaluator or Evaluator()

    async def run(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        Evaluate the execution result against the hypothesis.

        Args:
            task: Dictionary with keys:
                - hypothesis: AuditHypothesis
                - instance: Target instance (after execution)
                - iteration: int
                - is_mutant: bool (optional)
                - mutant_id: str (optional)

        Returns:
            Dictionary with:
                - certificate: VerificationCertificate
                - verdict: Verdict
                - violations: List[str]
        """
        self._set_state(AgentState.RUNNING)
        iteration = task.get("iteration", 1)
        hypothesis = task.get("hypothesis")
        instance = task.get("instance")
        is_mutant = task.get("is_mutant", False)
        mutant_id = task.get("mutant_id")

        if not hypothesis or not instance:
            raise ValueError("EvaluatorAgent requires hypothesis and instance in task")

        # Publish start event
        await self._publish_event(
            event_type=EventType.AGENT_STARTED,
            phase=PhaseType.VERIFICATION,
            iteration=iteration,
            details={"hypothesis_id": hypothesis.id, "target": self.target.value},
        )

        try:
            # Evaluate using deterministic validators
            cert: VerificationCertificate = self.evaluator.evaluate_state(
                target_instance=instance,
                target_type=self.target.value,
                hypothesis=hypothesis,
                is_mutant=is_mutant,
                mutant_id=mutant_id,
            )

            # Publish verification certified event
            await self._publish_event(
                event_type=EventType.VERIFICATION_CERTIFIED,
                phase=PhaseType.VERIFICATION,
                iteration=iteration,
                details={
                    "hypothesis_id": hypothesis.id,
                    "verdict": cert.verdict.value,
                    "violations": cert.violations,
                    "certified_by": cert.certified_by,
                },
            )

            self._set_state(AgentState.COMPLETED)
            await self._publish_event(
                event_type=EventType.AGENT_COMPLETED,
                phase=PhaseType.VERIFICATION,
                iteration=iteration,
                details={"verdict": cert.verdict.value, "violations_count": len(cert.violations)},
            )

            return {
                "certificate": cert,
                "verdict": cert.verdict,
                "violations": cert.violations,
            }

        except Exception as e:
            self._set_state(AgentState.FAILED)
            await self._publish_event(
                event_type=EventType.AGENT_FAILED,
                phase=PhaseType.VERIFICATION,
                iteration=iteration,
                details={"error": str(e), "hypothesis_id": hypothesis.id if hypothesis else None},
            )
            raise