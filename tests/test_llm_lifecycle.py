"""Exercise real consumers/HTTP clients, replacing only HTTP transport."""
import asyncio
import json
from pathlib import Path
import httpx
import pytest
from agent.llm import config as config_module
from agent.llm.config import LLMConfig
from agent.llm.providers import OmniRouteProvider
from agent.llm.problem_engine import ProblemStatementEngine
from agent.llm.hybrid_generator import LLMHypothesisAugmenter
from agent.llm.root_cause_analyzer import RootCauseAnalyzer
from agent.schemas.formal_spec import get_default_spec, AlgorithmTarget


@pytest.fixture
def config(monkeypatch):
    monkeypatch.setattr(config_module, 'ENV_FILE', Path('/nonexistent/goldfish-test-env'))
    return LLMConfig(provider='omniroute', omniroute_api_key='', enable_fallback=False, max_retries=0)


def provider(config, handler):
    result = OmniRouteProvider(config)
    result._client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url='http://synthetic.invalid')
    return result


@pytest.mark.asyncio
async def test_injected_provider_is_not_closed_by_consumer(config):
    p = provider(config, lambda request: httpx.Response(200, json={'choices':[{'message':{'content':get_default_spec(AlgorithmTarget.BST).model_dump_json()}}]}))
    engine = ProblemStatementEngine(config, provider=p, output_language='en')
    await engine.extract('A binary search tree', expected_target=AlgorithmTarget.BST)
    await engine.close()
    assert not p._client.is_closed
    await p.close()
    await p.close()
    assert p._client.is_closed


@pytest.mark.asyncio
@pytest.mark.parametrize('outcome', ['success', 'failure', 'cancel'])
async def test_owned_consumer_closes_on_success_failure_and_cancel(config, monkeypatch, outcome):
    entered = asyncio.Event()
    async def handler(request):
        entered.set()
        if outcome == 'cancel':
            await asyncio.Event().wait()
        if outcome == 'failure':
            return httpx.Response(500, text='private')
        return httpx.Response(200, json={'choices':[{'message':{'content': get_default_spec(AlgorithmTarget.BST).model_dump_json()}}]})
    p = provider(config, handler)
    monkeypatch.setattr('agent.llm.problem_engine.create_provider', lambda *args: p)
    engine = ProblemStatementEngine(config)
    task = asyncio.create_task(engine.extract('BST', expected_target=AlgorithmTarget.BST))
    await entered.wait()
    if outcome == 'cancel':
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    elif outcome == 'failure':
        with pytest.raises(Exception):
            await task
    else:
        await task
    assert p._client.is_closed


@pytest.mark.asyncio
async def test_auto_closes_selected_and_discarded_candidates(config, monkeypatch):
    from agent.llm.providers import AutoProvider
    import agent.llm.providers as module
    a = provider(config, lambda r: httpx.Response(503))
    b = provider(config, lambda r: httpx.Response(200, json={'data':[]}))
    monkeypatch.setattr(module, 'OllamaProvider', lambda *args: a)
    monkeypatch.setattr(module, 'OmniRouteProvider', lambda *args: b)
    auto = AutoProvider(config)
    await auto.health_check()
    await auto.close()
    await auto.close()
    assert a._client.is_closed and b._client.is_closed


def test_language_is_static_system_policy_for_all_tasks(config):
    from agent.llm.prompts import build_system_prompt
    for stage in ('problem_engine', 'hybrid_generator', 'root_cause', 'audit_report'):
        assert 'English' in build_system_prompt(stage, 'en')
        assert 'español' in build_system_prompt(stage, 'es')
    assert config.model_copy(update={'audit_report_model':'chosen'}).get_task_model_override('audit_report') == 'chosen'
