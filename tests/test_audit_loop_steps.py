import asyncio
import pytest
from unittest.mock import MagicMock
from agent.events.bus import EventBus
from agent.runs.registry import RunRegistry
from agent.loop.audit_loop import AuditLoop
from agent.schemas.formal_spec import AlgorithmTarget
from agent.schemas.run_types import AuditRunOptions
from algorithms.hash_table import ChainingHashTable

@pytest.mark.asyncio
async def test_audit_loop_registers_deterministic_steps():
    """
    Test for Hallazgo 4: Legacy coordinated audit should register
    deterministic steps in RunRegistry for UI rendering.
    """
    registry = RunRegistry(EventBus())

    # Reserve run first (as ElephantOrchestrator does)
    options = AuditRunOptions(output_language='en', seed=42)
    registry.reserve('r', 's', options)

    # Mock RunContext with publish_step method
    class MockRunContext:
        def __init__(self, registry):
            self.registry = registry
            self.options = options  # Minimal options

        async def record_case(self, record):
            pass

        async def publish_step(self, step, event):
            await self.registry.publish_step(step, event)

    run_context = MockRunContext(registry)

    loop = AuditLoop(
        target=AlgorithmTarget.HASH_TABLE,
        instance_factory=lambda: ChainingHashTable(8),
        session_id='s',
        run_id='r',
        coverage_profile='legacy',
        run_context=run_context
    )

    class MockEvaluatorAgent:
        async def run(self, task):
            from unittest.mock import MagicMock
            from agent.schemas.verification import VerificationCertificate, Verdict
            cert = MagicMock(spec=VerificationCertificate)
            cert.certified_by = 'deterministic'
            return {"certificate": cert, "verdict": Verdict.CONFIRMED, "violations": []}

    # Mock the subagents with async functions
    async def mock_agent_run(task):
        return {"execution_result": None, "operations": []}

    loop._generator_agent = MagicMock()
    loop._generator_agent.run = mock_agent_run
    loop._executor_agent = MagicMock()
    loop._executor_agent.run = mock_agent_run
    loop._evaluator_agent = MockEvaluatorAgent()

    # Run async
    await loop.run_async()

    # Verify steps exist in registry
    snapshot = registry.get('r')
    assert len(snapshot.steps) > 0, "Steps should have been registered in RunRegistry"
