"""RootCauseAgent for the Hybrid Algorithmic Auditor."""
from typing import Any, Dict, List, Optional
from agent.agents.base_agent import BaseAgent, AgentState
from agent.events.schema import EventType, PhaseType
from agent.schemas.formal_spec import FormalSpec
from agent.schemas.verification import VerificationCertificate
from agent.llm.config import LLMConfig
from agent.llm.errors import public_error

try:
    from agent.llm.root_cause_analyzer import RootCauseAnalyzer
    ROOT_CAUSE_AVAILABLE = True
except ImportError:
    ROOT_CAUSE_AVAILABLE = False
    RootCauseAnalyzer = None


class RootCauseAgent(BaseAgent):
    """
    RootCauseAgent: Analiza hallazgos para encontrar causas raíz.

    Responsable de la fase ROOT_CAUSE del ciclo GEE (opcional, solo si hay hallazgos).
    """

    def __init__(
        self,
        agent_id: str,
        parent_id: str,
        session_id: str,
        run_id: str,
        formal_spec: FormalSpec,
        llm_config: LLMConfig,
        code_snippet: str,
        logger: Optional[Any] = None,
    ):
        super().__init__(agent_id, parent_id, session_id, run_id, logger)
        self.formal_spec = formal_spec
        self.llm_config = llm_config
        self.code_snippet = code_snippet
        self._analyzer: Optional[RootCauseAnalyzer] = None

    @property
    def analyzer(self) -> Optional[RootCauseAnalyzer]:
        """Lazy initialization of root cause analyzer."""
        if self._analyzer is None and ROOT_CAUSE_AVAILABLE:
            self._analyzer = RootCauseAnalyzer(self.llm_config)
        return self._analyzer

    async def run(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        Perform root cause analysis on findings.

        Args:
            task: Dictionary with keys:
                - findings: List[Dict] - findings from audit
                - certificates: List[VerificationCertificate] - certificates from verification
                - iteration: int

        Returns:
            Dictionary with:
                - root_cause_analyses: List of RootCauseAnalysis objects
        """
        self._set_state(AgentState.RUNNING)
        iteration = task.get("iteration", 1)
        findings = task.get("findings", [])
        certificates = task.get("certificates", [])

        if not findings:
            # No findings to analyze
            self._set_state(AgentState.COMPLETED)
            await self._publish_event(
                event_type=EventType.AGENT_COMPLETED,
                phase=PhaseType.ROOT_CAUSE,
                iteration=iteration,
                details={"analyses_count": 0, "reason": "no_findings"},
            )
            return {"root_cause_analyses": []}

        if not ROOT_CAUSE_AVAILABLE or not self.analyzer or not self.formal_spec:
            # Root cause analysis not available
            self._set_state(AgentState.COMPLETED)
            await self._publish_event(
                event_type=EventType.AGENT_COMPLETED,
                phase=PhaseType.ROOT_CAUSE,
                iteration=iteration,
                details={"analyses_count": 0, "reason": "analyzer_unavailable"},
            )
            return {"root_cause_analyses": []}

        # Publish start event
        await self._publish_event(
            event_type=EventType.AGENT_STARTED,
            phase=PhaseType.ROOT_CAUSE,
            iteration=iteration,
            details={"findings_count": len(findings)},
        )

        try:
            # Convert findings to dict format expected by analyzer
            findings_dict = []
            for i, f in enumerate(findings):
                if hasattr(f, 'model_dump'):
                    # Pydantic model
                    f_dict = f.model_dump()
                elif isinstance(f, dict):
                    f_dict = f
                else:
                    # Fallback: try to get attributes
                    f_dict = {
                        "mutant_id": getattr(f, 'mutant_id', getattr(f, 'id', f"finding_{i}")),
                        "expected_behavior": getattr(f, 'expected_behavior', ""),
                        "observed_behavior": getattr(f, 'observed_behavior', ""),
                        "classification": getattr(f, 'classification', "FP"),
                        "counterexample": getattr(f, 'counterexample', {}),
                    }
                findings_dict.append(f_dict)

            # Convert certificate dicts to VerificationCertificate objects
            certificate_objects = []
            for cert_dict in certificates:
                if isinstance(cert_dict, VerificationCertificate):
                    certificate_objects.append(cert_dict)
                elif isinstance(cert_dict, dict):
                    # Get target_id from dict or use algorithm type from formal_spec
                    target_id = cert_dict.get("target_id")
                    if target_id is None and self.formal_spec:
                        target_id = self.formal_spec.algorithm_type.value
                    elif target_id is None:
                        target_id = "UNKNOWN"

                    certificate_objects.append(VerificationCertificate(
                        target_id=target_id,
                        verdict=cert_dict.get("verdict", "REFUTED"),
                        violations=cert_dict.get("violations", []),
                        metrics=cert_dict.get("metrics", {}),
                        certified_by=cert_dict.get("certified_by", "UnknownValidator"),
                        timestamp=cert_dict.get("timestamp", ""),
                    ))

            # Perform root cause analysis
            analyses = await self.analyzer.analyze_all(
                findings=findings_dict,
                formal_spec=self.formal_spec,
                code_snippet=self.code_snippet,
                certificates=certificate_objects,
            )

            self._set_state(AgentState.COMPLETED)
            await self._publish_event(
                event_type=EventType.AGENT_COMPLETED,
                phase=PhaseType.ROOT_CAUSE,
                iteration=iteration,
                details={"analyses_count": len(analyses)},
            )

            return {"root_cause_analyses": analyses}

        except Exception as e:
            self._set_state(AgentState.FAILED)
            await self._publish_event(
                event_type=EventType.ROOT_CAUSE_ANALYSIS_FAILED,
                phase=PhaseType.ROOT_CAUSE,
                iteration=iteration,
                details={"error": public_error(e)},
            )
            raise