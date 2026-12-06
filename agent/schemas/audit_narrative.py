"""Bounded advisory prose. Authority fields are intentionally absent."""
from typing import Literal
from pydantic import Field, JsonValue
from agent.schemas.formal_spec import LLMOutputModel, OutputText, Identifier
from agent.schemas.run_types import HostRecord, OutputLanguage


class ReferencedText(LLMOutputModel):
    text: OutputText
    evidence_ids: list[Identifier] = Field(min_length=1, max_length=100)


class AuditNarrative(LLMOutputModel):
    executive_summary: OutputText
    methodology: OutputText
    observations: list[ReferencedText] = Field(max_length=50)
    recommendations: list[ReferencedText] = Field(max_length=50)
    limitations: list[OutputText] = Field(max_length=50)


class NarrativeResult(HostRecord):
    status: Literal['available', 'unavailable', 'not_requested'] = 'not_requested'
    narrative: AuditNarrative | None = None
    reason_code: str | None = None
    output_language: OutputLanguage = 'es'
    requested_provider: str | None = None
    requested_model: str | None = None
    resolved_model: str | None = None


class EvidenceManifest(HostRecord):
    evidence_ids: list[str]
    summary: dict[str, JsonValue]
