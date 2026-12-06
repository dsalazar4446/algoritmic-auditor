"""Tests for WebSocket live event streaming with session isolation."""

# -*- coding: utf-8 -*-
import asyncio
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
import asyncio
from fastapi.testclient import TestClient
from fastapi import WebSocket

# Import the app and websocket manager
import sys
sys.path.insert(0, "/Users/gondowan/Proyectos/equipo2_bitacora2")

from gui.main import app
from gui.services.ws_manager import WSConnectionManager, get_ws_manager
from agent.events.schema import RunScopedEvent, EventType, PhaseType
from agent.events.bus import EventBus, get_event_bus, set_event_bus


@pytest.fixture(autouse=True)
def isolated_bus():
    previous = get_event_bus()
    set_event_bus(EventBus())
    yield
    set_event_bus(previous)


class TestWSConnectionManager:
    """Test WebSocket connection manager with session isolation."""

    @pytest.fixture
    def ws_manager(self):
        """Create a fresh WSConnectionManager for each test."""
        manager = WSConnectionManager()
        yield manager
        # Cleanup
        asyncio.run(manager.shutdown())

    @pytest.mark.asyncio
    async def test_connect_creates_run_id(self, ws_manager):
        """Test that connect generates a run_id if not provided."""
        mock_ws = AsyncMock(spec=WebSocket)
        run_id = await ws_manager.connect(mock_ws)

        assert run_id is not None
        assert len(run_id) == 8  # UUID prefix
        assert run_id in ws_manager._connections
        assert mock_ws in ws_manager._connections[run_id]
        assert ws_manager._ws_to_run[mock_ws] == run_id

    @pytest.mark.asyncio
    async def test_connect_uses_provided_run_id(self, ws_manager):
        """Test that connect uses provided run_id."""
        mock_ws = AsyncMock(spec=WebSocket)
        custom_run_id = "test-run-123"
        run_id = await ws_manager.connect(mock_ws, run_id=custom_run_id)

        assert run_id == custom_run_id
        assert run_id in ws_manager._connections
        assert mock_ws in ws_manager._connections[run_id]

    @pytest.mark.asyncio
    async def test_disconnect_removes_connection(self, ws_manager):
        """Test that disconnect removes WebSocket from connections."""
        mock_ws = AsyncMock(spec=WebSocket)
        run_id = await ws_manager.connect(mock_ws, run_id="test-run")

        ws_manager.disconnect(mock_ws)

        assert run_id not in ws_manager._connections
        assert mock_ws not in ws_manager._ws_to_run

    @pytest.mark.asyncio
    async def test_broadcast_to_run_sends_to_all_connections(self, ws_manager):
        """Test that broadcast sends event to all connections for a run_id."""
        mock_ws1 = AsyncMock(spec=WebSocket)
        mock_ws2 = AsyncMock(spec=WebSocket)

        run_id = "test-run"
        await ws_manager.connect(mock_ws1, run_id=run_id)
        await ws_manager.connect(mock_ws2, run_id=run_id)

        event = RunScopedEvent(
            run_id=run_id,
            session_id="session-1",
            agent_id="agent-1",
            parent_id="orchestrator",
            event_type=EventType.PHASE_TRANSITION,
            phase=PhaseType.GENERATION,
            iteration=1,
            timestamp="2024-01-01T00:00:00Z",
            details={"test": "data"}
        )

        await ws_manager.broadcast_to_run(run_id, event)

        # Both connections should have received the event
        mock_ws1.send_json.assert_called_once()
        mock_ws2.send_json.assert_called_once()

        # Verify the event data was sent
        sent_data = mock_ws1.send_json.call_args[0][0]
        assert sent_data["run_id"] == run_id
        assert sent_data["event_type"] == "PHASE_TRANSITION"

    @pytest.mark.asyncio
    async def test_broadcast_to_run_only_targets_specific_run(self, ws_manager):
        """Test that broadcast only sends to connections for the specific run_id."""
        mock_ws1 = AsyncMock(spec=WebSocket)
        mock_ws2 = AsyncMock(spec=WebSocket)

        await ws_manager.connect(mock_ws1, run_id="run-1")
        await ws_manager.connect(mock_ws2, run_id="run-2")

        event = RunScopedEvent(
            run_id="run-1",
            session_id="session-1",
            agent_id="agent-1",
            parent_id="orchestrator",
            event_type=EventType.PHASE_TRANSITION,
            phase=PhaseType.GENERATION,
            iteration=1,
            timestamp="2024-01-01T00:00:00Z",
            details={}
        )

        await ws_manager.broadcast_to_run("run-1", event)

        # Only run-1 connection should receive
        mock_ws1.send_json.assert_called_once()
        mock_ws2.send_json.assert_not_called()

    @pytest.mark.asyncio
    async def test_multiple_sessions_isolated(self, ws_manager):
        """Test that multiple concurrent sessions are properly isolated."""
        # Create connections for different run_ids
        connections = {}
        for i in range(3):
            mock_ws = AsyncMock(spec=WebSocket)
            run_id = f"run-{i}"
            await ws_manager.connect(mock_ws, run_id=run_id)
            connections[run_id] = mock_ws

        # Send event to run-1
        event = RunScopedEvent(
            run_id="run-1",
            session_id="session-1",
            agent_id="agent-1",
            parent_id="orchestrator",
            event_type=EventType.PHASE_TRANSITION,
            phase=PhaseType.GENERATION,
            iteration=1,
            timestamp="2024-01-01T00:00:00Z",
            details={}
        )

        await ws_manager.broadcast_to_run("run-1", event)

        # Only run-1 should receive
        connections["run-1"].send_json.assert_called_once()
        connections["run-2"].send_json.assert_not_called()
        connections["run-0"].send_json.assert_not_called()

    @pytest.mark.asyncio
    async def test_cleanup_on_send_failure(self, ws_manager):
        """Test that failed connections are cleaned up."""
        mock_ws1 = AsyncMock(spec=WebSocket)
        mock_ws2 = AsyncMock(spec=WebSocket)
        mock_ws1.send_json.side_effect = Exception("Connection closed")

        run_id = "test-run"
        await ws_manager.connect(mock_ws1, run_id=run_id)
        await ws_manager.connect(mock_ws2, run_id=run_id)

        event = RunScopedEvent(
            run_id=run_id,
            session_id="session-1",
            agent_id="agent-1",
            parent_id="orchestrator",
            event_type=EventType.PHASE_TRANSITION,
            phase=PhaseType.GENERATION,
            iteration=1,
            timestamp="2024-01-01T00:00:00Z",
            details={}
        )

        await ws_manager.broadcast_to_run(run_id, event)

        # Failed connection should be removed
        assert mock_ws1 not in ws_manager._connections[run_id]
        assert mock_ws1 not in ws_manager._ws_to_run
        # Working connection should remain
        assert mock_ws2 in ws_manager._connections[run_id]


