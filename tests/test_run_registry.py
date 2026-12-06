import pytest
from agent.events.bus import EventBus
from agent.events.schema import create_run_scoped_event, EventType, PhaseType


def registry(capacity=100):
    from agent.runs.registry import RunRegistry
    return RunRegistry(EventBus(), capacity=capacity)


def reserve(r, key):
    from agent.schemas.audit_run import AuditRunOptions
    r.reserve(key, 's', AuditRunOptions(seed=1))


def test_full_active_registry_rejects_before_start():
    from agent.runs.registry import RunCapacityError
    r = registry()
    for i in range(100):
        reserve(r, str(i))
    with pytest.raises(RunCapacityError):
        reserve(r, 'overflow')
    assert r.get('overflow') is None
    assert r.bus.history('overflow') is None
    with pytest.raises(ValueError):
        reserve(r, '0')


@pytest.mark.asyncio
async def test_evicts_oldest_finished_snapshot_and_events_together():
    r = registry(3)
    for key in ('a', 'b', 'active'):
        reserve(r, key)
    for key in ('a', 'b'):
        r.finish(key, 'completed', None)
    r.get('a')
    reserve(r, 'new')
    assert r.get('b') is None
    assert r.bus.history('b') is None
    assert r.get('active') is not None
    for i in range(105):
        await r.bus.publish(event('unmanaged-' + str(i)))
    assert r.bus.history('active') == []


def event(key, type=EventType.AGENT_STARTED):
    return create_run_scoped_event(type, 's', key, 'worker', 'elephant-'+key, PhaseType.GENERATION)


def step(key='a', id='step', status='running'):
    from agent.schemas.audit_run import AuditStepRecord
    return AuditStepRecord(step_id=id, run_id=key, phase='generation', sequence=1, agent_id='worker', parent_id='elephant-'+key, kind='llm', status=status, message_code='status.running', message='Running')


@pytest.mark.asyncio
async def test_registry_is_independent_of_client_history():
    r = registry()
    reserve(r, 'a')
    q = r.bus.subscribe('a')
    await r.publish_step(step(), event('a'))
    announced = await q.get()
    assert announced.details['step_id'] == 'step'
    assert r.get('a').steps[0].status == 'running'
    for i in range(10001):
        await r.bus.publish(event('a'))
    assert len(r.bus.history('a')) == 10000
    copy = r.get('a')
    copy.steps.clear()
    assert len(r.get('a').steps) == 1


@pytest.mark.asyncio
async def test_terminal_freezes_work_but_allows_delivery_event():
    r = registry()
    reserve(r, 'a')
    await r.publish_step(step(status='completed'), event('a', EventType.AGENT_COMPLETED))
    r.finish('a', 'cancelled', 'cancelled')
    r.finish('a', 'completed', None)
    assert r.get('a').status == 'cancelled'
    with pytest.raises(ValueError):
        await r.publish_step(step(id='late'), event('a'))
    await r.bus.publish(event('a', EventType.AUDIT_FAILED))
    assert len(r.get('a').steps) == 1


def test_cancel_before_coroutine_starts_retains_snapshot():
    r = registry()
    reserve(r, 'a')
    r.finish('a', 'cancelled', 'cancelled')
    assert r.get('a').report is None
    assert r.get('a').reason_code == 'cancelled'
