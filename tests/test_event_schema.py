# -*- coding: utf-8 -*-
"""
Tests para el contrato de eventos (EventSchema) y RunScopedEvent.
TDD: Red-Green-Refactor.
"""
import pytest
from pydantic import ValidationError
from datetime import datetime, timezone


class TestEventSchema:
    """Tests para EventSchema Pydantic model."""

    def test_event_schema_validates_required_fields(self):
        """EventSchema debe validar campos requeridos."""
        from agent.events.schema import EventSchema, RunScopedEvent

        # Evento mínimo válido
        event = EventSchema(
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type="HYPOTHESIS_PROPOSED",
            session_id="test-session-123",
            iteration=1,
            details={"hypothesis_id": "H-001"}
        )
        assert event.event_type == "HYPOTHESIS_PROPOSED"
        assert event.session_id == "test-session-123"
        assert event.iteration == 1

    def test_event_schema_requires_event_type(self):
        """EventSchema debe requerir event_type."""
        from agent.events.schema import EventSchema

        with pytest.raises(ValidationError) as exc:
            EventSchema(
                timestamp=datetime.now(timezone.utc).isoformat(),
                session_id="test-session-123",
                iteration=1,
                details={}
            )
        assert "event_type" in str(exc.value)

    def test_event_schema_requires_session_id(self):
        """EventSchema debe requerir session_id."""
        from agent.events.schema import EventSchema

        with pytest.raises(ValidationError) as exc:
            EventSchema(
                timestamp=datetime.now(timezone.utc).isoformat(),
                event_type="TEST_EVENT",
                iteration=1,
                details={}
            )
        assert "session_id" in str(exc.value)

    def test_run_scoped_event_includes_run_fields(self):
        """RunScopedEvent debe incluir run_id, agent_id, parent_id, phase."""
        from agent.events.schema import RunScopedEvent

        event = RunScopedEvent(
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type="AGENT_STARTED",
            session_id="test-session-123",
            iteration=1,
            run_id="run-456",
            agent_id="generator-agent-001",
            parent_id="orchestrator-000",
            phase="generation",
            details={"hypothesis_id": "H-001"}
        )
        assert event.run_id == "run-456"
        assert event.agent_id == "generator-agent-001"
        assert event.parent_id == "orchestrator-000"
        assert event.phase == "generation"

    def test_run_scoped_event_requires_run_id(self):
        """RunScopedEvent debe requerir run_id."""
        from agent.events.schema import RunScopedEvent

        with pytest.raises(ValidationError) as exc:
            RunScopedEvent(
                timestamp=datetime.now(timezone.utc).isoformat(),
                event_type="TEST_EVENT",
                session_id="test-session-123",
                iteration=1,
                agent_id="test-agent",
                parent_id="orchestrator",
                phase="test",
                details={}
            )
        assert "run_id" in str(exc.value)

    def test_run_scoped_event_requires_agent_id(self):
        """RunScopedEvent debe requerir agent_id."""
        from agent.events.schema import RunScopedEvent

        with pytest.raises(ValidationError) as exc:
            RunScopedEvent(
                timestamp=datetime.now(timezone.utc).isoformat(),
                event_type="TEST_EVENT",
                session_id="test-session-123",
                iteration=1,
                run_id="run-456",
                parent_id="orchestrator",
                phase="test",
                details={}
            )
        assert "agent_id" in str(exc.value)

    def test_run_scoped_event_requires_parent_id(self):
        """RunScopedEvent debe requerir parent_id."""
        from agent.events.schema import RunScopedEvent

        with pytest.raises(ValidationError) as exc:
            RunScopedEvent(
                timestamp=datetime.now(timezone.utc).isoformat(),
                event_type="TEST_EVENT",
                session_id="test-session-123",
                iteration=1,
                run_id="run-456",
                agent_id="test-agent",
                phase="test",
                details={}
            )
        assert "parent_id" in str(exc.value)

    def test_run_scoped_event_requires_phase(self):
        """RunScopedEvent debe requerir phase."""
        from agent.events.schema import RunScopedEvent

        with pytest.raises(ValidationError) as exc:
            RunScopedEvent(
                timestamp=datetime.now(timezone.utc).isoformat(),
                event_type="TEST_EVENT",
                session_id="test-session-123",
                iteration=1,
                run_id="run-456",
                agent_id="test-agent",
                parent_id="orchestrator",
                details={}
            )
        assert "phase" in str(exc.value)

    def test_run_scoped_event_phase_enum_validates(self):
        """RunScopedEvent phase debe validar valores permitidos."""
        from agent.events.schema import RunScopedEvent

        # Fases válidas del GEE (6 fases)
        valid_phases = ["specification", "generation", "execution", "verification", "root_cause", "evidence"]
        for phase in valid_phases:
            event = RunScopedEvent(
                timestamp=datetime.now(timezone.utc).isoformat(),
                event_type="PHASE_TRANSITION",
                session_id="test-session-123",
                iteration=1,
                run_id="run-456",
                agent_id="test-agent",
                parent_id="orchestrator",
                phase=phase,
                details={}
            )
            assert event.phase == phase

        # Fase inválida
        with pytest.raises(ValidationError) as exc:
            RunScopedEvent(
                timestamp=datetime.now(timezone.utc).isoformat(),
                event_type="PHASE_TRANSITION",
                session_id="test-session-123",
                iteration=1,
                run_id="run-456",
                agent_id="test-agent",
                parent_id="orchestrator",
                phase="invalid_phase",
                details={}
            )
        assert "phase" in str(exc.value)


class TestEventTypes:
    """Tests para tipos de eventos conocidos."""

    @pytest.mark.parametrize("event_type", [
        "HYPOTHESIS_PROPOSED",
        "EXECUTION_COMPLETED",
        "VERIFICATION_CERTIFIED",
        "ROOT_CAUSE_ANALYSIS_FAILED",
        "AUDIT_REPORT_EMITTED",
        "AGENT_STARTED",
        "AGENT_COMPLETED",
        "AGENT_FAILED",
        "PHASE_TRANSITION",
    ])
    def test_known_event_types_accepted(self, event_type):
        """Tipos de eventos conocidos deben ser aceptados."""
        from agent.events.schema import EventSchema

        event = EventSchema(
            timestamp=datetime.now(timezone.utc).isoformat(),
            event_type=event_type,
            session_id="test-session-123",
            iteration=1,
            details={}
        )
        assert event.event_type == event_type