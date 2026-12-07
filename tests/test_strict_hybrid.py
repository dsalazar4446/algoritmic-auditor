"""Hybrid GUI must require AI and distinguish proposals from certified tests."""
import asyncio
import json
from unittest.mock import AsyncMock, Mock

import pytest

from agent.events.bus import EventBus, get_event_bus, set_event_bus
from agent.events.schema import EventType
from agent.llm.config import LLMConfig, ProviderType
from agent.schemas.formal_spec import FormalSpec
from gui.services.audit_service import AuditService, llm_config


@pytest.fixture
def bus():
    previous = get_event_bus()
    current = EventBus()
    set_event_bus(current)
    yield current
    set_event_bus(previous)


def test_gui_does_not_silently_replace_ai(monkeypatch):
    monkeypatch.setenv('LLM_ENABLE_FALLBACK', 'true')
    assert llm_config('omniroute', None).enable_fallback is False
    assert LLMConfig(enable_fallback=True).enable_fallback is True


@pytest.mark.asyncio
async def test_auto_can_route_to_omniroute_without_deterministic_fallback(monkeypatch):
    from agent.llm.providers import AutoProvider
    local, remote = Mock(), Mock()
    local.health_check = AsyncMock(return_value=False)
    remote.health_check = AsyncMock(return_value=True)
    local.close = AsyncMock()
    remote.close = AsyncMock()
    monkeypatch.setattr('agent.llm.providers.OllamaProvider', lambda config: local)
    monkeypatch.setattr('agent.llm.providers.OmniRouteProvider', lambda config: remote)
    selected = await AutoProvider(LLMConfig(enable_fallback=False))._select_provider()
    assert selected is remote


@pytest.mark.asyncio
@pytest.mark.parametrize('statement', [None, 'Comprueba las colisiones de la tabla hash'])
async def test_required_ai_failure_is_terminal_and_private(bus, monkeypatch, tmp_path, statement):
    monkeypatch.chdir(tmp_path)
    provider = Mock()
    provider.generate_structured = AsyncMock(side_effect=RuntimeError('PRIVATE-MARKER secret prompt'))
    monkeypatch.setattr('agent.llm.problem_engine.create_provider', lambda *args: provider)
    monkeypatch.setattr('agent.llm.hybrid_generator.create_provider', lambda *args: provider)
    monkeypatch.setattr('agent.agents.elephant.create_provider', lambda **kwargs: provider)
    upload = tmp_path / 'context.py'
    upload.write_text('# context only')
    run = await AuditService.run_enhanced_audit_streaming(
        'HASH_TABLE', problem_statement=statement, provider='omniroute', audit_mode='enhanced',
        code_path=str(upload), cleanup_code=True)
    task = AuditService._tasks.get(run)
    if task:
        await task
    await asyncio.sleep(0)
    events = bus.history(run)
    assert events[-1].event_type == EventType.AUDIT_FAILED
    assert not any(e.event_type == EventType.AUDIT_COMPLETED for e in events)
    assert 'PRIVATE-MARKER' not in json.dumps([e.model_dump(mode='json') for e in events])
    assert run not in AuditService._tasks
    assert not upload.exists()


@pytest.mark.asyncio
async def test_empty_ai_batch_is_not_hybrid_success(monkeypatch):
    from agent.llm.hybrid_generator import LLMHypothesisAugmenter
    provider = Mock()
    provider.generate_structured = AsyncMock(return_value=Mock(hypotheses=[]))
    monkeypatch.setattr('agent.llm.hybrid_generator.create_provider', lambda *args: provider)
    augmenter = LLMHypothesisAugmenter(LLMConfig(enable_fallback=False))
    with pytest.raises(RuntimeError):
        await augmenter.generate(FormalSpec(algorithm_type='HASH_TABLE', problem_statement='test', invariants=[], constraints=[], edge_cases=[]), '')


@pytest.mark.asyncio
async def test_ai_proposals_are_retained_but_never_falsely_certified(bus, monkeypatch, tmp_path):
    from agent.loop.audit_loop import AuditLoop
    from agent.schemas.hypothesis import AlgorithmTarget
    from audit_runner_enhanced import get_instance_factory
    monkeypatch.chdir(tmp_path)
    provider = Mock()
    # Actual augmenter validates and labels this response; only the HTTP boundary is replaced.
    provider.generate_structured = AsyncMock(return_value=Mock(hypotheses=[{
        'statement': 'Check a semantic property requiring an external clock',
        'formal_invariant': 'expired entries are absent',
        'test_strategy': 'Advance a simulated clock and inspect expiration',
        'hypothesis_type': 'SEMANTIC_INVARIANT', 'priority': 5, 'confidence': 0.8,
    }]))
    monkeypatch.setattr('agent.llm.hybrid_generator.create_provider', lambda *args: provider)
    loop = AuditLoop(target=AlgorithmTarget.HASH_TABLE,
        instance_factory=get_instance_factory(AlgorithmTarget.HASH_TABLE),
        formal_spec=FormalSpec(algorithm_type='HASH_TABLE', problem_statement='test', invariants=[], constraints=[], edge_cases=[]),
        llm_config=LLMConfig(provider=ProviderType.OMNIROUTE, enable_fallback=False),
        logger=Mock(), enable_hybrid=True, min_iterations=2, max_iterations=2)
    report = await loop.run_async()
    proposals = report.ai_proposals
    assert len(proposals) == 1, 'Repeated proposals must be deduplicated across iterations'
    assert proposals[0].status.value == 'INCONCLUSIVE'
    assert report.ai_generation_succeeded is True
    assert report.accepted_count == 2, 'Keep the deterministic baseline cases'
    events = bus.history(loop.run_id)
    proposal_events = [e for e in events if e.event_type == EventType.HYPOTHESIS_PROPOSED and e.details.get('source') == 'llm']
    assert len(proposal_events) == 1
    assert proposal_events[0].details['executed'] is False
    assert not any(e.event_type == EventType.VERIFICATION_CERTIFIED and
                   e.details.get('hypothesis_id') == proposals[0].id for e in events)


@pytest.mark.asyncio
async def test_401_remains_actionable_without_leaking_response(monkeypatch):
    import httpx
    from agent.llm.hybrid_generator import LLMHypothesisAugmenter
    from agent.llm.providers import OmniRouteProvider
    config = LLMConfig(provider=ProviderType.OMNIROUTE, enable_fallback=False, max_retries=0)
    provider = OmniRouteProvider(config, transport=httpx.MockTransport(
        lambda request: httpx.Response(401, text='PRIVATE-MARKER response body')))
    monkeypatch.setattr('agent.llm.hybrid_generator.create_provider', lambda *args: provider)
    try:
        with pytest.raises(RuntimeError) as error:
            await LLMHypothesisAugmenter(config).generate(
                FormalSpec(algorithm_type='HASH_TABLE', problem_statement='test', invariants=[], constraints=[], edge_cases=[]), '')
        assert '401' in str(error.value)
        assert 'PRIVATE-MARKER' not in str(error.value)
    finally:
        await provider.close()
