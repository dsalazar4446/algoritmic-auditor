"""LLM output is bounded data, never authority over audit identities or execution.

Mutation targets: removing forbid/strict/byte/list constraints, accepting a model
identity, or catching output validation in availability fallback must fail here.
The only mocked boundary in consumer tests is HTTP; no external requests occur.
"""
import json

import httpx
import pytest
from pydantic import ValidationError

from agent.llm.config import LLMConfig, ProviderType
from agent.llm.hybrid_generator import LLMHypothesisAugmenter
from agent.llm.providers import OmniRouteProvider
from agent.llm.root_cause_analyzer import RootCauseAnalyzer
from agent.schemas.audit_report import AuditFinding, AuditReport, RootCauseAnalysis
from agent.schemas.formal_spec import (
    ComplexitySpec, Constraint, EdgeCase, FormalInvariant, FormalSpec,
)


def spec_data():
    return {"algorithm_type": "HASH_TABLE", "problem_statement": "Audit a hash table"}


def proposal_data():
    return {
        "hypothesis_type": "SEMANTIC_INVARIANT", "statement": "All keys survive resize",
        "formal_invariant": "old_keys <= new_keys", "test_strategy": "Compare keys after resize",
        "confidence": 0.8, "priority": 4,
    }


def analysis_data():
    return {
        "finding_id": "MUT-HT-01", "root_cause": "Resize drops a bucket",
        "violated_invariant": "old_keys <= new_keys", "counterexample_explanation": "A collision loses a key",
        "suggested_fix": "Preserve the chain", "prevention_advice": "Property-test resize",
        "fix_confidence": 0.8, "related_patterns": ["lost_chain"],
    }


SCHEMAS = [
    (FormalSpec, spec_data()),
    (FormalInvariant, {"name": "keys", "description": "Keys persist", "formal_expression": "keys <= keys_after"}),
    (Constraint, {"name": "capacity", "type": "bound", "description": "Positive capacity"}),
    (EdgeCase, {"name": "empty", "description": "Empty table", "test_scenario": "Lookup missing key"}),
    (ComplexitySpec, {"time_worst": "O(n)"}),
    (RootCauseAnalysis, analysis_data()),
]


@pytest.mark.parametrize("schema,payload", SCHEMAS)
@pytest.mark.parametrize("extra", ["metadata", "executed", "certificates"])
def test_llm_schemas_reject_extra_authority(schema, payload, extra):
    with pytest.raises(ValidationError):
        schema.model_validate({**payload, extra: "PRIVATE-MARKER"})


@pytest.mark.parametrize("schema,payload,field", [
    (FormalInvariant, SCHEMAS[1][1], "name"),
    (Constraint, SCHEMAS[2][1], "name"),
    (EdgeCase, SCHEMAS[3][1], "name"),
    (RootCauseAnalysis, analysis_data(), "finding_id"),
])
def test_identifier_limits_count_characters(schema, payload, field):
    assert getattr(schema.model_validate({**payload, field: "é" * 200}), field) == "é" * 200
    with pytest.raises(ValidationError):
        schema.model_validate({**payload, field: "é" * 201})


TEXT_FIELDS = [
    (FormalInvariant, SCHEMAS[1][1], "description"),
    (FormalInvariant, SCHEMAS[1][1], "formal_expression"),
    (Constraint, SCHEMAS[2][1], "description"),
    (Constraint, SCHEMAS[2][1], "formal_expression"),
    (EdgeCase, SCHEMAS[3][1], "description"),
    (EdgeCase, SCHEMAS[3][1], "test_scenario"),
    *[(ComplexitySpec, {}, field) for field in ("time_best", "time_average", "time_worst", "space")],
    *[(RootCauseAnalysis, analysis_data(), field) for field in (
        "root_cause", "violated_invariant", "counterexample_explanation", "prevention_advice")],
]


