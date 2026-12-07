"""Versioned deterministic campaign evidence (never authored by the LLM)."""
from typing import Literal
from pydantic import Field, JsonValue, model_validator
from agent.schemas.run_types import HostRecord, Seed, CoverageProfile
from agent.schemas.formal_spec import AlgorithmTarget

Scalar = str | int | float | bool | None


class Operation(HostRecord):
    op: Literal['put', 'get', 'insert', 'search', 'delete']
    args: list[Scalar] = Field(default_factory=list, max_length=2)


class FamilyPlan(HostRecord):
    family_id: str
    directed_case_ids: list[str]
    checker_ids: list[str] = Field(default_factory=list)
    not_applicable: dict[str, str] = Field(default_factory=dict)
    unique_quota: int = 100
    candidate_limit: int = 200


class CoveragePlan(HostRecord):
    catalog_version: Literal['hash-bst-v1'] = 'hash-bst-v1'
    generator_version: Literal['sha256-counter-v1'] = 'sha256-counter-v1'
    profile: CoverageProfile = 'standard'
    target: AlgorithmTarget
    implementation_id: str
    config: dict[str, JsonValue] = Field(default_factory=dict)
    capabilities: dict[str, bool] = Field(default_factory=dict)
    seed: Seed
    families: list[FamilyPlan]
    unique_quota: int = 100
    candidate_limit: int = 200
    min_operations: int = 10
    max_operations: int = 50
    active_budget_seconds: float = 30.0


class CaseDefinition(HostRecord):
    case_id: str
    family_id: str
    kind: Literal['directed', 'seeded', 'additional']
    index: int = 0
    seed: Seed | None = None
    config: dict[str, JsonValue] = Field(default_factory=dict)
    operations: list[Operation]
    preconditions: dict[str, JsonValue] = Field(default_factory=dict)
    witness: dict[str, JsonValue] = Field(default_factory=dict)
    fingerprint: str
    proposal_id: str | None = None


class OperationObservation(HostRecord):
    operation_index: int
    target_return: JsonValue = None
    oracle_return: JsonValue = None
    target_exception: str | None = None
    oracle_exception: str | None = None
    state: dict[str, JsonValue] = Field(default_factory=dict)
    oracle_state: dict[str, JsonValue] = Field(default_factory=dict)
    checker_ids: list[str] = Field(default_factory=list)


class CaseCheck(HostRecord):
    checker_id: str
    operation_index: int | None = None
    passed: bool
    violation_type: str | None = None
    original_description: list[str] = Field(default_factory=list)
    certificate_id: str | None = None


class CaseExecutionRecord(HostRecord):
    definition: CaseDefinition
    status: Literal['passed', 'violation', 'error', 'unsupported']
    observations: list[OperationObservation] = Field(default_factory=list)
    checks: list[CaseCheck] = Field(default_factory=list)
    first_failed_index: int | None = None
    step_ids: list[str] = Field(default_factory=list)
    finding_ids: list[str] = Field(default_factory=list)
    duration_seconds: float = 0.0
    reason_code: str | None = None
    recoverable: bool = False
    witness_observed: bool = False


class FamilyResult(HostRecord):
    family_id: str
    directed_planned: int
    directed_completed: int = 0
    candidates: int = 0
    duplicates: int = 0
    unique_sequences: int = 0
    operations: int = 0
    checks: int = 0
    errors: int = 0
    pending: int = 0
    reason_code: str | None = None


class ReproductionRecord(HostRecord):
    original_case_id: str
    replay_case_id: str | None = None
    status: Literal['reproduced', 'not_reproduced', 'not_attempted']
    reason_code: str | None = None
    checker_id: str | None = None
    violation_type: str | None = None
    operation_index: int | None = None


class CoverageResult(HostRecord):
    status: Literal['complete', 'partial', 'not_started'] = 'not_started'
    outcome: Literal['violation_found', 'no_violation_observed', 'inconclusive'] = 'inconclusive'
    reason_code: str | None = None
    families: list[FamilyResult] = Field(default_factory=list)
    active_seconds: float = 0.0
    overrun_seconds: float = 0.0
    reproductions: list[ReproductionRecord] = Field(default_factory=list)

    @model_validator(mode='after')
    def no_partial_acceptance(self):
        if self.outcome == 'no_violation_observed' and self.status != 'complete':
            raise ValueError('Incomplete coverage cannot imply acceptance')
        return self
