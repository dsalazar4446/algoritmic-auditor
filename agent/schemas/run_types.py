"""Shared host-owned records, independent of report/snapshot assembly."""
from datetime import datetime
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, JsonValue
from agent.events.schema import PhaseType

OutputLanguage = Literal['es', 'en']
CoverageProfile = Literal['standard', 'legacy']
GoldfishTaskKind = Literal['specification', 'generation_initial', 'generation_refinement', 'root_cause', 'audit_report']
StepStatus = Literal['pending', 'running', 'completed', 'failed', 'cancelled', 'skipped']
RunStatus = Literal['pending', 'running', 'completed', 'failed', 'cancelled']
Seed = Annotated[int, Field(strict=True, ge=0, le=2**64 - 1)]


class HostRecord(BaseModel):
    model_config = ConfigDict(extra='forbid', hide_input_in_errors=True)


class AuditRunOptions(HostRecord):
    model_config = ConfigDict(frozen=True, extra='forbid', hide_input_in_errors=True)
    output_language: OutputLanguage = 'es'
    coverage_profile: CoverageProfile = 'standard'
    seed: Seed | None = None


class AuditStepRecord(HostRecord):
    step_id: str
    run_id: str
    phase: PhaseType
    sequence: int = Field(ge=0)
    iteration: int = Field(default=0, ge=0)
    agent_id: str
    parent_id: str
    task_id: str | None = None
    kind: Literal['llm', 'deterministic']
    status: StepStatus = 'pending'
    started_at: datetime | None = None
    finished_at: datetime | None = None
    duration_seconds: float | None = Field(default=None, ge=0)
    message_code: str
    message: str
    input_summary: dict[str, JsonValue] = Field(default_factory=dict)
    accepted_output: JsonValue = None
    evidence_ids: list[str] = Field(default_factory=list)
    reason_code: str | None = None
    cleanup_warnings: list[str] = Field(default_factory=list)


class WorkerRecord(HostRecord):
    worker_id: str
    task_id: str
    task_kind: GoldfishTaskKind
    parent_id: str
    step_id: str
    status: StepStatus = 'pending'
    started_at: datetime | None = None
    finished_at: datetime | None = None
    requested_provider: str | None = None
    requested_model: str | None = None
    resolved_model: str | None = None
