"""Canonical report API and service lifetime, with no inference network."""
import asyncio
from pathlib import Path
import httpx
import pytest
from agent.events.bus import EventBus, get_event_bus, set_event_bus
from agent.events.schema import EventType
from agent.runs.registry import RunRegistry
from agent.schemas.run_types import AuditRunOptions
from gui.main import app
from gui.services.audit_service import AuditService


@pytest.fixture
def registry(monkeypatch, tmp_path):
    previous = get_event_bus()
    bus = EventBus()
    set_event_bus(bus)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr('agent.llm.config.ENV_FILE', tmp_path / 'missing')
    current = RunRegistry(bus)
    monkeypatch.setattr(AuditService, '_registry', current, raising=False)
    yield current
    set_event_bus(previous)


def client():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test')


@pytest.mark.asyncio
async def test_sync_and_stream_report_same_server_source(registry):
    async with client() as http:
        response = await http.post('/api/audit/enhanced', data=dict(target='HASH_TABLE', audit_mode='classic', coverage_profile='legacy', output_language='en', seed='42'))
        assert response.status_code == 200
        report = response.json()
        snapshot = (await http.get('/api/audit/runs/'+report['run_id']+'/report')).json()
        assert snapshot['report'] == report
        assert snapshot['options'] == dict(seed=42, output_language='en', coverage_profile='legacy')
        started = await http.post('/api/audit/enhanced/stream', data=dict(target='BST', audit_mode='classic', coverage_profile='legacy', seed='43'))
        run = started.json()['run_id']
        task = AuditService._tasks.get(run)
        if task: await task
        snapshot = (await http.get('/api/audit/runs/'+run+'/report')).json()
        assert snapshot['status'] == 'completed'
        terminal = registry.bus.history(run)[-1]
        assert terminal.details['report'] == snapshot['report']
        assert snapshot['report']['run_id'] == run
        assert (await http.get('/api/audit/runs/unknown/report')).status_code == 404


@pytest.mark.asyncio
async def test_report_available_during_run_and_early_failure(registry, monkeypatch):
    entered, release = asyncio.Event(), asyncio.Event()
    async def blocked(**kwargs):
        entered.set()
        await release.wait()
        raise RuntimeError('PRIVATE')
    monkeypatch.setattr('audit_runner_enhanced.run_enhanced_audit', blocked)
    run = await AuditService.run_enhanced_audit_streaming('BST', seed=42)
    await entered.wait()
    async with client() as http:
        response = await http.get('/api/audit/runs/'+run+'/report')
        assert response.status_code == 200
        assert response.json()['report'] is None
        task = AuditService._tasks[run]
        release.set()
        await task
        response = await http.get('/api/audit/runs/'+run+'/report')
        assert response.json()['status'] == 'failed'
        assert 'PRIVATE' not in response.text


@pytest.mark.asyncio
@pytest.mark.parametrize('route', ['/api/audit/enhanced', '/api/audit/enhanced/stream'])
@pytest.mark.parametrize('field,value', [('output_language','fr'), ('coverage_profile','deep'), ('seed','-1'), ('seed',str(2**64)), ('seed','1.0'), ('seed','+1')])
async def test_invalid_options_before_tempfile_or_task(registry, monkeypatch, route, field, value):
    async def forbidden(*args, **kwargs):
        pytest.fail('Invalid options must be rejected before preparing upload')
    monkeypatch.setattr('gui.main.prepare_upload', forbidden)
    async with client() as http:
        response = await http.post(route, data={'target':'BST', field:value}, files={'code_file':('context.py', b'pass')})
    assert response.status_code == 400
    assert not AuditService._tasks


@pytest.mark.asyncio
async def test_capacity_rejection_cleans_upload(registry, monkeypatch):
    registry.capacity = 1
    registry.reserve('held', 's', AuditRunOptions(seed=1))
    paths = []
    async def prepared(*args):
        path = Path('context.py')
        path.write_text('pass')
        paths.append(path)
        return str(path)
    monkeypatch.setattr('gui.main.prepare_upload', prepared)
    async with client() as http:
        response = await http.post('/api/audit/enhanced/stream', data={'target':'BST'})
    assert response.status_code == 409
    assert paths and not paths[0].exists()
    assert not AuditService._tasks


@pytest.mark.asyncio
async def test_cancel_immediately_after_start_has_one_terminal_and_no_upload(registry, monkeypatch):
    async def forbidden(**kwargs):
        pytest.fail('Cancelled before first step must not enter runner')
    monkeypatch.setattr('audit_runner_enhanced.run_enhanced_audit', forbidden)
    upload = Path('context.py')
    upload.write_text('# inert')
    run = await AuditService.run_enhanced_audit_streaming('BST', code_path=str(upload), cleanup_code=True)
    task = AuditService._tasks[run]
    assert AuditService.cancel(run)
    await asyncio.gather(task, return_exceptions=True)
    # Service exposes a finalization barrier, not an arbitrary time delay.
    await AuditService.wait_finished(run)
    assert not upload.exists()
    assert registry.get(run).status == 'cancelled'
    terminal = [e for e in registry.bus.history(run) if e.event_type in (EventType.AUDIT_COMPLETED, EventType.AUDIT_FAILED)]
    assert len(terminal) == 1 and terminal[0].details['reason_code'] == 'cancelled'
    assert run not in AuditService._tasks


@pytest.mark.asyncio
async def test_disconnect_does_not_cancel_run(registry, monkeypatch):
    from unittest.mock import AsyncMock
    from fastapi import WebSocket
    from gui.services.ws_manager import WSConnectionManager
    entered, release = asyncio.Event(), asyncio.Event()
    async def blocked(**kwargs):
        entered.set()
        await release.wait()
        raise RuntimeError('Synthetic failure')
    monkeypatch.setattr('audit_runner_enhanced.run_enhanced_audit', blocked)
    run = await AuditService.run_enhanced_audit_streaming('BST')
    manager = WSConnectionManager()
    socket = AsyncMock(spec=WebSocket)
    try:
        await manager.connect(socket, run)
        await entered.wait()
        manager.disconnect(socket)
        assert not AuditService._tasks[run].done()
        assert registry.get(run).status not in ('failed','cancelled','completed')
        release.set()
        await AuditService.wait_finished(run)
        assert registry.get(run).status == 'failed'
        assert registry.get(run).reason_code != 'cancelled'
    finally:
        release.set()
        await manager.shutdown()


@pytest.mark.asyncio
async def test_two_runs_do_not_share_reports_workers_or_language(registry):
    runs = await asyncio.gather(*[AuditService.run_enhanced_audit_streaming('BST', audit_mode='classic', coverage_profile='legacy', output_language=lang, seed=42) for lang in ('es','en')])
    for run in runs: await AuditService.wait_finished(run)
    a,b = [registry.get(run) for run in runs]
    assert a.output_language == 'es' and b.output_language == 'en'
    assert a.report.run_id != b.report.run_id
    assert a.report.base_report.summary != b.report.base_report.summary
    assert a.workers == b.workers == []
    assert set(s.step_id for s in a.steps).isdisjoint(s.step_id for s in b.steps)
