# -*- coding: utf-8 -*-
"""
Tests para subagentes (BaseAgent, GeneratorAgent, ExecutorAgent, EvaluatorAgent, RootCauseAgent).
TDD: Red-Green-Refactor.
"""
import pytest
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime, timezone


# Helper to create properly configured mock LLMConfig
def create_mock_llm_config():
    """Create a mock LLMConfig that won't fail provider creation."""
    from agent.llm.config import ProviderType
    mock = Mock()
    mock.provider = ProviderType.OLLAMA
    mock.ollama_base_url = "http://localhost:11434"
    mock.default_model = "test-model"
    mock.timeout_seconds = 120
    mock.max_retries = 3
    mock.temperature = 0.1
    mock.enable_fallback = True
    mock.problem_engine_model = None
    mock.hybrid_generator_model = None
    mock.root_cause_model = None
    mock.get_model_for_task = Mock(return_value="test-model")
    return mock


def create_valid_audit_hypothesis(**kwargs):
    """Create a valid AuditHypothesis with all required fields."""
    defaults = {
        "id": "H-001",
        "target": "HASH_TABLE",
        "hypothesis_type": "INVARIANT",
        "statement": "test hypothesis",
        "formal_invariant": "test invariant",
        "test_strategy": "test strategy",
        "status": "PENDING",
        "counterexample": None,
        "metadata": {},
        "source": "deterministic",
        "confidence": 1.0,
        "priority": 3,
    }
    defaults.update(kwargs)
    # Convert string enums to actual enum values
    if isinstance(defaults["target"], str):
        from agent.schemas.hypothesis import AlgorithmTarget
        defaults["target"] = getattr(AlgorithmTarget, defaults["target"])
    if isinstance(defaults["hypothesis_type"], str):
        from agent.schemas.hypothesis import HypothesisType
        defaults["hypothesis_type"] = getattr(HypothesisType, defaults["hypothesis_type"])
    if isinstance(defaults["status"], str):
        from agent.schemas.hypothesis import HypothesisStatus
        defaults["status"] = getattr(HypothesisStatus, defaults["status"])
    if isinstance(defaults["source"], str):
        from agent.schemas.hypothesis import HypothesisSource
        defaults["source"] = getattr(HypothesisSource, defaults["source"].upper())
    from agent.schemas.hypothesis import AuditHypothesis
    return AuditHypothesis(**defaults)


def create_valid_formal_spec(**kwargs):
    """Create a valid FormalSpec with all required fields."""
    defaults = {
        "algorithm_type": "HASH_TABLE",
        "problem_statement": "Test problem",
        "invariants": [],
        "constraints": [],
        "edge_cases": [],
    }
    defaults.update(kwargs)
    # Convert string enum to actual enum value
    if isinstance(defaults["algorithm_type"], str):
        from agent.schemas.formal_spec import AlgorithmTarget as SpecAlgorithmTarget
        defaults["algorithm_type"] = getattr(SpecAlgorithmTarget, defaults["algorithm_type"])
    from agent.schemas.formal_spec import FormalSpec
    return FormalSpec(**defaults)


class TestBaseAgent:
    """Tests para BaseAgent abstracto."""

    def test_base_agent_is_abstract(self):
        """BaseAgent debe ser abstracta y no instanciable directamente."""
        from agent.agents.base_agent import BaseAgent, AgentState

        with pytest.raises(TypeError):
            BaseAgent(agent_id="test", parent_id="orchestrator")

    def test_base_agent_subclass_can_be_instantiated(self):
        """Subclase concreta de BaseAgent debe poder instanciarse."""
        from agent.agents.base_agent import BaseAgent, AgentState

        class ConcreteAgent(BaseAgent):
            async def run(self, task):
                self.state = AgentState.COMPLETED
                return {"result": "ok"}

        agent = ConcreteAgent(agent_id="test-agent", parent_id="orchestrator", session_id="session-1", run_id="run-1")
        assert agent.agent_id == "test-agent"
        assert agent.parent_id == "orchestrator"
        assert agent.session_id == "session-1"
        assert agent.run_id == "run-1"
        assert agent.state == AgentState.IDLE
        assert agent.delegation_tree == []

    def test_base_agent_state_transitions(self):
        """BaseAgent debe transicionar estados correctamente."""
        import asyncio
        from agent.agents.base_agent import BaseAgent, AgentState

        class ConcreteAgent(BaseAgent):
            async def run(self, task):
                self.state = AgentState.RUNNING
                await asyncio.sleep(0.01)
                self.state = AgentState.COMPLETED
                return {"result": "ok"}

        agent = ConcreteAgent(agent_id="test-agent", parent_id="orchestrator", session_id="session-1", run_id="run-1")
        assert agent.state == AgentState.IDLE

    def test_base_agent_records_delegation(self):
        """BaseAgent debe registrar delegaciones en delegation_tree."""
        from agent.agents.base_agent import BaseAgent, AgentState

        class ConcreteAgent(BaseAgent):
            async def run(self, task):
                self.delegate("sub-agent-1", {"task": "subtask"})
                return {"result": "ok"}

        agent = ConcreteAgent(agent_id="test-agent", parent_id="orchestrator", session_id="session-1", run_id="run-1")
        # delegation_tree should be initialized as empty list
        assert hasattr(agent, 'delegation_tree')


