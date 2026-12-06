"""GeneratorAgent for the Hybrid Algorithmic Auditor."""
from typing import Any, Dict, Optional
from agent.agents.base_agent import BaseAgent, AgentState
from agent.events.schema import EventType, PhaseType
from agent.schemas.hypothesis import AlgorithmTarget, HypothesisSet, HypothesisSource
from agent.llm.errors import public_error
from agent.schemas.formal_spec import FormalSpec
from agent.llm.config import LLMConfig
from agent.llm.hybrid_generator import HybridGenerator, LLMHypothesisAugmenter


class GeneratorAgent(BaseAgent):
    """
    GeneratorAgent: Genera hipótesis usando HybridGenerator (determinístico + LLM).

    Responsable de la fase GENERATION del ciclo GEE.
    """

    def __init__(
        self,
        agent_id: str,
        parent_id: str,
        session_id: str,
        run_id: str,
        target: AlgorithmTarget,
        formal_spec: FormalSpec,
        llm_config: LLMConfig,
        code_snippet: str,
        enable_hybrid: bool = True,
        logger: Optional[Any] = None,
    ):
        super().__init__(agent_id, parent_id, session_id, run_id, logger)
        self.target = target
        self.formal_spec = formal_spec
        self.llm_config = llm_config
        self.code_snippet = code_snippet
        self.enable_hybrid = enable_hybrid

        # Lazy initialization of hybrid generator
        self._hybrid_generator: Optional[HybridGenerator] = None

    @property
    def hybrid_generator(self) -> Optional[HybridGenerator]:
        """Lazy initialization of hybrid generator."""
        if self._hybrid_generator is None and self.enable_hybrid:
            augmenter = LLMHypothesisAugmenter(self.llm_config)
            self._hybrid_generator = HybridGenerator(
                deterministic_generator=None,  # Will be set by orchestrator
                llm_augmenter=augmenter,
                config=self.llm_config,
            )
        return self._hybrid_generator

    def set_deterministic_generator(self, generator) -> None:
        """Set the deterministic generator (called by orchestrator)."""
        if self._hybrid_generator and self.enable_hybrid:
            self._hybrid_generator.deterministic_generator = generator

    async def run(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate hypotheses for the given iteration.

        Args:
            task: Dictionary with keys:
                - iteration: int
                - deterministic_generator: Generator instance (optional)

        Returns:
            Dictionary with:
                - hypothesis_set: HypothesisSet
                - primary_hypothesis: The first hypothesis to test
                - remaining_hypotheses: List of remaining hypotheses
        """
        self._set_state(AgentState.RUNNING)
        iteration = task.get("iteration", 1)

        # Set deterministic generator from task if provided (by orchestrator)
        det_generator = task.get("deterministic_generator")
        if det_generator:
            self.set_deterministic_generator(det_generator)

        # Publish start event
        await self._publish_event(
            event_type=EventType.AGENT_STARTED,
            phase=PhaseType.GENERATION,
            iteration=iteration,
            details={"target": self.target.value, "enable_hybrid": self.enable_hybrid},
        )

        try:
            hypothesis_set: HypothesisSet
            primary_hypothesis = None
            remaining_hypotheses = []

            # Initialize hybrid generator first (if enabled)
            if self.enable_hybrid and self.formal_spec:
                _ = self.hybrid_generator  # Forces initialization

            # Set deterministic generator from task if provided (by orchestrator)
            det_generator = task.get("deterministic_generator")
            if det_generator:
                self.set_deterministic_generator(det_generator)

            if self.enable_hybrid and self.hybrid_generator and self.formal_spec:
                # Use hybrid generator (async)
                hypothesis_set = await self.hybrid_generator.generate_hypotheses(
                    target=self.target,
                    formal_spec=self.formal_spec,
                    code_snippet=self.code_snippet,
                    iteration=iteration,
                    max_total_hypotheses=10,
                )
                deterministic = hypothesis_set.get_deterministic()
                if deterministic:
                    primary_hypothesis = deterministic[0]
                remaining_hypotheses = hypothesis_set.get_llm_generated()
            else:
                if det_generator is None:
                    from agent.generator import Generator
                    from agent.context.context_builder import ContextBuilder
                    det_generator = Generator(ContextBuilder(self.target))
                primary_hypothesis = det_generator.generate_hypothesis(iteration=iteration)

            # Publish hypothesis proposed event if we have one
            if primary_hypothesis:
                await self._publish_event(
                    event_type=EventType.HYPOTHESIS_PROPOSED,
                    phase=PhaseType.GENERATION,
                    iteration=iteration,
                    details={
                        "hypothesis_id": primary_hypothesis.id,
                        "statement": primary_hypothesis.statement,
                        "invariant": primary_hypothesis.formal_invariant,
                        "source": primary_hypothesis.source.value if hasattr(primary_hypothesis, 'source') else "deterministic",
                        "confidence": getattr(primary_hypothesis, 'confidence', 1.0),
                        "priority": getattr(primary_hypothesis, 'priority', 3),
                    },
                )

            self._set_state(AgentState.COMPLETED)
            await self._publish_event(
                event_type=EventType.AGENT_COMPLETED,
                phase=PhaseType.GENERATION,
                iteration=iteration,
                details={"hypothesis_count": len(remaining_hypotheses) + (1 if primary_hypothesis else 0)},
            )

            return {
                "hypothesis_set": hypothesis_set if 'hypothesis_set' in locals() else None,
                "primary_hypothesis": primary_hypothesis,
                "remaining_hypotheses": remaining_hypotheses,
            }

        except Exception as e:
            self._set_state(AgentState.FAILED)
            await self._publish_event(
                event_type=EventType.AGENT_FAILED,
                phase=PhaseType.GENERATION,
                iteration=iteration,
                details={"error": public_error(e)},
            )
            raise