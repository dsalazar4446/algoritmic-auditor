# -*- coding: utf-8 -*-
"""
Tests para el EventBus.
TDD: Red-Green-Refactor.
"""
import pytest
import asyncio
from datetime import datetime, timezone


class TestEventBus:
    """Tests para EventBus."""

    @pytest.fixture
    def event_bus(self):
        """Crear un EventBus fresco para cada test."""
        from agent.events.bus import EventBus
        bus = EventBus()
        yield bus
        # Cleanup
        asyncio.run(bus.close())

    @pytest.mark.asyncio
    async def test_subscribe_returns_queue(self, event_bus):
        """subscribe debe retornar una queue."""
        queue = event_bus.subscribe("run-123")
        assert isinstance(queue, asyncio.Queue)

    @pytest.mark.asyncio
    async def test_publish_delivers_to_subscribers(self, event_bus):
        """publish debe entregar eventos a suscriptores del run_id."""
        from agent.events.schema import RunScopedEvent, EventType, PhaseType

        queue = event_bus.subscribe("run-123")

        event = RunScopedEvent(
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type=EventType.HYPOTHESIS_PROPOSED,
            session_id="session-1",
            run_id="run-123",
            agent_id="generator-1",
            parent_id="orchestrator",
            phase=PhaseType.GENERATION,
            iteration=1,
            details={"hypothesis_id": "H-001"}
        )

        count = await event_bus.publish(event)
        assert count == 1

        received = await queue.get()
        assert received.run_id == "run-123"
        assert received.event_type == EventType.HYPOTHESIS_PROPOSED
        assert received.details["hypothesis_id"] == "H-001"

    @pytest.mark.asyncio
    async def test_multiple_subscribers_receive_event(self, event_bus):
        """Múltiples suscriptores deben recibir el evento."""
        from agent.events.schema import RunScopedEvent, EventType, PhaseType

        queue1 = event_bus.subscribe("run-123")
        queue2 = event_bus.subscribe("run-123")

        event = RunScopedEvent(
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type=EventType.EXECUTION_COMPLETED,
            session_id="session-1",
            run_id="run-123",
            agent_id="executor-1",
            parent_id="orchestrator",
            phase=PhaseType.EXECUTION,
            iteration=1,
            details={"success": True}
        )

        count = await event_bus.publish(event)
        assert count == 2

        received1 = await queue1.get()
        received2 = await queue2.get()
        assert received1.run_id == "run-123"
        assert received2.run_id == "run-123"

    @pytest.mark.asyncio
    async def test_isolated_runs_do_not_cross(self, event_bus):
        """Runs aislados no deben cruzarse."""
        from agent.events.schema import RunScopedEvent, EventType, PhaseType

        queue_run1 = event_bus.subscribe("run-1")
        queue_run2 = event_bus.subscribe("run-2")

        event = RunScopedEvent(
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type=EventType.HYPOTHESIS_PROPOSED,
            session_id="session-1",
            run_id="run-1",
            agent_id="generator-1",
            parent_id="orchestrator",
            phase=PhaseType.GENERATION,
            iteration=1,
            details={}
        )

        count = await event_bus.publish(event)
        assert count == 1

        # run-1 debe recibir
        received = await queue_run1.get()
        assert received.run_id == "run-1"

        # run-2 no debe recibir nada (queue vacía)
        assert queue_run2.empty()

    @pytest.mark.asyncio
    async def test_unsubscribe_removes_queue(self, event_bus):
        """unsubscribe debe remover la queue."""
        from agent.events.schema import RunScopedEvent, EventType, PhaseType

        queue = event_bus.subscribe("run-123")
        event_bus.unsubscribe("run-123", queue)

        event = RunScopedEvent(
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type=EventType.HYPOTHESIS_PROPOSED,
            session_id="session-1",
            run_id="run-123",
            agent_id="generator-1",
            parent_id="orchestrator",
            phase=PhaseType.GENERATION,
            iteration=1,
            details={}
        )

        count = await event_bus.publish(event)
        assert count == 0
        assert queue.empty()

    @pytest.mark.asyncio
    async def test_get_subscriber_count(self, event_bus):
        """get_subscriber_count debe retornar el número correcto."""
        assert event_bus.get_subscriber_count("run-123") == 0

        q1 = event_bus.subscribe("run-123")
        assert event_bus.get_subscriber_count("run-123") == 1

        q2 = event_bus.subscribe("run-123")
        assert event_bus.get_subscriber_count("run-123") == 2

        event_bus.unsubscribe("run-123", q1)
        assert event_bus.get_subscriber_count("run-123") == 1

    @pytest.mark.asyncio
    async def test_has_subscribers(self, event_bus):
        """has_subscribers debe funcionar correctamente."""
        assert not event_bus.has_subscribers("run-123")

        q = event_bus.subscribe("run-123")
        assert event_bus.has_subscribers("run-123")

        event_bus.unsubscribe("run-123", q)
        assert not event_bus.has_subscribers("run-123")

    @pytest.mark.asyncio
    async def test_publish_without_run_id_broadcasts(self, event_bus):
        """publish sin run_id debe hacer broadcast a todos."""
        from agent.events.schema import EventSchema, EventType

        q1 = event_bus.subscribe("run-1")
        q2 = event_bus.subscribe("run-2")

        # EventSchema base sin run_id
        event = EventSchema(
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type=EventType.AUDIT_REPORT_EMITTED,
            session_id="session-1",
            iteration=1,
            details={"verdict": "ACEPTADO"}
        )

        count = await event_bus.publish(event)
        assert count == 2

        r1 = await q1.get()
        r2 = await q2.get()
        assert r1.event_type == EventType.AUDIT_REPORT_EMITTED
        assert r2.event_type == EventType.AUDIT_REPORT_EMITTED

    @pytest.mark.asyncio
    async def test_close_clears_all(self, event_bus):
        """close debe limpiar todo."""
        from agent.events.schema import RunScopedEvent, EventType, PhaseType

        q1 = event_bus.subscribe("run-1")
        q2 = event_bus.subscribe("run-2")

        await event_bus.close()

        assert not event_bus.has_subscribers("run-1")
        assert not event_bus.has_subscribers("run-2")
        assert event_bus.get_subscriber_count("run-1") == 0
        assert event_bus.get_subscriber_count("run-2") == 0


class TestGlobalEventBus:
    """Tests para el global event bus singleton."""

    def test_get_event_bus_returns_same_instance(self):
        """get_event_bus debe retornar la misma instancia."""
        from agent.events.bus import get_event_bus, set_event_bus, EventBus

        # Reset para test limpio
        set_event_bus(None)

        bus1 = get_event_bus()
        bus2 = get_event_bus()
        assert bus1 is bus2

        # Cleanup
        asyncio.run(bus1.close())
        set_event_bus(None)

    def test_set_event_bus_replaces_instance(self):
        """set_event_bus debe reemplazar la instancia."""
        from agent.events.bus import get_event_bus, set_event_bus, EventBus

        set_event_bus(None)
        bus1 = get_event_bus()

        bus2 = EventBus()
        set_event_bus(bus2)

        assert get_event_bus() is bus2

        asyncio.run(bus1.close())
        asyncio.run(bus2.close())
        set_event_bus(None)