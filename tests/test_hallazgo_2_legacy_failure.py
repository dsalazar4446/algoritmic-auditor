"""Regression test for Hallazgo 2: infrastructure failures in legacy audit loop should result in failed status."""
import asyncio
import pytest
import httpx
from agent.events.bus import EventBus
from agent.llm.config import LLMConfig
from agent.llm.providers import OmniRouteProvider
from agent.runs.registry import RunRegistry
from agent.schemas.run_types import AuditRunOptions
from agent.schemas.formal_spec import AlgorithmTarget
from algorithms.hash_table import ChainingHashTable

@pytest.fixture
def harness(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    registry = RunRegistry(EventBus())
    config = LLMConfig(provider='omniroute')
    return registry, config

def coordinator(harness, **kwargs):
    from agent.agents.elephant import ElephantOrchestrator
    registry, config = harness
    return ElephantOrchestrator(
        AlgorithmTarget.HASH_TABLE,
        lambda: ChainingHashTable(8),
        options=AuditRunOptions(output_language='en', seed=42, coverage_profile='legacy'),
        llm_config=config,
        registry=registry,
        session_id='s',
        run_id='r',
        enable_hybrid=False,  # Disable LLM calls to test legacy infrastructure failure path
        **kwargs
    )

@pytest.mark.asyncio
async def test_legacy_infrastructure_failure_results_in_failed_status(harness, monkeypatch):
    """
    Regression test for Hallazgo 2: Executor or Evaluator failure should mark run as 'failed'
    instead of 'completed'.
    """
    elephant = coordinator(harness)

    # Create mock executor agent
    class MockExecutor:
        async def run(self, task):
            raise Exception("Infrastructure failure")

    # Create mock evaluator agent
    class MockEvaluator:
        async def run(self, task):
            raise Exception("Infrastructure failure")

    # Patch the properties on AuditLoop (which is created inside ElephantOrchestrator.run)
    monkeypatch.setattr(
        'agent.loop.audit_loop.AuditLoop.executor_agent',
        property(lambda self: MockExecutor())
    )
    monkeypatch.setattr(
        'agent.loop.audit_loop.AuditLoop.evaluator_agent',
        property(lambda self: MockEvaluator())
    )

    with pytest.raises(Exception, match="Infrastructure failure"):
        await elephant.run()

    snapshot = harness[0].get('r')
    # Currently this snapshot probably has status 'completed' or something wrong
    assert snapshot.status == 'failed', "Run should be marked as failed due to infrastructure error"
