"""Canonical retained snapshot, independent of client event history."""
from typing import Literal
from pydantic import Field, JsonValue
from agent.schemas.run_types import (
    HostRecord, AuditRunOptions, AuditStepRecord, WorkerRecord,
    OutputLanguage, CoverageProfile, GoldfishTaskKind, RunStatus,
)
from agent.schemas.audit_report import EnhancedAuditReport


class AuditRunSnapshot(HostRecord):
    schema_version: Literal['2'] = '2'
    run_id: str
    session_id: str
    options: AuditRunOptions
    output_language: OutputLanguage = 'es'
    status: RunStatus = 'pending'
    steps: list[AuditStepRecord] = Field(default_factory=list)
    workers: list[WorkerRecord] = Field(default_factory=list)
    report: EnhancedAuditReport | None = None
    partial_evidence: dict[str, JsonValue] = Field(default_factory=dict)
    reason_code: str | None = None
    warnings: list[str] = Field(default_factory=list)
