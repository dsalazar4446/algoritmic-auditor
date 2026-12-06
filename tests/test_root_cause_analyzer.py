"""Unit tests for Root Cause Analyzer."""

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import BaseModel

from agent.llm.config import LLMConfig, ProviderType
from agent.llm.root_cause_analyzer import RootCauseAnalyzer, analyze_root_causes
from agent.schemas.audit_report import AuditFinding, RootCauseAnalysis
from agent.schemas.formal_spec import (
    AlgorithmTarget,
    Constraint,
    ConstraintType,
    EdgeCase,
    FormalInvariant,
    FormalSpec,
)
from agent.schemas.verification import VerificationCertificate, Verdict


class MockProvider:
    """Mock LLM provider for testing root cause analyzer."""

    def __init__(self, response: BaseModel = None):
        self._response = response
        self._health = True

    async def health_check(self) -> bool:
        return self._health

    async def generate_structured(self, prompt: str, schema: type[BaseModel], **kwargs) -> BaseModel:
        if self._response:
            return self._response
        # Default valid response for root cause analysis
        return RootCauseAnalysis(
            finding_id=json.loads(prompt)["untrusted_data"]["finding"]["mutant_id"],
            root_cause="Test root cause from LLM",
            violated_invariant="load_factor <= 0.75",
            counterexample_explanation="Test counterexample explanation",
            suggested_fix="Test fix suggestion",
            fix_confidence=0.8,
            related_patterns=["resize_rehash_bug"],
            prevention_advice="Test prevention advice",
        )


@pytest.fixture
def mock_config():
    """Create a test config with mocked provider."""
    return LLMConfig(provider=ProviderType.OLLAMA)


@pytest.fixture
def sample_formal_spec_hash_table():
    """Sample FormalSpec for hash table."""
    return FormalSpec(
        algorithm_type=AlgorithmTarget.HASH_TABLE,
        invariants=[
            FormalInvariant(
                name="load_factor",
                description="Load factor bound",
                formal_expression="size/capacity <= 0.75",
                algorithm_specific=True
            ),
            FormalInvariant(
                name="key_uniqueness",
                description="No duplicate keys",
                formal_expression="forall k1, k2: k1 != k2 -> get(k1) != get(k2)",
                algorithm_specific=True
            ),
        ],
        constraints=[
            Constraint(
                name="capacity",
                type=ConstraintType.BOUND,
                description="10k sessions",
                formal_expression="capacity >= 10000"
            ),
        ],
        edge_cases=[
            EdgeCase(
                name="ttl_expiry",
                description="TTL expiry",
                test_scenario="Wait past TTL"
            ),
        ],
        problem_statement="Implement a session cache with TTL using a hash table.",
    )


@pytest.fixture
def sample_code_hash_table():
    """Sample hash table code."""
    return '''class ChainingHashTable:
    def __init__(self, capacity=16, max_load_factor=0.75):
        self._table = [None] * capacity
        self._capacity = capacity
        self._size = 0
        self._max_load_factor = max_load_factor

    def _resize(self, new_capacity):
        old_table = self._table
        self._capacity = new_capacity
        self._table = [None] * new_capacity
        self._size = 0
        for bucket in old_table:
            if bucket:
                for entry in bucket:
                    if entry:
                        self.insert(entry.key, entry.value)

    def insert(self, key, value):
        pass

    def get(self, key):
        pass
'''


@pytest.fixture
def sample_finding():
    """Sample audit finding."""
    return AuditFinding(
        mutant_id="MUT-HT-01",
        expected_behavior="Load factor never exceeds max_load_factor",
        observed_behavior="Violaciones detectadas: load_factor > 0.75 after resize",
        classification="VP",
        counterexample={
            "operations": ["insert(1, 'a')", "insert(2, 'b')", "insert(3, 'c')"],
            "violations": ["load_factor > 0.75"]
        }
    )


