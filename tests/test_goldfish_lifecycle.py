import asyncio
from pathlib import Path
import httpx
import pytest
from agent.events.bus import EventBus
from agent.runs.registry import RunRegistry
from agent.schemas.audit_run import AuditRunOptions
from agent.llm.config import LLMConfig
from agent.llm.providers import OmniRouteProvider
from agent.llm.problem_engine import ProblemStatementEngine
from agent.schemas.formal_spec import get_default_spec, AlgorithmTarget


@pytest.fixture
def config(monkeypatch):
    monkeypatch.setattr('agent.llm.config.ENV_FILE', Path('/nonexistent/env'))
    return LLMConfig(provider='omniroute', enable_fallback=False, timeout_seconds=1, max_retries=0)


def worker(config, registry, number=1, provider_factory=None):
    from agent.agents.goldfish import GoldfishTask, GoldfishWorker
    task = GoldfishTask(task_id=f't{number}', worker_id=f'w{number}', run_id='r', session_id='s', parent_id='elephant-r', task_kind='specification', phase='specification', output_language='en', input_summary={'target':'BST'})
    return GoldfishWorker(task, config, registry, provider_factory)


def retained():
    registry = RunRegistry(EventBus())
    registry.reserve('r', 's', AuditRunOptions(output_language='en', seed=1))
    return registry


@pytest.mark.asyncio
async def test_new_worker_real_call_distinct_context_and_single_terminal(config):
    r = retained()
    requests = []
    clients = []
    def factory():
        p = OmniRouteProvider(config)
        def handle(request):
            requests.append(request.content)
            return httpx.Response(200, json={'choices':[{'message':{'content':get_default_spec(AlgorithmTarget.BST).model_dump_json()}}]})
        p._client = httpx.AsyncClient(transport=httpx.MockTransport(handle), base_url='http://synthetic.invalid')
        clients.append(p._client)
        return p
    for index in (1, 2):
        w = worker(config, r, index, factory)
        async def operation(p):
            assert r.get('r').workers[-1].status == 'running'
            engine = ProblemStatementEngine(config, provider=p, output_language='en')
            return await engine.extract('BST ' + str(index), expected_target=AlgorithmTarget.BST)
        await w.run(operation, lambda result: result)
        assert w.task is None and w.provider_factory is None
    snapshot = r.get('r')
    assert [w.worker_id for w in snapshot.workers] == ['w1','w2']
    assert all(w.parent_id == 'elephant-r' and w.status == 'completed' for w in snapshot.workers)
    assert all(c.is_closed for c in clients)
    assert len(requests) == 2 and requests[0] != requests[1]
    events = r.bus.history('r')
    assert [e.event_type.value for e in events] == ['TASK_DELEGATED','AGENT_STARTED','AGENT_COMPLETED'] * 2


@pytest.mark.asyncio
async def test_worker_reuse_rejected_without_call(config):
    r = retained()
    class Resource:
        async def close(self): pass
    w = worker(config, r, provider_factory=Resource)
    async def operation(p): return 42
    assert await w.run(operation, lambda result: result) == 42
    with pytest.raises(RuntimeError):
        await w.run(operation, lambda result: result)
    assert len(r.get('r').workers) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize('mode', ['timeout','cancel','validation','cleanup'])
async def test_timeout_cancel_and_cleanup_failure_have_one_terminal(config, mode):
    r = retained()
    entered = asyncio.Event()
    closed = []
    class Resource:
        async def close(self):
            closed.append(True)
            if mode == 'cleanup': raise RuntimeError('PRIVATE cleanup')
    w = worker(config, r, provider_factory=Resource)
    async def operation(p):
        entered.set()
        if mode in ('cancel','timeout'): await asyncio.Event().wait()
        return 7
    def validate(result):
        if mode == 'validation': raise ValueError('PRIVATE rejected')
        return result
    task = asyncio.create_task(w.run(operation, validate))
    await entered.wait()
    if mode == 'cancel': task.cancel()
    if mode == 'cleanup':
        assert await task == 7
    else:
        with pytest.raises((TimeoutError, asyncio.CancelledError, ValueError)):
            await task
    assert closed == [True]
    snapshot = r.get('r')
    assert snapshot.workers[0].status == ('completed' if mode == 'cleanup' else 'cancelled' if mode == 'cancel' else 'failed')
    assert snapshot.steps[0].cleanup_warnings == (['provider_cleanup_failed'] if mode == 'cleanup' else [])
    assert 'PRIVATE' not in snapshot.model_dump_json()
    assert len([e for e in r.bus.history('r') if e.event_type.value in ('AGENT_COMPLETED','AGENT_FAILED','AGENT_CANCELLED')]) == 1


@pytest.mark.asyncio
async def test_repeated_cancel_waits_for_cleanup(config):
    r = retained()
    started = asyncio.Event()
    closing = asyncio.Event()
    release = asyncio.Event()
    class Resource:
        async def close(self):
            closing.set()
            await release.wait()
    w = worker(config, r, provider_factory=Resource)
    async def operation(p):
        started.set()
        await asyncio.Event().wait()
    t = asyncio.create_task(w.run(operation, lambda x:x))
    await started.wait()
    t.cancel()
    await closing.wait()
    t.cancel()
    await asyncio.sleep(0)
    assert r.get('r').workers[0].status == 'running'
    release.set()
    with pytest.raises(asyncio.CancelledError): await t
    assert r.get('r').workers[0].status == 'cancelled'
