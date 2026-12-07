"""WebSocket Connection Manager for Real-time Event Streaming.

Manages WebSocket connections with session isolation - each client
subscribes to events for a specific run_id and receives only those events.
"""
import asyncio
import uuid
from typing import Dict, List, Optional, Set
from collections import defaultdict

from fastapi import WebSocket

from agent.events.bus import get_event_bus
from agent.events.schema import RunScopedEvent, EventType, PhaseType


class WSConnectionManager:
    """Manages WebSocket connections with run_id-based isolation.

    Each WebSocket client connects with a specific run_id and receives
    only events for that run. Supports multiple concurrent audit sessions.
    """

    def __init__(self):
        # run_id -> Set of WebSocket connections
        self._connections: Dict[str, Set[WebSocket]] = defaultdict(set)
        # WebSocket -> run_id mapping for cleanup
        self._ws_to_run: Dict[WebSocket, str] = {}
        # Background task for event subscription
        self._subscriber_task: Optional[asyncio.Task] = None
        self._event_bus = get_event_bus()
        self._queue = None
        self._last_sequence = {}
        self._send_locks = {}

    async def connect(self, websocket: WebSocket, run_id: Optional[str] = None) -> str:
        """Accept a WebSocket connection and associate it with a run_id.

        If run_id is not provided, a new one is generated.
        """
        await websocket.accept()

        if run_id is None:
            run_id = str(uuid.uuid4())[:8]

        self._connections[run_id].add(websocket)
        self._ws_to_run[websocket] = run_id

        # Register synchronously so events cannot race the subscriber task.
        if self._subscriber_task is None or self._subscriber_task.done():
            self._queue = self._event_bus.subscribe()
            self._subscriber_task = asyncio.create_task(self._subscribe_to_events())
        self._last_sequence[websocket] = 0
        lock = self._send_locks[websocket] = asyncio.Lock()
        try:
            async with lock:
                for event in self._event_bus.history(run_id) or []:
                    await websocket.send_json(event.model_dump(mode="json"))
                    self._last_sequence[websocket] = event.sequence
        except BaseException:
            self.disconnect(websocket)
            raise
        return run_id

    def disconnect(self, websocket: WebSocket) -> None:
        """Remove a WebSocket connection."""
        self._last_sequence.pop(websocket, None)
        self._send_locks.pop(websocket, None)
        run_id = self._ws_to_run.pop(websocket, None)
        if run_id and run_id in self._connections:
            self._connections[run_id].discard(websocket)
            if not self._connections[run_id]:
                del self._connections[run_id]

    async def broadcast_to_run(self, run_id: str, event: RunScopedEvent) -> None:
        """Broadcast an event to all WebSocket connections for a run_id."""
        if run_id not in self._connections:
            return

        # Convert event to JSON-serializable dict
        event_data = event.model_dump(mode="json")

        # Send to all connected clients for this run
        disconnected = set()
        for ws in tuple(self._connections[run_id]):
            try:
                lock = self._send_locks.get(ws)
                if lock is None:
                    continue
                async with lock:
                    if ws not in self._ws_to_run:
                        continue
                    if event.sequence and event.sequence <= self._last_sequence.get(ws, 0):
                        continue
                    await ws.send_json(event_data)
                    self._last_sequence[ws] = event.sequence
            except Exception:
                disconnected.add(ws)

        # Clean up disconnected clients
        for ws in disconnected:
            self.disconnect(ws)

    async def _subscribe_to_events(self) -> None:
        """Subscribe to EventBus and forward events to WebSocket clients."""
        # Subscribe to all events from the event bus (global subscription)
        queue = self._queue

        try:
            while True:
                event = await queue.get()
                if event is None:
                    break

                # Only forward events that have a run_id (skip orchestrator-only events)
                if getattr(event, 'run_id', None):
                    await self.broadcast_to_run(event.run_id, event)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            print(f"WebSocket event subscriber error: {e}")
        finally:
            self._event_bus.unsubscribe(None, queue)

    async def shutdown(self) -> None:
        """Clean shutdown - close all connections and cancel subscriber."""
        if self._subscriber_task and not self._subscriber_task.done():
            self._subscriber_task.cancel()
            try:
                await self._subscriber_task
            except asyncio.CancelledError:
                pass

        # Close all WebSocket connections
        for run_id, connections in self._connections.items():
            for ws in connections:
                try:
                    await ws.close()
                except Exception:
                    pass
        self._connections.clear()
        self._ws_to_run.clear()


# Global singleton
_ws_manager: Optional[WSConnectionManager] = None


def get_ws_manager() -> WSConnectionManager:
    """Get the global WebSocket connection manager."""
    global _ws_manager
    if _ws_manager is None:
        _ws_manager = WSConnectionManager()
    return _ws_manager