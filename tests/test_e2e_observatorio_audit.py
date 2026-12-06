"""Integration regressions: real bus, service, runner and HTTP report transport."""
import asyncio
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi import WebSocket
from fastapi.testclient import TestClient

from agent.events.bus import EventBus, get_event_bus, set_event_bus
from agent.events.schema import EventType, PhaseType, create_run_scoped_event
from gui.services.audit_service import AuditService
from gui.services.ws_manager import WSConnectionManager


@pytest.fixture
def bus():
    previous = get_event_bus()
    current = EventBus()
    set_event_bus(current)
    yield current
    set_event_bus(previous)


def event(run="one"):
    return create_run_scoped_event(EventType.PHASE_TRANSITION, "session", run,
                                   "orchestrator", "", PhaseType.GENERATION)


@pytest.mark.asyncio
async def test_bus_reaches_websocket_without_cross_run_events(bus):
    manager = WSConnectionManager()
    a, b = AsyncMock(spec=WebSocket), AsyncMock(spec=WebSocket)
    try:
        await manager.connect(a, "one")
        await manager.connect(b, "two")
        await bus.publish(event())
        for _ in range(10):
            await asyncio.sleep(0)
        assert [call.args[0]["run_id"] for call in a.send_json.call_args_list] == ["one"]
        assert not b.send_json.call_args_list
    finally:
        await manager.shutdown()


@pytest.mark.asyncio
async def test_late_websocket_receives_retained_events(bus):
    await bus.publish(event())
    manager = WSConnectionManager()
    ws = AsyncMock(spec=WebSocket)
    try:
        await manager.connect(ws, "one")
        assert [call.args[0]["run_id"] for call in ws.send_json.call_args_list] == ["one"]
    finally:
        await manager.shutdown()


@pytest.mark.asyncio
async def test_real_classic_runs_have_correlated_phases_and_reports(bus, tmp_path, monkeypatch):
    # No external model is needed: classic still drives real Generator/Executor/Evaluator.
    monkeypatch.chdir(tmp_path)
    qa, qb = bus.subscribe("run-a"), bus.subscribe("run-b")
    await asyncio.gather(*[
        AuditService.run_enhanced_audit_streaming(target=target, audit_mode="classic",
                                                 run_id=run, session_id="session")
        for target, run in [("HASH_TABLE", "run-a"), ("BST", "run-b")]
    ])

    async def collect(queue):
        events = []
        async with asyncio.timeout(15):
            while True:
                item = await queue.get()
                events.append(item)
                if item.event_type in (EventType.AUDIT_COMPLETED, EventType.AUDIT_FAILED):
                    return events

    streams = await asyncio.gather(collect(qa), collect(qb))
    for run, events in zip(("run-a", "run-b"), streams):
        assert events[-1].event_type == EventType.AUDIT_COMPLETED, events[-1].details
        assert {e.run_id for e in events} == {run}
        assert {e.session_id for e in events} == {"session"}
        assert {e.phase.value for e in events} == {
            "specification", "generation", "execution", "verification", "root_cause", "evidence"
        }
        assert any(e.event_type == EventType.EXECUTION_COMPLETED for e in events)
        assert not any(e.agent_id.startswith('goldfish-') for e in events)
        assert len({e.event_id for e in events}) == len(events), "Events must not be double-published"
        report = events[-1].details["report"]
        assert report["base_report"]["iterations_count"] >= 2
        assert report["base_report"]["session_id"] == "session"
        assert report["formal_spec"]["algorithm_type"] in ("HASH_TABLE", "BST")
        # Classic deliberately skips LLM generation, without inventing a worker.
        generation = next(e for e in events if e.phase == PhaseType.GENERATION)
        assert generation.details.get('step_id')
        assert report['base_report']['ai_generation_succeeded'] is False


@pytest.mark.asyncio
async def test_failed_and_cancelled_runs_release_uploads(bus, monkeypatch, tmp_path):
    import audit_runner_enhanced
    started = asyncio.Event()

    async def runner(**kwargs):
        started.set()
        if kwargs['target'].value == 'BST':
            raise RuntimeError('LLM unavailable')
        await asyncio.Event().wait()

    monkeypatch.setattr(audit_runner_enhanced, 'run_enhanced_audit', runner)
    for target, run in [('BST', 'failed'), ('HASH_TABLE', 'cancelled')]:
        started.clear()
        path = tmp_path / (run + '.py')
        path.write_text('# context only')
        queue = bus.subscribe(run)
        await AuditService.run_enhanced_audit_streaming(
            target=target, run_id=run, code_path=str(path), cleanup_code=True)
        await asyncio.wait_for(started.wait(), 2)
        if run == 'cancelled':
            assert AuditService.cancel(run)
        async with asyncio.timeout(2):
            while (item := await queue.get()).event_type != EventType.AUDIT_FAILED:
                pass
        for _ in range(5):
            await asyncio.sleep(0)
        assert not path.exists()
        assert item.details['error']
        assert run not in AuditService._tasks