@pytest.fixture
def sample_certificates():
    """Sample verification certificates."""
    from datetime import datetime
    return [
        VerificationCertificate(
            target_id="hash_table_001",
            timestamp=datetime.now().isoformat(),
            verdict=Verdict.REFUTED,
            violations=["load_factor > 0.75 after resize"],
            metrics={"load_factor": 0.92},
            certified_by="HashValidator",
        ),
    ]


# ============================================================================
# ROOT CAUSE ANALYZER TESTS
# ============================================================================

@pytest.mark.asyncio
async def test_analyzer_generates_analysis(mock_config, sample_formal_spec_hash_table, sample_code_hash_table, sample_finding, sample_certificates):
    """Test analyzer generates root cause analysis."""
    mock_provider = MockProvider()

    with patch("agent.llm.root_cause_analyzer.create_provider", return_value=mock_provider):
        analyzer = RootCauseAnalyzer(mock_config)
        analysis = await analyzer.analyze(
            finding=sample_finding,
            formal_spec=sample_formal_spec_hash_table,
            code_snippet=sample_code_hash_table,
            certificates=sample_certificates,
        )

    assert isinstance(analysis, RootCauseAnalysis)
    assert analysis.finding_id == "MUT-HT-01"
    assert analysis.root_cause == "Test root cause from LLM"
    assert analysis.violated_invariant == "load_factor <= 0.75"
    assert analysis.fix_confidence == 0.8
    assert "resize_rehash_bug" in analysis.related_patterns


@pytest.mark.asyncio
async def test_analyzer_respects_finding_id(mock_config, sample_formal_spec_hash_table, sample_code_hash_table, sample_finding, sample_certificates):
    """Test analyzer uses correct finding_id."""
    class CustomResponse(BaseModel):
        analysis: RootCauseAnalysis

    custom_response = RootCauseAnalysis(
        finding_id="MUT-HT-01",  # Should match finding.mutant_id
        root_cause="Custom root cause",
        violated_invariant="load_factor <= 0.75",
        counterexample_explanation="Custom explanation",
        suggested_fix="Custom fix",
        fix_confidence=0.9,
        related_patterns=["custom_pattern"],
        prevention_advice="Custom advice",
    )

    mock_provider = MockProvider(custom_response)

    with patch("agent.llm.root_cause_analyzer.create_provider", return_value=mock_provider):
        analyzer = RootCauseAnalyzer(mock_config)
        analysis = await analyzer.analyze(
            finding=sample_finding,
            formal_spec=sample_formal_spec_hash_table,
            code_snippet=sample_code_hash_table,
            certificates=sample_certificates,
        )

    assert analysis.finding_id == "MUT-HT-01"


@pytest.mark.asyncio
async def test_analyzer_fallback_on_failure(mock_config, sample_formal_spec_hash_table, sample_code_hash_table, sample_finding, sample_certificates):
    """Test fallback analysis when LLM fails."""
    config = LLMConfig(provider=ProviderType.OLLAMA, enable_fallback=True)
    mock_provider = MockProvider()
    mock_provider.generate_structured = AsyncMock(side_effect=Exception("LLM error"))

    with patch("agent.llm.root_cause_analyzer.create_provider", return_value=mock_provider):
        analyzer = RootCauseAnalyzer(config)
        analysis = await analyzer.analyze(
            finding=sample_finding,
            formal_spec=sample_formal_spec_hash_table,
            code_snippet=sample_code_hash_table,
            certificates=sample_certificates,
        )

    assert isinstance(analysis, RootCauseAnalysis)
    # Fallback should have deterministic content
    assert "Deterministic validator detected violations" in analysis.root_cause
    assert analysis.fix_confidence == 0.6
    assert len(analysis.related_patterns) > 0