@pytest.mark.parametrize("schema,payload,field", TEXT_FIELDS)
def test_output_text_is_limited_in_utf8_bytes(schema, payload, field):
    value = "é" * 4096  # Exactly 8192 bytes, only 4096 characters.
    assert getattr(schema.model_validate({**payload, field: value}), field) == value
    with pytest.raises(ValidationError):
        schema.model_validate({**payload, field: value + "a"})


@pytest.mark.parametrize("schema,payload,field,limit", [
    (FormalSpec, spec_data(), "problem_statement", 16384),
    (FormalSpec, spec_data(), "reference_implementation", 32768),
    (RootCauseAnalysis, analysis_data(), "suggested_fix", 32768),
])
def test_statement_and_code_have_separate_byte_limits(schema, payload, field, limit):
    value = "é" * (limit // 2)
    assert getattr(schema.model_validate({**payload, field: value}), field) == value
    with pytest.raises(ValidationError):
        schema.model_validate({**payload, field: value + "a"})


@pytest.mark.parametrize("field,item", [
    ("invariants", SCHEMAS[1][1]), ("constraints", SCHEMAS[2][1]), ("edge_cases", SCHEMAS[3][1]),
])
def test_spec_lists_accept_fifty_but_not_fifty_one(field, item):
    assert len(getattr(FormalSpec.model_validate({**spec_data(), field: [item] * 50}), field)) == 50
    with pytest.raises(ValidationError):
        FormalSpec.model_validate({**spec_data(), field: [item] * 51})


def test_related_patterns_are_bounded():
    assert len(RootCauseAnalysis(**{**analysis_data(), "related_patterns": ["pattern"] * 50}).related_patterns) == 50
    with pytest.raises(ValidationError):
        RootCauseAnalysis(**{**analysis_data(), "related_patterns": ["pattern"] * 51})
    with pytest.raises(ValidationError):
        RootCauseAnalysis(**{**analysis_data(), "related_patterns": ["x" * 201]})


@pytest.mark.parametrize("schema,payload,field,value", [
    (FormalInvariant, SCHEMAS[1][1], "algorithm_specific", "true"),
    (RootCauseAnalysis, analysis_data(), "fix_confidence", "0.8"),
    (RootCauseAnalysis, analysis_data(), "fix_confidence", True),
    (RootCauseAnalysis, analysis_data(), "related_patterns", ("pattern",)),
])
def test_llm_schema_types_are_not_coerced(schema, payload, field, value):
    with pytest.raises(ValidationError):
        schema.model_validate({**payload, field: value})


def test_general_report_contract_remains_unrestricted():
    finding = AuditFinding(mutant_id="x" * 201, expected_behavior="x" * 9000,
                           observed_behavior="observed", classification="VP", future_field=True)
    report = AuditReport(session_id="session", algorithm="HASH_TABLE", iterations_count=1,
                         summary="ok", findings=[finding] * 51, future_field=True)
    assert len(report.findings) == 51


@pytest.fixture
def config(tmp_path, monkeypatch):
    monkeypatch.setattr("agent.llm.config.ENV_FILE", tmp_path / "absent", raising=False)
    return LLMConfig(provider=ProviderType.OMNIROUTE, omniroute_api_key="",
                     omniroute_model="test-contract", max_retries=0, enable_fallback=False)


def consumer(monkeypatch, config, kind, payload=None, failure=None):
    def handler(request):
        if failure:
            raise failure
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(payload, ensure_ascii=False)}}]})
    provider = OmniRouteProvider(config, transport=httpx.MockTransport(handler))
    module = "hybrid_generator" if kind == "hybrid" else "root_cause_analyzer"
    monkeypatch.setattr(f"agent.llm.{module}.create_provider", lambda *args: provider)
    instance = LLMHypothesisAugmenter(config) if kind == "hybrid" else RootCauseAnalyzer(config)
    return instance, provider


