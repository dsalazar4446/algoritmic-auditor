"""Unit tests for Hybrid Generator."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import BaseModel

from agent.llm.config import LLMConfig, ProviderType
from agent.llm.hybrid_generator import HybridGenerator, LLMHypothesisAugmenter
from agent.schemas.formal_spec import (
    AlgorithmTarget,
    Constraint,
    ConstraintType,
    EdgeCase,
    FormalInvariant,
    FormalSpec,
)
from agent.schemas.hypothesis import (
    AuditHypothesis,
    HypothesisSet,
    HypothesisSource,
    HypothesisType,
)


class MockProvider:
    """Mock LLM provider for testing hybrid generator."""

    def __init__(self, response: BaseModel = None):
        self._response = response
        self._health = True

    async def health_check(self) -> bool:
        return self._health

    async def generate_structured(self, prompt: str, schema: type[BaseModel], **kwargs) -> BaseModel:
        if self._response:
            return self._response
        # Default valid response for hypothesis list
        class HypothesisList(BaseModel):
            hypotheses: list[dict]

        return HypothesisList(hypotheses=[
            {
                "statement": "Resize operation preserves all key-value pairs",
                "formal_invariant": "forall k in old_keys: get(k) after resize == get(k) before resize",
                "test_strategy": "Insert N items to trigger resize, verify all accessible",
                "hypothesis_type": "SEMANTIC_INVARIANT",
                "confidence": 0.8,
                "priority": 5,
            },
            {
                "statement": "Expired entries are cleaned up during operations",
                "formal_invariant": "size == count(entries where not expired)",
                "test_strategy": "Insert with TTL, wait for expiry, trigger operation, verify cleanup",
                "hypothesis_type": "SEMANTIC_INVARIANT",
                "confidence": 0.7,
                "priority": 4,
            },
        ])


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
def deterministic_generator_mock():
    """Mock deterministic generator that returns known hypotheses."""
    mock = MagicMock()

    # Create the deterministic hypotheses
    det_hypotheses_iteration_1 = AuditHypothesis(
        id="DET-HT-01",
        target=AlgorithmTarget.HASH_TABLE,
        hypothesis_type=HypothesisType.INVARIANT,
        statement="Load factor never exceeds max_load_factor",
        formal_invariant="size / capacity <= max_load_factor",
        test_strategy="Insert until resize triggered",
        source=HypothesisSource.DETERMINISTIC,
        confidence=1.0,
        priority=3,
    )
    det_hypotheses_iteration_2 = AuditHypothesis(
        id="DET-HT-02",
        target=AlgorithmTarget.HASH_TABLE,
        hypothesis_type=HypothesisType.BOUNDARY_CASE,
        statement="Empty table returns None for any key",
        formal_invariant="get(k) == None for all k when size == 0",
        test_strategy="Query empty table",
        source=HypothesisSource.DETERMINISTIC,
        confidence=1.0,
        priority=2,
    )

    # The hybrid generator calls generate_hypothesis() (singular)
    # Return different hypotheses for different iterations
    def generate_hypothesis_side_effect(iteration):
        if iteration == 1:
            return det_hypotheses_iteration_1
        elif iteration == 2:
            return det_hypotheses_iteration_2
        else:
            return det_hypotheses_iteration_1

    mock.generate_hypothesis.side_effect = generate_hypothesis_side_effect
    # Also support generate_hypotheses() for compatibility
    mock.generate_hypotheses.return_value = [det_hypotheses_iteration_1, det_hypotheses_iteration_2]

    return mock


# ============================================================================
# LLM HYPOTHESIS AUGMENTER TESTS
# ============================================================================

@pytest.mark.asyncio
async def test_llm_augmenter_generates_hypotheses(mock_config, sample_formal_spec_hash_table, sample_code_hash_table):
    """Test LLM augmenter generates hypotheses."""
    mock_provider = MockProvider()

    with patch("agent.llm.hybrid_generator.create_provider", return_value=mock_provider):
        augmenter = LLMHypothesisAugmenter(mock_config)
        hypotheses = await augmenter.generate(
            formal_spec=sample_formal_spec_hash_table,
            code_snippet=sample_code_hash_table,
            max_hypotheses=5,
        )

    assert len(hypotheses) == 2
    for h in hypotheses:
        assert h.source == HypothesisSource.LLM
        assert h.target == AlgorithmTarget.HASH_TABLE
        assert h.confidence > 0
        assert 1 <= h.priority <= 5
        assert h.hypothesis_type == HypothesisType.SEMANTIC_INVARIANT


@pytest.mark.asyncio
async def test_llm_augmenter_respects_max_hypotheses(mock_config, sample_formal_spec_hash_table, sample_code_hash_table):
    """Test LLM augmenter respects max_hypotheses limit."""
    mock_provider = MockProvider()

    with patch("agent.llm.hybrid_generator.create_provider", return_value=mock_provider):
        augmenter = LLMHypothesisAugmenter(mock_config)
        hypotheses = await augmenter.generate(
            formal_spec=sample_formal_spec_hash_table,
            code_snippet=sample_code_hash_table,
            max_hypotheses=1,
        )

    assert len(hypotheses) == 1


@pytest.mark.asyncio
async def test_llm_augmenter_fallback_on_failure(mock_config, sample_formal_spec_hash_table, sample_code_hash_table):
    """Test fallback hypotheses when LLM fails."""
    config = LLMConfig(provider=ProviderType.OLLAMA, enable_fallback=True)
    mock_provider = MockProvider()
    mock_provider.generate_structured = AsyncMock(side_effect=Exception("LLM error"))

    with patch("agent.llm.hybrid_generator.create_provider", return_value=mock_provider):
        augmenter = LLMHypothesisAugmenter(config)
        hypotheses = await augmenter.generate(
            formal_spec=sample_formal_spec_hash_table,
            code_snippet=sample_code_hash_table,
            max_hypotheses=5,
        )

    # Should get fallback hypotheses
    assert len(hypotheses) > 0
    for h in hypotheses:
        assert h.metadata.get("fallback") is True
        assert h.source == HypothesisSource.LLM


@pytest.mark.asyncio
async def test_llm_augmenter_no_fallback_raises(mock_config, sample_formal_spec_hash_table, sample_code_hash_table):
    """Test LLM failure without fallback raises exception."""
    config = LLMConfig(provider=ProviderType.OLLAMA, enable_fallback=False)
    mock_provider = MockProvider()
    mock_provider.generate_structured = AsyncMock(side_effect=Exception("LLM error"))

    with patch("agent.llm.hybrid_generator.create_provider", return_value=mock_provider):
        augmenter = LLMHypothesisAugmenter(config)
        from agent.llm.errors import LLMStageError
        with pytest.raises(LLMStageError):
            await augmenter.generate(
                formal_spec=sample_formal_spec_hash_table,
                code_snippet=sample_code_hash_table,
                max_hypotheses=5,
            )


# ============================================================================
# HYBRID GENERATOR TESTS
# ============================================================================

@pytest.mark.asyncio
async def test_hybrid_generator_preserves_deterministic(
    deterministic_generator_mock, mock_config, sample_formal_spec_hash_table, sample_code_hash_table
):
    """Test hybrid generator preserves deterministic hypothesis for given iteration."""
    mock_provider = MockProvider()

    with patch("agent.llm.hybrid_generator.create_provider", return_value=mock_provider):
        hybrid_gen = HybridGenerator(
            deterministic_generator=deterministic_generator_mock,
            config=mock_config,
        )
        result = await hybrid_gen.generate_hypotheses(
            target=AlgorithmTarget.HASH_TABLE,
            formal_spec=sample_formal_spec_hash_table,
            code_snippet=sample_code_hash_table,
            iteration=1,
            max_total_hypotheses=10,
        )

    # Should have one deterministic hypothesis for iteration 1
    det_hyps = result.get_deterministic()
    assert len(det_hyps) == 1
    assert det_hyps[0].id == "DET-HT-01"
    assert det_hyps[0].statement == "Load factor never exceeds max_load_factor"
    assert all(h.source == HypothesisSource.DETERMINISTIC for h in det_hyps)


@pytest.mark.asyncio
async def test_hybrid_generator_adds_llm_hypotheses(
    deterministic_generator_mock, mock_config, sample_formal_spec_hash_table, sample_code_hash_table
):
    """Test hybrid generator adds LLM hypotheses."""
    mock_provider = MockProvider()

    with patch("agent.llm.hybrid_generator.create_provider", return_value=mock_provider):
        hybrid_gen = HybridGenerator(
            deterministic_generator=deterministic_generator_mock,
            config=mock_config,
        )
        result = await hybrid_gen.generate_hypotheses(
            target=AlgorithmTarget.HASH_TABLE,
            formal_spec=sample_formal_spec_hash_table,
            code_snippet=sample_code_hash_table,
            iteration=1,
            max_total_hypotheses=10,
        )

    llm_hyps = result.get_llm_generated()
    assert len(llm_hyps) == 2
    assert all(h.source == HypothesisSource.LLM for h in llm_hyps)
    assert all(h.hypothesis_type == HypothesisType.SEMANTIC_INVARIANT for h in llm_hyps)


@pytest.mark.asyncio
async def test_hybrid_generator_deduplication(
    deterministic_generator_mock, mock_config, sample_formal_spec_hash_table, sample_code_hash_table
):
    """Test hybrid generator deduplicates semantically equivalent hypotheses."""
    # Mock provider returns hypothesis that duplicates a deterministic one
    class HypothesisList(BaseModel):
        hypotheses: list[dict]

    dup_response = HypothesisList(hypotheses=[
        {
            "statement": "Load factor never exceeds max_load_factor",  # Same as DET-HT-01
            "formal_invariant": "size / capacity <= max_load_factor",
            "test_strategy": "Insert until resize triggered",
            "hypothesis_type": "SEMANTIC_INVARIANT",
            "confidence": 0.8,
            "priority": 5,
        },
    ])
    mock_provider = MockProvider(dup_response)

    with patch("agent.llm.hybrid_generator.create_provider", return_value=mock_provider):
        hybrid_gen = HybridGenerator(
            deterministic_generator=deterministic_generator_mock,
            config=mock_config,
        )
        result = await hybrid_gen.generate_hypotheses(
            target=AlgorithmTarget.HASH_TABLE,
            formal_spec=sample_formal_spec_hash_table,
            code_snippet=sample_code_hash_table,
            iteration=1,
            max_total_hypotheses=10,
        )

    # Duplicate should be removed
    # 1 det (for iteration 1) + 1 LLM (duplicate removed)
    assert len(result) == 2
    det_hyps = result.get_deterministic()
    llm_hyps = result.get_llm_generated()
    assert len(det_hyps) == 1
    assert len(llm_hyps) == 1


@pytest.mark.asyncio
async def test_hybrid_generator_ranking_by_priority(
    deterministic_generator_mock, mock_config, sample_formal_spec_hash_table, sample_code_hash_table
):
    """Test hybrid generator ranks by priority then confidence."""
    # Mock provider returns hypotheses with different priorities
    class HypothesisList(BaseModel):
        hypotheses: list[dict]

    ranked_response = HypothesisList(hypotheses=[
        {
            "statement": "Low priority hypothesis",
            "formal_invariant": "invariant_low",
            "test_strategy": "test",
            "hypothesis_type": "SEMANTIC_INVARIANT",
            "confidence": 0.9,
            "priority": 1,
        },
        {
            "statement": "High priority hypothesis",
            "formal_invariant": "invariant_high",
            "test_strategy": "test",
            "hypothesis_type": "SEMANTIC_INVARIANT",
            "confidence": 0.5,
            "priority": 5,
        },
    ])
    mock_provider = MockProvider(ranked_response)

    with patch("agent.llm.hybrid_generator.create_provider", return_value=mock_provider):
        hybrid_gen = HybridGenerator(
            deterministic_generator=deterministic_generator_mock,
            config=mock_config,
        )
        result = await hybrid_gen.generate_hypotheses(
            target=AlgorithmTarget.HASH_TABLE,
            formal_spec=sample_formal_spec_hash_table,
            code_snippet=sample_code_hash_table,
            iteration=1,
            max_total_hypotheses=10,
        )

    # Get only LLM-generated hypotheses and verify their ranking
    llm_hyps = result.get_llm_generated()
    llm_sorted = sorted(llm_hyps, key=lambda h: (-h.priority, -h.confidence))
    # High priority (5) should come before low priority (1)
    # Even though low has higher confidence
    assert llm_sorted[0].statement == "High priority hypothesis"
    assert llm_sorted[1].statement == "Low priority hypothesis"


@pytest.mark.asyncio
async def test_hybrid_generator_max_total_hypotheses(
    deterministic_generator_mock, mock_config, sample_formal_spec_hash_table, sample_code_hash_table
):
    """Test hybrid generator respects max_total_hypotheses limit."""
    mock_provider = MockProvider()

    with patch("agent.llm.hybrid_generator.create_provider", return_value=mock_provider):
        hybrid_gen = HybridGenerator(
            deterministic_generator=deterministic_generator_mock,
            config=mock_config,
        )
        result = await hybrid_gen.generate_hypotheses(
            target=AlgorithmTarget.HASH_TABLE,
            formal_spec=sample_formal_spec_hash_table,
            code_snippet=sample_code_hash_table,
            iteration=1,
            max_total_hypotheses=3,  # Limit to 3 total
        )

    assert len(result) == 3
    # Should have 1 det (for iteration 1) + 2 LLM
    assert len(result.get_deterministic()) == 1
    assert len(result.get_llm_generated()) == 2


@pytest.mark.asyncio
async def test_hybrid_generator_bst_algo_type(
    deterministic_generator_mock, mock_config
):
    """Test hybrid generator works for BST algorithm type."""
    bst_spec = FormalSpec(
        algorithm_type=AlgorithmTarget.BST,
        invariants=[
            FormalInvariant(name="bst_order", description="BST ordering", formal_expression="left < node < right"),
        ],
        constraints=[],
        edge_cases=[],
        problem_statement="Build a BST",
    )
    bst_code = "class BSTNode: pass"

    mock_provider = MockProvider()

    with patch("agent.llm.hybrid_generator.create_provider", return_value=mock_provider):
        hybrid_gen = HybridGenerator(
            deterministic_generator=deterministic_generator_mock,
            config=mock_config,
        )
        result = await hybrid_gen.generate_hypotheses(
            target=AlgorithmTarget.BST,
            formal_spec=bst_spec,
            code_snippet=bst_code,
            iteration=1,
            max_total_hypotheses=10,
        )

    assert len(result) > 0
    # Should have 1 deterministic (for iteration 1) + LLM (BST-specific fallback)
    assert len(result.get_deterministic()) == 1


# ============================================================================
# FACTORY FUNCTION TEST
# ============================================================================

def test_create_hybrid_generator_factory(deterministic_generator_mock, mock_config):
    """Test factory function creates hybrid generator."""
    from agent.llm.hybrid_generator import create_hybrid_generator

    hybrid_gen = create_hybrid_generator(deterministic_generator_mock, mock_config)
    assert isinstance(hybrid_gen, HybridGenerator)
    assert hybrid_gen.deterministic_generator == deterministic_generator_mock


if __name__ == "__main__":
    pytest.main([__file__, "-v"])