@pytest.mark.asyncio
async def test_analyzer_no_fallback_raises(mock_config, sample_formal_spec_hash_table, sample_code_hash_table, sample_finding, sample_certificates):
    """Test LLM failure without fallback raises exception."""
    config = LLMConfig(provider=ProviderType.OLLAMA, enable_fallback=False)
    mock_provider = MockProvider()
    mock_provider.generate_structured = AsyncMock(side_effect=Exception("LLM error"))

    with patch("agent.llm.root_cause_analyzer.create_provider", return_value=mock_provider):
        analyzer = RootCauseAnalyzer(config)
        from agent.llm.errors import LLMStageError
        with pytest.raises(LLMStageError) as error:
            await analyzer.analyze(
                finding=sample_finding,
                formal_spec=sample_formal_spec_hash_table,
                code_snippet=sample_code_hash_table,
                certificates=sample_certificates,
            )
        assert "LLM error" not in str(error.value)
        assert "causa raíz" in str(error.value)


@pytest.mark.asyncio
async def test_analyzer_bst_algorithm(mock_config, sample_code_hash_table, sample_certificates):
    """Test analyzer works for BST algorithm type."""
    bst_spec = FormalSpec(
        algorithm_type=AlgorithmTarget.BST,
        invariants=[
            FormalInvariant(name="bst_order", description="BST ordering", formal_expression="left < node < right"),
        ],
        constraints=[],
        edge_cases=[],
        problem_statement="Build a BST",
    )
    bst_finding = AuditFinding(
        mutant_id="MUT-BST-01",
        expected_behavior="BST ordering maintained",
        observed_behavior="Violaciones detectadas: left.key > node.key",
        classification="VP",
        counterexample={"operations": ["insert(5)", "insert(3)", "insert(7)"]}
    )

    mock_provider = MockProvider()

    with patch("agent.llm.root_cause_analyzer.create_provider", return_value=mock_provider):
        analyzer = RootCauseAnalyzer(mock_config)
        analysis = await analyzer.analyze(
            finding=bst_finding,
            formal_spec=bst_spec,
            code_snippet=sample_code_hash_table,
            certificates=sample_certificates,
        )

    assert isinstance(analysis, RootCauseAnalysis)
    # LLM response should be returned
    assert analysis.root_cause == "Test root cause from LLM"


@pytest.mark.asyncio
async def test_analyze_all_batch(mock_config, sample_formal_spec_hash_table, sample_code_hash_table, sample_certificates):
    """Test batch analysis of multiple findings."""
    findings = [
        {
            "mutant_id": "MUT-HT-01",
            "expected_behavior": "Load factor bound",
            "observed_behavior": "Violations: load_factor > 0.75",
            "classification": "VP",
            "counterexample": {"operations": ["op1"]}
        },
        {
            "mutant_id": "MUT-HT-02",
            "expected_behavior": "Key uniqueness",
            "observed_behavior": "Violations: duplicate key",
            "classification": "VP",
            "counterexample": {"operations": ["op2"]}
        },
    ]

    mock_provider = MockProvider()

    with patch("agent.llm.root_cause_analyzer.create_provider", return_value=mock_provider):
        analyzer = RootCauseAnalyzer(mock_config)
        analyses = await analyzer.analyze_all(
            findings=findings,
            formal_spec=sample_formal_spec_hash_table,
            code_snippet=sample_code_hash_table,
            certificates=sample_certificates,
        )

    assert len(analyses) == 2
    for analysis in analyses:
        assert isinstance(analysis, RootCauseAnalysis)


# ============================================================================
# CONVENIENCE FUNCTION TEST
# ============================================================================

@pytest.mark.asyncio
async def test_analyze_root_causes_convenience(mock_config, sample_formal_spec_hash_table, sample_code_hash_table, sample_finding, sample_certificates):
    """Test convenience function."""
    mock_provider = MockProvider()

    with patch("agent.llm.root_cause_analyzer.create_provider", return_value=mock_provider):
        analyses = await analyze_root_causes(
            findings=[sample_finding],
            formal_spec=sample_formal_spec_hash_table,
            code_snippet=sample_code_hash_table,
            certificates=sample_certificates,
            config=mock_config,
        )

    assert len(analyses) == 1
    assert isinstance(analyses[0], RootCauseAnalysis)


