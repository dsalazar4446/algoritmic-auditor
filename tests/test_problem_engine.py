"""Unit tests for Problem Statement Engine."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import BaseModel, Field

from agent.llm.config import LLMConfig, ProviderType
from agent.llm.problem_engine import ProblemStatementEngine, extract_formal_spec
from agent.schemas.formal_spec import (
    AlgorithmTarget,
    Constraint,
    ConstraintType,
    EdgeCase,
    FormalInvariant,
    FormalSpec,
)


class MockProvider:
    """Mock LLM provider for testing."""

    def __init__(self, response: FormalSpec = None):
        self._response = response
        self._health = True

    async def health_check(self) -> bool:
        return self._health

    async def generate_structured(self, prompt: str, schema: type[BaseModel], **kwargs) -> BaseModel:
        if self._response:
            return self._response
        # Default valid response
        return FormalSpec(
            algorithm_type=AlgorithmTarget.HASH_TABLE,
            invariants=[
                FormalInvariant(
                    name="test_invariant",
                    description="Test",
                    formal_expression="true",
                )
            ],
            constraints=[],
            edge_cases=[],
            problem_statement="test",
        )


@pytest.fixture
def mock_config():
    """Create a test config with mocked provider."""
    config = LLMConfig(provider=ProviderType.OLLAMA)
    return config


@pytest.fixture
def sample_problem_hash_table():
    """Sample problem statement for hash table."""
    return """Implement a session cache with TTL using a hash table.
    Sessions have a maximum lifetime of 30 minutes.
    The cache should support up to 10,000 concurrent sessions.
    Lookup must be O(1) average case."""


@pytest.fixture
def sample_problem_bst():
    """Sample problem statement for BST."""
    return """Build a balanced BST for a product catalog.
    Products have unique IDs and prices.
    Must maintain sorted order by ID.
    Search, insert, delete should be O(log n).
    Tree height must stay within 2*log2(n+1)."""


@pytest.fixture
def sample_hash_table_code():
    """Sample hash table code for testing."""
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
'''


# ============================================================================
# NL EXTRACTION TESTS
# ============================================================================

@pytest.mark.asyncio
async def test_nl_to_formal_spec_hash_table(mock_config, sample_problem_hash_table):
    """Test NL to FormalSpec for hash table."""
    expected_spec = FormalSpec(
        algorithm_type=AlgorithmTarget.HASH_TABLE,
        invariants=[
            FormalInvariant(name="load_factor", description="Load factor bound", formal_expression="size/capacity <= 0.75", algorithm_specific=True),
        ],
        constraints=[
            Constraint(name="capacity", type=ConstraintType.BOUND, description="10k sessions", formal_expression="capacity >= 10000"),
        ],
        edge_cases=[
            EdgeCase(name="ttl_expiry", description="TTL expiry", test_scenario="Wait past TTL"),
        ],
        problem_statement=sample_problem_hash_table,
    )

    mock_provider = MockProvider(expected_spec)

    with patch("agent.llm.problem_engine.create_provider", return_value=mock_provider):
        engine = ProblemStatementEngine(mock_config)
        spec = await engine.extract(problem_statement=sample_problem_hash_table)

    assert spec.algorithm_type == AlgorithmTarget.HASH_TABLE
    assert len(spec.invariants) >= 1
    assert len(spec.constraints) >= 1
    assert spec.problem_statement == sample_problem_hash_table


@pytest.mark.asyncio
async def test_nl_to_formal_spec_bst(mock_config, sample_problem_bst):
    """Test NL to FormalSpec for BST."""
    expected_spec = FormalSpec(
        algorithm_type=AlgorithmTarget.BST,
        invariants=[
            FormalInvariant(name="bst_ordering", description="BST ordering", formal_expression="left < node < right", algorithm_specific=True),
        ],
        constraints=[
            Constraint(name="complexity", type=ConstraintType.COMPLEXITY, description="O(log n)", formal_expression="O(log n)"),
        ],
        edge_cases=[],
        problem_statement=sample_problem_bst,
    )

    mock_provider = MockProvider(expected_spec)

    with patch("agent.llm.problem_engine.create_provider", return_value=mock_provider):
        engine = ProblemStatementEngine(mock_config)
        spec = await engine.extract(problem_statement=sample_problem_bst)

    assert spec.algorithm_type == AlgorithmTarget.BST
    assert len(spec.invariants) >= 1
    assert spec.problem_statement == sample_problem_bst


# ============================================================================
# CODE FILE EXTRACTION TESTS
# ============================================================================

@pytest.mark.asyncio
async def test_code_file_extraction_hash_table(mock_config, sample_hash_table_code, tmp_path):
    """Test deterministic extraction from hash table code file."""
    code_file = tmp_path / "hash_table.py"
    code_file.write_text(sample_hash_table_code)

    engine = ProblemStatementEngine(mock_config)
    # Mock provider to fail so fallback is used
    mock_provider = MockProvider()
    mock_provider._health = False  # Will trigger fallback

    with patch("agent.llm.problem_engine.create_provider", return_value=mock_provider):
        spec = await engine.extract(code_path=code_file)

    assert spec.algorithm_type == AlgorithmTarget.HASH_TABLE
    assert "Extracted from code analysis" in spec.problem_statement


@pytest.mark.asyncio
async def test_code_file_extraction_bst(mock_config, tmp_path):
    """Test deterministic extraction from BST code file."""
    bst_code = '''class AVLNode:
    def __init__(self, key, value):
        self.key = key
        self.value = value
        self.left = None
        self.right = None
        self.height = 1

class AVLTree:
    def insert(self, key, value):
        pass
    def delete(self, key):
        pass
'''
    code_file = tmp_path / "bst.py"
    code_file.write_text(bst_code)

    engine = ProblemStatementEngine(mock_config)
    mock_provider = MockProvider()
    mock_provider._health = False

    with patch("agent.llm.problem_engine.create_provider", return_value=mock_provider):
        spec = await engine.extract(code_path=code_file)

    assert spec.algorithm_type == AlgorithmTarget.BST


# ============================================================================
# FALLBACK TESTS
# ============================================================================

@pytest.mark.asyncio
async def test_fallback_deterministic_hash_table(mock_config, sample_problem_hash_table):
    """Test deterministic fallback when LLM unavailable."""
    mock_provider = MockProvider()
    mock_provider._health = False

    with patch("agent.llm.problem_engine.create_provider", return_value=mock_provider):
        engine = ProblemStatementEngine(mock_config)
        spec = await engine.extract(problem_statement=sample_problem_hash_table)

    # Fallback should still detect hash table from keywords
    assert spec.algorithm_type == AlgorithmTarget.HASH_TABLE
    assert len(spec.invariants) > 0  # Should have default invariants


@pytest.mark.asyncio
async def test_fallback_deterministic_bst(mock_config, sample_problem_bst):
    """Test deterministic fallback for BST."""
    mock_provider = MockProvider()
    mock_provider._health = True  # Health check passes
    # But generate_structured will raise to trigger fallback
    mock_provider.generate_structured = AsyncMock(side_effect=Exception("LLM error"))

    with patch("agent.llm.problem_engine.create_provider", return_value=mock_provider):
        engine = ProblemStatementEngine(mock_config)
        spec = await engine.extract(problem_statement=sample_problem_bst)

    assert spec.algorithm_type == AlgorithmTarget.BST
    assert len(spec.invariants) > 0
    assert "bst" in spec.problem_statement.lower()


# ============================================================================
# EDGE CASES
# ============================================================================

@pytest.mark.asyncio
async def test_no_input_returns_generic(mock_config):
    """Test that no input returns generic spec."""
    engine = ProblemStatementEngine(mock_config)
    mock_provider = MockProvider()
    mock_provider._health = False

    with patch("agent.llm.problem_engine.create_provider", return_value=mock_provider):
        spec = await engine.extract()

    assert spec.algorithm_type == AlgorithmTarget.GENERIC


@pytest.mark.asyncio
async def test_llm_failure_with_fallback_enabled(mock_config, sample_problem_hash_table):
    """Test LLM failure with fallback enabled returns deterministic result."""
    config = LLMConfig(provider=ProviderType.OLLAMA, enable_fallback=True)

    mock_provider = MockProvider()
    mock_provider._health = True  # Health check passes
    # But generate_structured will raise
    mock_provider.generate_structured = AsyncMock(side_effect=Exception("LLM error"))

    with patch("agent.llm.problem_engine.create_provider", return_value=mock_provider):
        engine = ProblemStatementEngine(config)
        spec = await engine.extract(problem_statement=sample_problem_hash_table)

    assert spec.algorithm_type == AlgorithmTarget.HASH_TABLE


@pytest.mark.asyncio
async def test_llm_failure_without_fallback_raises(mock_config, sample_problem_hash_table):
    """Test LLM failure without fallback raises exception."""
    config = LLMConfig(provider=ProviderType.OLLAMA, enable_fallback=False)

    mock_provider = MockProvider()
    mock_provider._health = True
    mock_provider.generate_structured = AsyncMock(side_effect=Exception("LLM error"))

    with patch("agent.llm.problem_engine.create_provider", return_value=mock_provider):
        engine = ProblemStatementEngine(config)
        from agent.llm.errors import LLMStageError
        with pytest.raises(LLMStageError):
            await engine.extract(problem_statement=sample_problem_hash_table)


# ============================================================================
# CONSTRAINT EXTRACTION FROM CODE
# ============================================================================

@pytest.mark.asyncio
async def test_constraint_extraction_from_code_constants(mock_config, tmp_path):
    """Test that constants in code are extracted as constraints."""
    code_with_constants = '''class HashTable:
    MAX_LOAD_FACTOR = 0.8
    INITIAL_CAPACITY = 32

    def __init__(self):
        pass
'''
    code_file = tmp_path / "hash.py"
    code_file.write_text(code_with_constants)

    engine = ProblemStatementEngine(mock_config)
    mock_provider = MockProvider()
    mock_provider._health = False

    with patch("agent.llm.problem_engine.create_provider", return_value=mock_provider):
        spec = await engine.extract(code_path=code_file)

    # Check that constraints were extracted from constants
    constraint_names = [c.name for c in spec.constraints]
    assert any("load_factor" in n for n in constraint_names)
    assert any("capacity" in n for n in constraint_names)


# ============================================================================
# CONVENIENCE FUNCTION TEST
# ============================================================================

@pytest.mark.asyncio
async def test_extract_formal_spec_convenience(mock_config, sample_problem_hash_table):
    """Test the convenience function."""
    expected_spec = FormalSpec(
        algorithm_type=AlgorithmTarget.HASH_TABLE,
        invariants=[FormalInvariant(name="test", description="Test", formal_expression="true")],
        constraints=[],
        edge_cases=[],
        problem_statement=sample_problem_hash_table,
    )

    mock_provider = MockProvider(expected_spec)

    with patch("agent.llm.problem_engine.create_provider", return_value=mock_provider):
        spec = await extract_formal_spec(
            problem_statement=sample_problem_hash_table,
            config=mock_config,
        )

    assert spec.algorithm_type == AlgorithmTarget.HASH_TABLE


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])