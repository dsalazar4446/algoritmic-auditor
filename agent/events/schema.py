"""Event schema definitions for the Hybrid Algorithmic Auditor."""
from enum import Enum
from typing import Any, Dict, Optional
from datetime import datetime
from pydantic import BaseModel, Field, field_validator


class EventType(str, Enum):
    """Known event types in the audit system."""
    HYPOTHESIS_PROPOSED = "HYPOTHESIS_PROPOSED"
    EXECUTION_COMPLETED = "EXECUTION_COMPLETED"
    VERIFICATION_CERTIFIED = "VERIFICATION_CERTIFIED"
    ROOT_CAUSE_ANALYSIS_FAILED = "ROOT_CAUSE_ANALYSIS_FAILED"
    AUDIT_REPORT_EMITTED = "AUDIT_REPORT_EMITTED"
    AGENT_STARTED = "AGENT_STARTED"
    AGENT_COMPLETED = "AGENT_COMPLETED"
    AGENT_FAILED = "AGENT_FAILED"
    AGENT_CANCELLED = "AGENT_CANCELLED"
    TASK_DELEGATED = "TASK_DELEGATED"
    PHASE_TRANSITION = "PHASE_TRANSITION"
    AUDIT_STARTED = "AUDIT_STARTED"
    AUDIT_COMPLETED = "AUDIT_COMPLETED"
    AUDIT_FAILED = "AUDIT_FAILED"


class PhaseType(str, Enum):
    """GEE cycle phases (6 phases mapping to the 6 demo phases)."""
    SPECIFICATION = "specification"      # ProblemEngine / ProblemStatementEngine
    GENERATION = "generation"            # HypothesisGen / HybridGenerator
    EXECUTION = "execution"              # Execution / Sandbox
    VERIFICATION = "verification"        # Verification / Validators
    ROOT_CAUSE = "root_cause"            # RootCause / RootCauseAnalyzer
    EVIDENCE = "evidence"                # Evidence / AuditEvidenceStore


class EventSchema(BaseModel):
    """Base event schema for audit logging."""
    timestamp: str = Field(..., description="ISO 8601 timestamp in UTC")
    event_type: EventType = Field(..., description="Type of event")
    session_id: str = Field(..., description="Session identifier")
    iteration: int = Field(..., description="Iteration number")
    commit: Optional[str] = Field(default=None, description="Git commit hash")
    seed: Optional[int] = Field(default=None, description="Random seed")
    ia_level: Optional[str] = Field(default="VERDE", description="IA level")
    details: Dict[str, Any] = Field(default_factory=dict, description="Event-specific details")

    @field_validator('timestamp')
    @classmethod
    def validate_timestamp(cls, v: str) -> str:
        """Validate timestamp is a valid ISO 8601 string."""
        try:
            datetime.fromisoformat(v.replace('Z', '+00:00'))
        except ValueError:
            raise ValueError("timestamp must be a valid ISO 8601 string")
        return v


class RunScopedEvent(EventSchema):
    """Event schema with run-scoped fields for subagent tracing."""
    event_id: str = Field(default_factory=lambda: __import__('uuid').uuid4().hex)
    sequence: int = 0
    run_id: str = Field(..., description="Run identifier for this audit execution")
    agent_id: str = Field(..., description="Agent identifier that generated this event")
    parent_id: str = Field(..., description="Parent agent/orchestrator identifier")
    phase: PhaseType = Field(..., description="GEE phase this event belongs to")


def create_run_scoped_event(
    event_type: EventType,
    session_id: str,
    run_id: str,
    agent_id: str,
    parent_id: str,
    phase: PhaseType,
    iteration: int = 0,
    details: Optional[Dict[str, Any]] = None,
    commit: Optional[str] = None,
    seed: Optional[int] = None,
    ia_level: Optional[str] = "VERDE",
) -> RunScopedEvent:
    """Factory function to create a RunScopedEvent with current timestamp."""
    return RunScopedEvent(
        timestamp=datetime.now(datetime.now().astimezone().tzinfo).isoformat(),
        event_type=event_type,
        session_id=session_id,
        run_id=run_id,
        agent_id=agent_id,
        parent_id=parent_id,
        phase=phase,
        iteration=iteration,
        details=details or {},
        commit=commit,
        seed=seed,
        ia_level=ia_level,
    )