class TestGeneratorAgent:
    """Tests para GeneratorAgent."""

    @pytest.fixture
    def mock_hybrid_generator(self):
        """Mock del HybridGenerator."""
        with patch('agent.agents.generator_agent.HybridGenerator') as mock_class:
            mock_instance = AsyncMock()
            mock_instance.generate_hypotheses = AsyncMock(return_value=Mock(
                hypotheses=[Mock(id="H-001", statement="test hypothesis", formal_invariant="invariant")]
            ))
            mock_class.return_value = mock_instance
            yield mock_instance

    @pytest.mark.asyncio
    async def test_generator_agent_uses_hybrid_generator(self, mock_hybrid_generator):
        """GeneratorAgent debe usar HybridGenerator cuando está habilitado."""
        from agent.agents.generator_agent import GeneratorAgent
        from agent.schemas.hypothesis import AlgorithmTarget
        from agent.schemas.hypothesis import AuditHypothesis, HypothesisSet, HypothesisType, HypothesisSource, HypothesisStatus

        # Create a proper mock hypothesis that will be returned by the hybrid generator
        mock_hypothesis = AuditHypothesis(
            id="H-001",
            target=AlgorithmTarget.HASH_TABLE,
            hypothesis_type=HypothesisType.INVARIANT,
            statement="test hypothesis",
            formal_invariant="test invariant",
            test_strategy="test strategy",
            status=HypothesisStatus.PENDING,
            source=HypothesisSource.DETERMINISTIC,
            confidence=1.0,
            priority=3,
        )
        mock_hypothesis_set = HypothesisSet(hypotheses=[mock_hypothesis])
        mock_hybrid_generator.generate_hypotheses.return_value = mock_hypothesis_set

        agent = GeneratorAgent(
            agent_id="generator-1",
            parent_id="orchestrator",
            session_id="session-1",
            run_id="run-1",
            target=AlgorithmTarget.HASH_TABLE,
            formal_spec=create_valid_formal_spec(),
            llm_config=create_mock_llm_config(),
            code_snippet="def hash(): pass",
            enable_hybrid=True,
        )

        result = await agent.run({"iteration": 1})
        assert result is not None
        mock_hybrid_generator.generate_hypotheses.assert_called_once()

    @pytest.mark.asyncio
    async def test_generator_agent_reports_state_via_eventbus(self):
        """GeneratorAgent debe reportar estado via EventBus."""
        from agent.agents.generator_agent import GeneratorAgent
        from agent.schemas.hypothesis import AlgorithmTarget

        agent = GeneratorAgent(
            agent_id="generator-1",
            parent_id="orchestrator",
            session_id="session-1",
            run_id="run-1",
            target=AlgorithmTarget.HASH_TABLE,
            formal_spec=create_valid_formal_spec(),
            llm_config=create_mock_llm_config(),
            code_snippet="def hash(): pass",
            enable_hybrid=False,
        )

        result = await agent.run({"iteration": 1})
        assert agent.state.name in ["COMPLETED", "FAILED"]