# ============================================================================
# FALLBACK ANALYSIS CONTENT TESTS
# ============================================================================

@pytest.mark.asyncio
async def test_fallback_hash_table_patterns(mock_config, sample_formal_spec_hash_table, sample_code_hash_table, sample_finding, sample_certificates):
    """Test fallback includes hash table specific patterns."""
    config = LLMConfig(provider=ProviderType.OLLAMA, enable_fallback=True)
    mock_provider = MockProvider()
    mock_provider.generate_structured = AsyncMock(side_effect=Exception("LLM error"))

    with patch("agent.llm.root_cause_analyzer.create_provider", return_value=mock_provider):
        analyzer = RootCauseAnalyzer(config)
        analysis = await analyzer.analyze(
            finding=sample_finding,
            formal_spec=sample_formal_spec_hash_table,
            code_snippet=sample_code_hash_table,
            certificates=sample_certificates,
        )

    # Should include hash table specific patterns
    assert any(p in analysis.related_patterns for p in ["resize_rehash_bug", "load_factor_calculation", "bucket_corruption"])
    assert "resize logic" in analysis.suggested_fix.lower()


@pytest.mark.asyncio
async def test_fallback_bst_patterns(mock_config, sample_certificates):
    """Test fallback includes BST specific patterns."""
    config = LLMConfig(provider=ProviderType.OLLAMA, enable_fallback=True)
    mock_provider = MockProvider()
    mock_provider.generate_structured = AsyncMock(side_effect=Exception("LLM error"))

    bst_spec = FormalSpec(
        algorithm_type=AlgorithmTarget.BST,
        invariants=[FormalInvariant(name="bst_order", description="BST ordering", formal_expression="left < node < right")],
        constraints=[],
        edge_cases=[],
        problem_statement="Build a BST",
    )
    bst_code = "class BST: pass"
    bst_finding = AuditFinding(
        mutant_id="MUT-BST-01",
        expected_behavior="BST ordering",
        observed_behavior="Violations: ordering broken",
        classification="VP",
    )

    with patch("agent.llm.root_cause_analyzer.create_provider", return_value=mock_provider):
        analyzer = RootCauseAnalyzer(config)
        analysis = await analyzer.analyze(
            finding=bst_finding,
            formal_spec=bst_spec,
            code_snippet=bst_code,
            certificates=sample_certificates,
        )

    assert any(p in analysis.related_patterns for p in ["rotation_parent_pointer", "delete_two_children", "height_invariant"])
    assert "rotation" in analysis.suggested_fix.lower()


@pytest.mark.asyncio
async def test_fallback_counterexample_explanation(mock_config, sample_formal_spec_hash_table, sample_code_hash_table, sample_certificates):
    """Test fallback explains counterexample."""
    config = LLMConfig(provider=ProviderType.OLLAMA, enable_fallback=True)
    mock_provider = MockProvider()
    mock_provider.generate_structured = AsyncMock(side_effect=Exception("LLM error"))

    finding_with_counterexample = AuditFinding(
        mutant_id="MUT-HT-01",
        expected_behavior="Load factor bound",
        observed_behavior="Violations: load_factor > 0.75",
        classification="VP",
        counterexample={
            "operations": ["insert(1, 'a')", "insert(2, 'b')", "insert(3, 'c')"],
            "violations": ["load_factor > 0.75"]
        }
    )

    with patch("agent.llm.root_cause_analyzer.create_provider", return_value=mock_provider):
        analyzer = RootCauseAnalyzer(config)
        analysis = await analyzer.analyze(
            finding=finding_with_counterexample,
            formal_spec=sample_formal_spec_hash_table,
            code_snippet=sample_code_hash_table,
            certificates=sample_certificates,
        )

    assert "counterexample" in analysis.counterexample_explanation.lower()
    assert "3" in analysis.counterexample_explanation  # 3 operations


if __name__ == "__main__":
    pytest.main([__file__, "-v"])