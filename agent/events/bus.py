"""Event bus for real-time event distribution in the Hybrid Algorithmic Auditor."""
import asyncio
from collections import defaultdict, OrderedDict, deque
from typing import Callable, Dict, List, Optional, Set
from .schema import RunScopedEvent, EventSchema


class EventBus:
    """
    Async event bus using asyncio.Queue per run_id for pub/sub.

    Supports multiple concurrent runs with isolated event streams.
    Subscribers register for specific run_ids and receive events via queues.
    """

    def __init__(self):
        # run_id -> Set of asyncio.Queue
        self._subscribers: Dict[str, Set[asyncio.Queue]] = defaultdict(set)
        # Keep track of all queues for cleanup
        self._all_queues: List[asyncio.Queue] = []
        # Bounded process-local replay for reconnects and REST fallback.
        self._history = OrderedDict()
        self._retained: Set[str] = set()

    def retain_run(self, run_id: str) -> None:
        self._retained.add(run_id)
        self._history.setdefault(run_id, deque(maxlen=10000))

    def release_run(self, run_id: str) -> None:
        self._retained.discard(run_id)

    def forget_run(self, run_id: str) -> None:
        self.release_run(run_id)
        self._history.pop(run_id, None)

    def history(self, run_id: str, after: int = 0):
        if run_id not in self._history:
            return None
        return [event for event in self._history[run_id] if event.sequence > after]

    def subscribe(self, run_id: Optional[str] = None) -> asyncio.Queue:
        """
        Subscribe to events for a specific run_id, or all events if run_id is None.

        Args:
            run_id: The run identifier to subscribe to, or None for all events

        Returns:
            An asyncio.Queue that will receive events for this run_id (or all)
        """
        queue: asyncio.Queue = asyncio.Queue()
        if run_id is None:
            # Special "global" subscription key
            self._subscribers["__global__"].add(queue)
        else:
            self._subscribers[run_id].add(queue)
        self._all_queues.append(queue)
        return queue

    def unsubscribe(self, run_id: str, queue: asyncio.Queue) -> bool:
        """
        Unsubscribe a queue from a run_id.

        Args:
            run_id: The run identifier
            queue: The queue to unsubscribe

        Returns:
            True if queue was found and removed, False otherwise
        """
        run_id = run_id if run_id is not None else "__global__"
        if queue in self._all_queues:
            self._all_queues.remove(queue)
        if run_id in self._subscribers and queue in self._subscribers[run_id]:
            self._subscribers[run_id].discard(queue)
            if not self._subscribers[run_id]:
                del self._subscribers[run_id]
            return True
        return False

    async def publish(self, event: EventSchema) -> int:
        """
        Publish an event to all subscribers of the event's run_id.

        Args:
            event: The event to publish (must have run_id if RunScopedEvent)

        Returns:
            Number of subscribers that received the event
        """
        # Extract run_id from event if it's a RunScopedEvent
        run_id = getattr(event, 'run_id', None)
        if not run_id:
            # If no run_id, publish to all subscribers (broadcast)
            all_queues = []
            for queues in self._subscribers.values():
                all_queues.extend(queues)
            for queue in all_queues:
                await queue.put(event)
            return len(all_queues)

        # Publish to specific run_id subscribers
        if run_id not in self._history:
            self._history[run_id] = deque(maxlen=10000)
        history = self._history[run_id]
        event.sequence = history[-1].sequence + 1 if history else 1
        history.append(event)
        self._history.move_to_end(run_id)
        unmanaged = [key for key in self._history if key not in self._retained]
        for key in unmanaged[:-100]:
            del self._history[key]
        queues = self._subscribers.get(run_id, set()) | self._subscribers.get("__global__", set())
        for queue in queues:
            await queue.put(event)
        return len(queues)

    def get_subscriber_count(self, run_id: str) -> int:
        """Get the number of subscribers for a run_id."""
        return len(self._subscribers.get(run_id, set()))

    def has_subscribers(self, run_id: str) -> bool:
        """Check if there are any subscribers for a run_id."""
        return run_id in self._subscribers and len(self._subscribers[run_id]) > 0

    async def close(self) -> None:
        """Close all queues and clear subscribers."""
        for queue in self._all_queues:
            await queue.put(None)  # Sentinel for consumers
        self._subscribers.clear()
        self._all_queues.clear()


# Global event bus instance
_event_bus: Optional[EventBus] = None


def get_event_bus() -> EventBus:
    """Get the global event bus instance."""
    global _event_bus
    if _event_bus is None:
        _event_bus = EventBus()
    return _event_bus


def set_event_bus(bus: EventBus) -> None:
    """Set the global event bus instance (for testing)."""
    global _event_bus
    _event_bus = bus