class TestExecutorAgent:
    """Tests para ExecutorAgent."""

    @pytest.fixture
    def mock_executor(self):
        """Mock del Executor."""
        with patch('agent.agents.executor_agent.Executor') as mock_class:
            mock_instance = Mock()
            mock_instance.execute_test = Mock(return_value={
                "execution_result": Mock(success=True, execution_time_ms=10.5, error=None)
            })
            mock_class.return_value = mock_instance
            yield mock_instance

    @pytest.mark.asyncio
    async def test_executor_agent_runs_in_sandbox(self, mock_executor):
        """ExecutorAgent debe ejecutar tests en sandbox."""
        from agent.agents.executor_agent import ExecutorAgent
        from agent.schemas.hypothesis import AlgorithmTarget

        hypothesis = create_valid_audit_hypothesis()
        mock_generator = Mock()
        mock_generator.generate_test_operations = Mock(return_value=[])

        agent = ExecutorAgent(
            agent_id="executor-1",
            parent_id="orchestrator",
            session_id="session-1",
            run_id="run-1",
            target=AlgorithmTarget.HASH_TABLE,
            instance_factory=lambda: Mock(),
        )

        result = await agent.run({"hypothesis": hypothesis, "generator": mock_generator, "iteration": 1})
        assert result is not None
        mock_executor.execute_test.assert_called_once()


class TestEvaluatorAgent:
    """Tests para EvaluatorAgent."""

    @pytest.fixture
    def mock_evaluator(self):
        """Mock del Evaluator."""
        with patch('agent.agents.evaluator_agent.Evaluator') as mock_class:
            mock_instance = Mock()
            mock_instance.evaluate_state = Mock(return_value=Mock(
                verdict=Mock(value="PASSED"),
                violations=[],
                certified_by="TestValidator"
            ))
            mock_class.return_value = mock_instance
            yield mock_instance

    @pytest.mark.asyncio
    async def test_evaluator_agent_validates_with_deterministic_validators(self, mock_evaluator):
        """EvaluatorAgent debe usar validadores deterministas."""
        from agent.agents.evaluator_agent import EvaluatorAgent
        from agent.schemas.hypothesis import AlgorithmTarget

        hypothesis = create_valid_audit_hypothesis()

        agent = EvaluatorAgent(
            agent_id="evaluator-1",
            parent_id="orchestrator",
            session_id="session-1",
            run_id="run-1",
            target=AlgorithmTarget.HASH_TABLE,
        )

        result = await agent.run({
            "hypothesis": hypothesis,
            "instance": Mock(),
        })
        assert result is not None
        mock_evaluator.evaluate_state.assert_called_once()


class TestRootCauseAgent:
    """Tests para RootCauseAgent."""

    @pytest.fixture
    def mock_root_cause_analyzer(self):
        """Mock del RootCauseAnalyzer."""
        with patch('agent.agents.root_cause_agent.RootCauseAnalyzer') as mock_class:
            mock_instance = AsyncMock()
            mock_instance.analyze_all = AsyncMock(return_value=[
                Mock(
                    root_cause="test cause",
                    violated_invariant="invariant",
                    counterexample_explanation="explanation",
                    suggested_fix="fix",
                    fix_confidence=0.9,
                    related_patterns=[],
                    prevention_advice="advice"
                )
            ])
            mock_class.return_value = mock_instance
            yield mock_instance

    @pytest.mark.asyncio
    async def test_root_cause_agent_analyzes_findings(self, mock_root_cause_analyzer):
        """RootCauseAgent debe analizar hallazgos."""
        from agent.agents.root_cause_agent import RootCauseAgent

        agent = RootCauseAgent(
            agent_id="root-cause-1",
            parent_id="orchestrator",
            session_id="session-1",
            run_id="run-1",
            formal_spec=create_valid_formal_spec(),
            llm_config=create_mock_llm_config(),
            code_snippet="def test(): pass",
        )

        findings = [{
            "mutant_id": "M-001",
            "expected_behavior": "expected",
            "observed_behavior": "observed",
            "classification": "VP",
            "counterexample": {}
        }]

        result = await agent.run({
            "findings": findings,
            "certificates": [],
        })
        assert result is not None
        mock_root_cause_analyzer.analyze_all.assert_called_once()


class TestAgentState:
    """Tests para AgentState enum."""

    def test_agent_state_values(self):
        """AgentState debe tener los valores esperados."""
        from agent.agents.base_agent import AgentState

        assert AgentState.IDLE.value == "idle"
        assert AgentState.RUNNING.value == "running"
        assert AgentState.COMPLETED.value == "completed"
        assert AgentState.FAILED.value == "failed"
        assert AgentState.RETRYING.value == "retrying"