@pytest.mark.asyncio
async def test_immediate_cancellation_finalizes_before_runner_start(bus, tmp_path):
    path = tmp_path / 'context.py'
    path.write_text('# context')
    run = await AuditService.run_enhanced_audit_streaming(
        target='BST', code_path=str(path), cleanup_code=True)
    assert AuditService.cancel(run)
    task = AuditService._tasks[run]
    await asyncio.gather(task, return_exceptions=True)
    for _ in range(5):
        await asyncio.sleep(0)
    assert not path.exists()
    assert bus.history(run)[-1].event_type == EventType.AUDIT_FAILED


@pytest.mark.asyncio
async def test_replay_and_live_are_serialized_per_socket(bus):
    await bus.publish(event())
    await bus.publish(event())
    held, release, delivered = asyncio.Event(), asyncio.Event(), []

    async def send(data):
        if data['sequence'] == 1:
            held.set()
            await release.wait()
        delivered.append(data['sequence'])

    manager = WSConnectionManager()
    ws = AsyncMock(spec=WebSocket)
    ws.send_json.side_effect = send
    connecting = asyncio.create_task(manager.connect(ws, 'one'))
    try:
        await held.wait()
        await bus.publish(event())
        for _ in range(5):
            await asyncio.sleep(0)
        release.set()
        await connecting
        for _ in range(10):
            await asyncio.sleep(0)
        assert delivered == [1, 2, 3]
        assert manager._last_sequence[ws] == 3
    finally:
        release.set()
        await manager.shutdown()


@pytest.mark.asyncio
async def test_optional_root_cause_failure_preserves_deterministic_report(bus):
    from unittest.mock import Mock, patch
    from agent.loop.audit_loop import AuditLoop
    from agent.schemas.hypothesis import AlgorithmTarget
    from agent.schemas.formal_spec import FormalSpec
    from agent.llm.config import LLMConfig, ProviderType
    from audit_runner_enhanced import get_instance_factory

    loop = AuditLoop(
        target=AlgorithmTarget.HASH_TABLE,
        instance_factory=get_instance_factory(AlgorithmTarget.HASH_TABLE, True, 'M2'),
        is_mutant=True, mutant_id='M2', min_iterations=2, max_iterations=2,
        formal_spec=FormalSpec(algorithm_type='HASH_TABLE', problem_statement='test',
                               invariants=[], constraints=[], edge_cases=[]),
        llm_config=LLMConfig(provider=ProviderType.OLLAMA, enable_fallback=False),
        logger=Mock(), enable_hybrid=True,
    )
    loop.generator_agent.enable_hybrid = False
    provider = Mock()
    provider.generate_structured = AsyncMock(side_effect=RuntimeError('provider unavailable'))
    with patch('agent.llm.root_cause_analyzer.create_provider', return_value=provider):
        report = await loop.run_with_root_cause_analysis()
    assert report.base_report.iterations_count == 2
    assert report.base_report.findings
    assert report.root_cause_analyses == []
    assert any(e.event_type == EventType.ROOT_CAUSE_ANALYSIS_FAILED for e in bus.history(loop.run_id))


def test_root_serves_observatorio_and_unknown_run_is_404(bus):
    from gui.main import app
    with TestClient(app) as client:
        assert 'data-proposal="Comando estelar"' in client.get("/").text
        assert client.get("/api/audit/runs/missing/events").status_code == 404


@pytest.mark.asyncio
async def test_history_supports_polling_after_sequence_without_leaking(bus):
    await bus.publish(event("one"))
    await bus.publish(event("two"))
    await bus.publish(event("one"))
    from gui.main import app
    import httpx
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/audit/runs/one/events?after=1")
        assert response.status_code == 200
        payload = response.json()
        assert len(payload["events"]) == 1
        assert payload["events"][0]["run_id"] == "one"
        assert payload["events"][0]["sequence"] == 2


@pytest.mark.asyncio
async def test_stream_upload_survives_until_runner_finishes(bus, monkeypatch):
    import audit_runner_enhanced
    from gui.main import app
    import httpx
    observed = []
    finished = asyncio.Event()

    async def delayed_runner(**kwargs):
        await asyncio.sleep(0)
        path = Path(kwargs["code_path"])
        observed.append((path, path.read_text()))
        finished.set()
        return {"base_report": {"findings": [], "iterations_count": 2}}

    monkeypatch.setattr(audit_runner_enhanced, "run_enhanced_audit", delayed_runner)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/api/audit/enhanced/stream", data={"target": "BST"},
                                     files={"code_file": ("sample.py", b"# analysis only")})
        assert response.status_code == 200
        await asyncio.wait_for(finished.wait(), 2)
        for _ in range(5):
            await asyncio.sleep(0)
    assert observed[0][1] == "# analysis only"
    assert not observed[0][0].exists()