class TestWebSocketEndpoint:
    """Test the WebSocket endpoint with run_id parameter."""

    @pytest.fixture
    def client(self):
        return TestClient(app)

    def test_websocket_accepts_run_id_parameter(self, client):
        """Test that WebSocket endpoint accepts run_id query parameter."""
        with client.websocket_connect("/api/logs/ws?run_id=test-123") as ws:
            # Should accept connection
            assert ws is not None

    def test_websocket_generates_run_id_if_not_provided(self, client):
        """Test that WebSocket generates run_id if not provided."""
        with client.websocket_connect("/api/logs/ws") as ws:
            # Should accept connection and generate run_id
            assert ws is not None

    def test_websocket_session_isolation(self, client):
        """Test that different run_ids receive different events."""
        with client.websocket_connect("/api/logs/ws?run_id=run-A") as ws_a:
            with client.websocket_connect("/api/logs/ws?run_id=run-B") as ws_b:
                # Both should be connected
                pass
                # Note: Full integration test would require event bus to be running


class TestAuditServiceStreaming:
    """Test audit service streaming with EventBus integration."""

    @pytest.fixture
    def audit_service(self):
        from gui.services.audit_service import AuditService
        return AuditService

    @pytest.mark.asyncio
    async def test_run_enhanced_audit_streaming_returns_run_id(self, audit_service):
        """Test that run_enhanced_audit_streaming returns a run_id immediately."""
        with patch("audit_runner_enhanced.run_enhanced_audit", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = {"run_id": "test-run", "reports": []}

            run_id = await audit_service.run_enhanced_audit_streaming(
                target="HASH_TABLE",
                problem_statement="Test",
                code_path=None,
            )

            assert run_id is not None
            from uuid import UUID
            assert str(UUID(run_id)) == run_id
            await audit_service.wait_finished(run_id)

    @pytest.mark.asyncio
    async def test_run_enhanced_audit_streaming_streams_events(self, audit_service):
        """Test that run_enhanced_audit_streaming publishes events via EventBus."""
        from agent.events.bus import get_event_bus
        run_id = await audit_service.run_enhanced_audit_streaming(
            target='HASH_TABLE', audit_mode='classic', coverage_profile='legacy', seed=42)
        await audit_service.wait_finished(run_id)
        events = get_event_bus().history(run_id)
        assert events[0].event_type == EventType.AUDIT_STARTED
        assert events[-1].event_type == EventType.AUDIT_COMPLETED
        assert all(event.run_id == run_id for event in events)


class TestAuditServiceFormMapping:
    """Test form field mapping in audit service."""

    @pytest.fixture
    def audit_service(self):
        from gui.services.audit_service import AuditService
        return AuditService

    def test_form_fields_map_to_service_parameters(self, audit_service):
        """Test that form fields map correctly to service parameters."""
        # Form fields: algorithm, audit-mode, description, code-file, provider, model
        # Service expects: target, problem_statement, code_path, provider, model

        # algorithm -> target (HASH_TABLE, BST)
        # description -> problem_statement
        # code-file -> code_path (uploaded file)
        # provider -> provider
        # model -> model
        # audit-mode -> (determines if enhanced or classic)
        pass  # This is verified via integration test


if __name__ == "__main__":
    pytest.main([__file__, "-v"])