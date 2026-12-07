"""Base agent class for the Hybrid Algorithmic Auditor subagents."""
from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone
import asyncio

from agent.events.schema import RunScopedEvent, EventType, PhaseType, create_run_scoped_event
from agent.events.bus import get_event_bus
from agent.logger import AuditLogger


class AgentState(str, Enum):
    """State of an agent during execution."""
    IDLE = "idle"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRYING = "retrying"


class BaseAgent(ABC):
    """
    Abstract base class for all subagents in the Hybrid Algorithmic Auditor.

    Provides common functionality:
    - State management (idle/running/completed/failed/retrying)
    - EventBus integration for real-time event publishing
    - Structured logging via AuditLogger
    - Delegation tree tracking
    """

    def __init__(
        self,
        agent_id: str,
        parent_id: str,
        session_id: str,
        run_id: str,
        logger: Optional[AuditLogger] = None,
    ):
        self.agent_id = agent_id
        self.parent_id = parent_id
        self.session_id = session_id
        self.run_id = run_id
        self.state = AgentState.IDLE
        self.delegation_tree: List[Dict[str, Any]] = []
        self.logger = logger or AuditLogger()
        self._event_bus = get_event_bus()

    @abstractmethod
    async def run(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the agent's primary task.

        Args:
            task: Task-specific input dictionary

        Returns:
            Result dictionary with agent-specific output
        """
        pass

    async def _publish_event(
        self,
        event_type: EventType,
        phase: PhaseType,
        iteration: int,
        details: Dict[str, Any],
    ) -> None:
        """Publish an event to the EventBus."""
        event = create_run_scoped_event(
            event_type=event_type,
            session_id=self.session_id,
            run_id=self.run_id,
            agent_id=self.agent_id,
            parent_id=self.parent_id,
            phase=phase,
            iteration=iteration,
            details=details,
        )
        await self._event_bus.publish(event)

        # Also log via AuditLogger
        self.logger.log_event(
            event_type=event_type.value,
            session_id=self.session_id,
            iteration=iteration,
            details=details,
            run_id=self.run_id,
            agent_id=self.agent_id,
            parent_id=self.parent_id,
            phase=phase.value,
            publish=False,
        )

    def delegate(self, subagent_id: str, task: Dict[str, Any]) -> None:
        """Record a delegation to a subagent."""
        self.delegation_tree.append({
            "subagent_id": subagent_id,
            "task": task,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def _set_state(self, state: AgentState) -> None:
        """Set agent state and publish state change event."""
        old_state = self.state
        self.state = state
        # Could publish state transition event here if needed