async def run_consumer(instance, kind):
    spec = FormalSpec(**spec_data())
    if kind == "hybrid":
        return await instance.generate(spec, "class HashTable: pass", max_hypotheses=1)
    finding = AuditFinding(mutant_id="MUT-HT-01", expected_behavior="Keys persist",
                           observed_behavior="Lost key", classification="VP")
    return await instance.analyze(finding, spec, "class HashTable: pass", [])


@pytest.mark.asyncio
@pytest.mark.parametrize("fallback", [False, True])
@pytest.mark.parametrize("extra", ["id", "target", "source", "metadata", "executed", "certificates", "status"])
async def test_hybrid_rejects_model_authority_without_fallback(monkeypatch, config, fallback, extra, caplog):
    config.enable_fallback = fallback
    item = {**proposal_data(), extra: "PRIVATE-MARKER"}
    instance, provider = consumer(monkeypatch, config, "hybrid", {"hypotheses": [item]})
    try:
        with pytest.raises(ValueError) as error:
            await run_consumer(instance, "hybrid")
        assert type(error.value).__name__ == "SafetyViolation"
        assert "PRIVATE-MARKER" not in str(error.value)
        assert "PRIVATE-MARKER" not in caplog.text
    finally:
        await provider.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("fallback", [False, True])
@pytest.mark.parametrize("kind", ["hybrid", "root"])
async def test_contract_sizes_cannot_be_hidden_by_fallback(monkeypatch, config, kind, fallback):
    config.enable_fallback = fallback
    payload = {"hypotheses": [proposal_data()] * 21} if kind == "hybrid" else {
        **analysis_data(), "root_cause": "é" * 4097}
    instance, provider = consumer(monkeypatch, config, kind, payload)
    try:
        with pytest.raises(ValueError) as error:
            await run_consumer(instance, kind)
        assert type(error.value).__name__ == "SafetyViolation"
    finally:
        await provider.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("fallback", [False, True])
@pytest.mark.parametrize("field,value", [
    ("statement", "é" * 4097), ("formal_invariant", "é" * 4097),
    ("test_strategy", "é" * 4097), ("confidence", "0.8"),
    ("confidence", True), ("priority", "4"), ("priority", True),
    ("priority", 11), ("confidence", 1.1), ("hypothesis_type", "EXECUTE"),
])
async def test_hybrid_rejects_bad_content_before_truncation(monkeypatch, config, fallback, field, value):
    config.enable_fallback = fallback
    payload = {"hypotheses": [proposal_data(), {**proposal_data(), field: value}]}
    instance, provider = consumer(monkeypatch, config, "hybrid", payload)
    try:
        with pytest.raises(ValueError) as error:
            await run_consumer(instance, "hybrid")  # Requests one: invalid second item must not be hidden.
        assert type(error.value).__name__ == "SafetyViolation"
    finally:
        await provider.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("field", list(proposal_data()))
async def test_hybrid_does_not_invent_missing_content(monkeypatch, config, field):
    item = proposal_data()
    del item[field]
    instance, provider = consumer(monkeypatch, config, "hybrid", {"hypotheses": [item]})
    try:
        with pytest.raises(ValueError) as error:
            await run_consumer(instance, "hybrid")
        assert type(error.value).__name__ == "SafetyViolation"
    finally:
        await provider.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("field", ["statement", "formal_invariant", "test_strategy"])
async def test_hybrid_accepts_text_at_byte_boundary(monkeypatch, config, field):
    item = {**proposal_data(), field: "é" * 4096}
    instance, provider = consumer(monkeypatch, config, "hybrid", {"hypotheses": [item]})
    try:
        result = await run_consumer(instance, "hybrid")
        assert getattr(result[0], field) == "é" * 4096
    finally:
        await provider.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("fallback", [False, True])
async def test_wrong_finding_identity_is_terminal(monkeypatch, config, fallback, caplog):
    config.enable_fallback = fallback
    instance, provider = consumer(monkeypatch, config, "root", {**analysis_data(), "finding_id": "PRIVATE-MARKER"})
    try:
        with pytest.raises(ValueError) as error:
            await run_consumer(instance, "root")
        assert type(error.value).__name__ == "SafetyViolation"
        assert "PRIVATE-MARKER" not in str(error.value)
        assert "PRIVATE-MARKER" not in caplog.text
    finally:
        await provider.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("fallback", [False, True])
async def test_root_extra_fields_are_terminal(monkeypatch, config, fallback):
    config.enable_fallback = fallback
    instance, provider = consumer(monkeypatch, config, "root", {**analysis_data(), "executed": True})
    try:
        with pytest.raises(ValueError) as error:
            await run_consumer(instance, "root")
        assert type(error.value).__name__ == "SafetyViolation"
    finally:
        await provider.close()


@pytest.mark.asyncio
async def test_hybrid_generates_identity_and_preserves_educational_text(monkeypatch, config, tmp_path):
    marker = tmp_path / "must-not-exist"
    educational = f"Explain why os.system('touch {marker}') is unsafe; do not execute code"
    item = {**proposal_data(), "test_strategy": educational}
    instance, provider = consumer(monkeypatch, config, "hybrid", {"hypotheses": [item] * 20})
    try:
        proposals = await instance.generate(FormalSpec(**spec_data()), "# context only", max_hypotheses=20)
        assert len(proposals) == 20
        assert proposals[0].id == "LLM-HASH_TABLE-01"
        assert proposals[-1].id == "LLM-HASH_TABLE-20"
        assert proposals[0].source.value == "llm"
        assert proposals[0].target.value == "HASH_TABLE"
        assert proposals[0].metadata == {"llm_generated": True, "model": config.get_task_model_override("hybrid_generator")}
        assert proposals[0].test_strategy == educational
        assert proposals[0].status.value == "PENDING"
        assert not marker.exists()
    finally:
        await provider.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["hybrid", "root"])
async def test_availability_fallback_still_works_and_logs_no_private_exception(monkeypatch, config, kind, caplog):
    config.enable_fallback = True
    instance, provider = consumer(monkeypatch, config, kind, failure=httpx.ReadError("PRIVATE-MARKER"))
    try:
        result = await run_consumer(instance, kind)
        if kind == "hybrid":
            assert result[0].metadata == {"fallback": True}
        else:
            assert result.finding_id == "MUT-HT-01"
            assert result.fix_confidence == 0.6
        assert "PRIVATE-MARKER" not in caplog.text
    finally:
        await provider.close()


@pytest.mark.asyncio
async def test_root_without_fallback_exposes_no_private_exception(monkeypatch, config, caplog):
    class BrokenProvider:
        async def generate_structured(self, **kwargs):
            raise RuntimeError("PRIVATE-MARKER")
    monkeypatch.setattr("agent.llm.root_cause_analyzer.create_provider", lambda *args: BrokenProvider())
    with pytest.raises(RuntimeError) as error:
        await run_consumer(RootCauseAnalyzer(config), "root")
    assert "PRIVATE-MARKER" not in str(error.value)
    assert "PRIVATE-MARKER" not in caplog.text
    assert error.value.__cause__ is None


@pytest.mark.asyncio
async def test_root_logs_no_exception_or_untrusted_identity(monkeypatch, config, caplog):
    class BrokenProvider:
        async def generate_structured(self, **kwargs):
            raise RuntimeError("PRIVATE-MARKER")
    monkeypatch.setattr("agent.llm.root_cause_analyzer.create_provider", lambda *args: BrokenProvider())
    config.enable_fallback = True
    finding = AuditFinding(mutant_id="PRIVATE-MARKER", expected_behavior="expected",
                           observed_behavior="observed", classification="VP")
    result = await RootCauseAnalyzer(config).analyze(finding, FormalSpec(**spec_data()), "", [])
    assert result.finding_id == "PRIVATE-MARKER"
    assert "PRIVATE-MARKER" not in caplog.text
