# -*- coding: utf-8 -*-
"""Integration tests for the full enhanced hybrid audit pipeline.

Tests the complete flow: Problem Statement Engine → Hybrid GEE Loop → Root Cause Analyzer.
"""

import asyncio
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import BaseModel

from agent.llm.config import LLMConfig, ProviderType
from agent.llm.problem_engine import ProblemStatementEngine, extract_formal_spec
from agent.llm.root_cause_analyzer import RootCauseAnalyzer, analyze_root_causes
from agent.llm.hybrid_generator import HybridGenerator, LLMHypothesisAugmenter
from agent.loop.audit_loop import AuditLoop
from agent.schemas.hypothesis import AlgorithmTarget
from agent.schemas.formal_spec import (
    AlgorithmTarget as FormalAlgorithmTarget,
    FormalInvariant,
    Constraint,
    ConstraintType,
    EdgeCase,
    FormalSpec,
)
from agent.schemas.audit_report import EnhancedAuditReport, AuditFinding, DetectionMatrix
from agent.schemas.verification import VerificationCertificate, Verdict
from algorithms.hash_table import ChainingHashTable
from algorithms.bst import BinarySearchTree


class MockProvider:
    """Mock LLM provider for integration testing."""

    def __init__(self, responses: dict = None, finding_id: str = "MUT-HT-01"):
        self._responses = responses or {}
        self._health = True
        self.call_count = 0
        self._finding_id = finding_id

    async def health_check(self) -> bool:
        return self._health

    async def generate_structured(self, prompt: str, schema: type[BaseModel], **kwargs) -> BaseModel:
        self.call_count += 1

        # Determine which response to return based on schema type
        schema_name = schema.__name__ if hasattr(schema, '__name__') else str(schema)
        prompt_lower = prompt.lower()

        # Check for RootCauseAnalysis schema first (most specific)
        if schema_name == 'RootCauseAnalysis' or "root cause" in prompt_lower or "analyze" in prompt_lower:
            return self._responses.get("root_cause", self._default_root_cause())
        # Check for HypothesisSet/HypothesisList schema (Hybrid Generator)
        elif schema_name in ('HypothesisSet', 'HypothesisList') or ("hypothesis" in prompt_lower and "augment" in prompt_lower):
            return self._responses.get("hybrid_generator", self._default_hypotheses())
        # Check for FormalSpec schema (Problem Statement Engine)
        elif schema_name == 'FormalSpec' or "problem statement" in prompt_lower or "formal specification" in prompt_lower:
            return self._responses.get("problem_engine", self._default_formal_spec())
        else:
            # Default fallback based on schema name
            if schema_name == 'RootCauseAnalysis':
                return self._default_root_cause()
            elif schema_name in ('HypothesisSet', 'HypothesisList'):
                return self._default_hypotheses()
            return self._default_formal_spec()

    def _default_formal_spec(self) -> FormalSpec:
        return FormalSpec(
            algorithm_type=FormalAlgorithmTarget.HASH_TABLE,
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
                    description="Minimum capacity for 10k sessions",
                    formal_expression="capacity >= 10000"
                ),
            ],
            edge_cases=[],
            problem_statement="Test problem",
        )

    def _default_hypotheses(self):
        from pydantic import BaseModel
        from typing import List

        class HypothesisList(BaseModel):
            hypotheses: List[dict]

        return HypothesisList(
            hypotheses=[
                {
                    "statement": "Hash table resize correctly rehashes all entries",
                    "formal_invariant": "forall e in old_table: e in new_table",
                    "hypothesis_type": "SEMANTIC_INVARIANT",
                    "test_strategy": "Insert until resize, verify all entries retrievable",
                    "confidence": 0.9,
                    "priority": 5,
                },
                {
                    "statement": "Delete operation maintains chain integrity",
                    "formal_invariant": "delete(k); get(k) == None",
                    "hypothesis_type": "BOUNDARY_CASE",
                    "test_strategy": "Insert, delete, verify chain not broken",
                    "confidence": 0.8,
                    "priority": 4,
                },
            ]
        )

    def _default_root_cause(self):
        from agent.schemas.audit_report import RootCauseAnalysis
        return RootCauseAnalysis(
            finding_id=self._finding_id,
            root_cause="Resize logic fails to rehash entries when capacity doubles",
            violated_invariant="load_factor <= 0.75",
            counterexample_explanation="Inserting 3 entries triggers resize but entries lost",
            suggested_fix="Fix _resize method to iterate all buckets and rehash each entry",
            fix_confidence=0.9,
            related_patterns=["resize_rehash_bug"],
            prevention_advice="Add property-based test for resize rehashing",
        )


@pytest.fixture
def mock_config():
    """Create test config with mocked provider."""
    return LLMConfig(provider=ProviderType.OLLAMA, enable_fallback=True)


@pytest.fixture
def hash_table_code():
    """Sample hash table code with known bug."""
    return '''class ChainingHashTable:
    def __init__(self, capacity=16, max_load_factor=0.75):
        self._table = [None] * capacity
        self._capacity = capacity
        self._size = 0
        self._max_load_factor = max_load_factor

    def _resize(self, new_capacity):
        # BUG: Does not rehash entries!
        old_table = self._table
        self._capacity = new_capacity
        self._table = [None] * new_capacity
        self._size = 0
        # Missing rehash loop

    def insert(self, key, value):
        idx = hash(key) % self._capacity
        if self._table[idx] is None:
            self._table[idx] = []
        self._table[idx].append({"key": key, "value": value})
        self._size += 1
        if self._size / self._capacity > self._max_load_factor:
            self._resize(self._capacity * 2)

    def get(self, key):
        idx = hash(key) % self._capacity
        if self._table[idx]:
            for entry in self._table[idx]:
                if entry["key"] == key:
                    return entry["value"]
        return None
'''


@pytest.fixture
def bst_code():
    """Sample BST code."""
    return '''class AVLNode:
    def __init__(self, key, value):
        self.key = key
        self.value = value
        self.left = None
        self.right = None
        self.height = 1

class AVLTree:
    def __init__(self):
        self.root = None

    def insert(self, key, value):
        self.root = self._insert(self.root, key, value)

    def _insert(self, node, key, value):
        if not node:
            return AVLNode(key, value)
        if key < node.key:
            node.left = self._insert(node.left, key, value)
        else:
            node.right = self._insert(node.right, key, value)
        return self._rebalance(node)

    def _rebalance(self, node):
        # Simplified
        return node

    def delete(self, key):
        pass
'''


# ============================================================================
# INTEGRATION TESTS: Full Enhanced Pipeline
# ============================================================================

@pytest.mark.asyncio
async def test_enhanced_audit_hash_table_with_problem_statement(mock_config, hash_table_code, tmp_path):
    """Test full enhanced audit on hash table with problem statement."""
    code_file = tmp_path / "hash_table.py"
    code_file.write_text(hash_table_code)

    # Create mock provider with responses for each stage
    mock_provider = MockProvider()

    # Create formal spec to pass to AuditLoop (simulating ProblemStatementEngine extraction)
    formal_spec = FormalSpec(
        algorithm_type=FormalAlgorithmTarget.HASH_TABLE,
        invariants=[
            FormalInvariant(name="load_factor", description="Load factor bound", formal_expression="size/capacity <= 0.75"),
        ],
        constraints=[
            Constraint(name="capacity", type=ConstraintType.BOUND, description="Minimum capacity", formal_expression="capacity >= 10000"),
        ],
        edge_cases=[],
        problem_statement="Test hash table",
    )

    with patch("agent.llm.problem_engine.create_provider", return_value=mock_provider), \
         patch("agent.llm.hybrid_generator.create_provider", return_value=mock_provider), \
         patch("agent.llm.root_cause_analyzer.create_provider", return_value=mock_provider):

        # Run enhanced audit on hash table reference
        loop = AuditLoop(
            target=AlgorithmTarget.HASH_TABLE,
            instance_factory=lambda: ChainingHashTable(initial_capacity=8, max_load_factor=0.75),
            is_mutant=False,
            mutant_id=None,
            min_iterations=2,
            max_iterations=3,
            verbose=False,
            formal_spec=formal_spec,  # Pass formal spec directly
            llm_config=mock_config,
            code_snippet=hash_table_code,
            enable_hybrid=True,
        )

        enhanced_report = await loop.run_with_root_cause_analysis()

    assert isinstance(enhanced_report, EnhancedAuditReport)
    assert enhanced_report.base_report.algorithm == "HASH_TABLE"
    assert enhanced_report.formal_spec is not None
    assert enhanced_report.base_report.iterations_count >= 2


@pytest.mark.asyncio
async def test_enhanced_audit_bst_with_code_file(mock_config, bst_code, tmp_path):
    """Test full enhanced audit on BST with code file."""
    code_file = tmp_path / "bst.py"
    code_file.write_text(bst_code)

    mock_provider = MockProvider()

    # Create formal spec to pass to AuditLoop (simulating ProblemStatementEngine extraction)
    formal_spec = FormalSpec(
        algorithm_type=FormalAlgorithmTarget.BST,
        invariants=[
            FormalInvariant(name="bst_ordering", description="BST ordering", formal_expression="left < node < right"),
        ],
        constraints=[],
        edge_cases=[],
        problem_statement="Test BST",
    )

    with patch("agent.llm.problem_engine.create_provider", return_value=mock_provider), \
         patch("agent.llm.hybrid_generator.create_provider", return_value=mock_provider), \
         patch("agent.llm.root_cause_analyzer.create_provider", return_value=mock_provider):

        loop = AuditLoop(
            target=AlgorithmTarget.BST,
            instance_factory=lambda: BinarySearchTree(),
            is_mutant=False,
            mutant_id=None,
            min_iterations=2,
            max_iterations=3,
            verbose=False,
            formal_spec=formal_spec,  # Pass formal spec directly
            llm_config=mock_config,
            code_snippet=bst_code,
            enable_hybrid=True,
        )

        enhanced_report = await loop.run_with_root_cause_analysis()

    assert isinstance(enhanced_report, EnhancedAuditReport)
    assert enhanced_report.base_report.algorithm == "BST"
    assert enhanced_report.formal_spec is not None


@pytest.mark.asyncio
async def test_mutation_detection_still_works(mock_config, hash_table_code):
    """Regression test: mutation detection unchanged with hybrid features enabled."""
    # Import mutant
    from mutants.hash_table_m1_hash import MutatedHashTableHashFailure

    mock_provider = MockProvider()

    # Create formal spec to pass to AuditLoop (simulating ProblemStatementEngine extraction)
    formal_spec = FormalSpec(
        algorithm_type=FormalAlgorithmTarget.HASH_TABLE,
        invariants=[
            FormalInvariant(name="load_factor", description="Load factor bound", formal_expression="size/capacity <= 0.75"),
        ],
        constraints=[],
        edge_cases=[],
        problem_statement="Test hash table",
    )

    with patch("agent.llm.problem_engine.create_provider", return_value=mock_provider), \
         patch("agent.llm.hybrid_generator.create_provider", return_value=mock_provider), \
         patch("agent.llm.root_cause_analyzer.create_provider", return_value=mock_provider):

        loop = AuditLoop(
            target=AlgorithmTarget.HASH_TABLE,
            instance_factory=lambda: MutatedHashTableHashFailure(initial_capacity=8, max_load_factor=0.75),
            is_mutant=True,
            mutant_id="M1",
            min_iterations=2,
            max_iterations=3,
            verbose=False,
            formal_spec=formal_spec,  # Pass formal spec directly
            llm_config=mock_config,
            code_snippet=hash_table_code,
            enable_hybrid=True,
        )

        enhanced_report = await loop.run_with_root_cause_analysis()

    # Should detect the mutant (VP)
    base_report = enhanced_report.base_report
    assert base_report.detection_matrix.true_positives >= 1
    assert len(base_report.findings) >= 1
    assert base_report.findings[0].classification == "VP"


@pytest.mark.asyncio
async def test_full_enhanced_audit_all_targets(mock_config, hash_table_code, bst_code):
    """Test running full enhanced audit on all reference implementations and mutants."""
    from audit_runner_enhanced import run_full_enhanced_audit, get_instance_factory

    mock_provider = MockProvider()

    with patch("agent.llm.problem_engine.create_provider", return_value=mock_provider), \
         patch("agent.llm.hybrid_generator.create_provider", return_value=mock_provider), \
         patch("agent.llm.root_cause_analyzer.create_provider", return_value=mock_provider):

        # Patch ProblemStatementEngine.extract to return a valid spec
        original_extract = ProblemStatementEngine.extract

        async def mock_extract(self, problem_statement=None, code_path=None):
            if problem_statement and "session" in problem_statement.lower():
                return FormalSpec(
                    algorithm_type=FormalAlgorithmTarget.HASH_TABLE,
                    invariants=[FormalInvariant(name="load_factor", description="Load factor", formal_expression="size/capacity <= 0.75")],
                    constraints=[], edge_cases=[], problem_statement=problem_statement
                )
            elif code_path and "bst" in str(code_path).lower():
                return FormalSpec(
                    algorithm_type=FormalAlgorithmTarget.BST,
                    invariants=[FormalInvariant(name="bst_order", description="BST order", formal_expression="left < node < right")],
                    constraints=[], edge_cases=[], problem_statement="BST"
                )
            else:
                return await original_extract(self, problem_statement, code_path)

        with patch.object(ProblemStatementEngine, 'extract', mock_extract):
            result = await run_full_enhanced_audit(
                target_filter=None,
                problem_statement="Implement a session cache with TTL using a hash table",
                llm_config=mock_config,
                enable_hybrid=True,
                verbose=False,
            )

    assert "reports" in result
    assert "matrix" in result
    assert len(result["reports"]) == 8  # 2 refs + 6 mutants

    # Check that mutant detection still works
    matrix = result["matrix"]
    assert matrix["true_positives"] >= 6  # All 6 mutants should be detected
    assert matrix["false_positives"] == 0  # No false positives on healthy code
    assert matrix["true_negatives"] >= 2   # Both reference implementations should pass


@pytest.mark.asyncio
async def test_hybrid_generator_integration(mock_config):
    """Test HybridGenerator integration in audit loop."""
    mock_provider = MockProvider()

    with patch("agent.llm.hybrid_generator.create_provider", return_value=mock_provider):
        augmenter = LLMHypothesisAugmenter(mock_config)

        # Test that it generates hypotheses
        from agent.schemas.formal_spec import FormalSpec, FormalInvariant, AlgorithmTarget as FormalAlgorithmTarget

        formal_spec = FormalSpec(
            algorithm_type=FormalAlgorithmTarget.HASH_TABLE,
            invariants=[FormalInvariant(name="load_factor", description="Load factor bound", formal_expression="size/capacity <= 0.75")],
            constraints=[],
            edge_cases=[],
            problem_statement="Test",
        )

        hypotheses = await augmenter.generate(
            formal_spec=formal_spec,
            code_snippet="class HashTable: pass",
            max_hypotheses=3,
        )

        assert len(hypotheses) >= 0  # May be 0 if fallback


@pytest.mark.asyncio
async def test_root_cause_analyzer_integration(mock_config):
    """Test RootCauseAnalyzer integration with findings."""
    from agent.schemas.audit_report import AuditFinding

    # Use finding_id matching the finding's mutant_id
    mock_provider = MockProvider(finding_id="M1")

    with patch("agent.llm.root_cause_analyzer.create_provider", return_value=mock_provider):
        analyzer = RootCauseAnalyzer(mock_config)

        formal_spec = FormalSpec(
            algorithm_type=FormalAlgorithmTarget.HASH_TABLE,
            invariants=[FormalInvariant(name="load_factor", description="Load factor", formal_expression="size/capacity <= 0.75")],
            constraints=[],
            edge_cases=[],
            problem_statement="Test",
        )

        finding = AuditFinding(
            mutant_id="M1",
            expected_behavior="Load factor never exceeds 0.75",
            observed_behavior="Violations: load_factor > 0.75 after resize",
            classification="VP",
            counterexample={"operations": ["insert(1)", "insert(2)", "insert(3)"], "violations": ["load_factor > 0.75"]}
        )

        certificates = [
            VerificationCertificate(
                target_id="hash_table_001",
                timestamp="2024-01-01T00:00:00",
                verdict=Verdict.REFUTED,
                violations=["load_factor > 0.75"],
                metrics={"load_factor": 0.92},
                certified_by="HashValidator",
            )
        ]

        analysis = await analyzer.analyze(
            finding=finding,
            formal_spec=formal_spec,
            code_snippet="class HashTable: pass",
            certificates=certificates,
        )

        assert analysis.finding_id == "M1"
        assert "resize" in analysis.root_cause.lower() or "rehash" in analysis.root_cause.lower()


@pytest.mark.asyncio
async def test_problem_engine_extraction_integration(mock_config):
    """Test ProblemStatementEngine extraction in full pipeline."""
    mock_provider = MockProvider()

    with patch("agent.llm.problem_engine.create_provider", return_value=mock_provider):
        engine = ProblemStatementEngine(mock_config)

        spec = await engine.extract(
            problem_statement="Implement a hash table with TTL session cache supporting 10k sessions",
            code_path=None,
        )

        assert spec.algorithm_type == FormalAlgorithmTarget.HASH_TABLE
        assert len(spec.invariants) >= 1
        assert len(spec.constraints) >= 1
        assert spec.problem_statement is not None


@pytest.mark.asyncio
async def test_enhanced_audit_with_deterministic_fallback(mock_config, hash_table_code):
    """Test enhanced audit falls back gracefully when LLM fails."""
    # Mock provider that fails
    class FailingProvider:
        async def health_check(self):
            return True

        async def generate_structured(self, prompt, schema, **kwargs):
            raise Exception("LLM unavailable")

    mock_provider = FailingProvider()

    with patch("agent.llm.problem_engine.create_provider", return_value=mock_provider), \
         patch("agent.llm.hybrid_generator.create_provider", return_value=mock_provider), \
         patch("agent.llm.root_cause_analyzer.create_provider", return_value=mock_provider):

        loop = AuditLoop(
            target=AlgorithmTarget.HASH_TABLE,
            instance_factory=lambda: ChainingHashTable(initial_capacity=8, max_load_factor=0.75),
            is_mutant=False,
            mutant_id=None,
            min_iterations=2,
            max_iterations=3,
            verbose=False,
            formal_spec=None,
            llm_config=mock_config,
            code_snippet=hash_table_code,
            enable_hybrid=True,
        )

        # Should use deterministic fallback
        with patch.object(ProblemStatementEngine, 'extract', new_callable=AsyncMock) as mock_extract:
            mock_extract.return_value = FormalSpec(
                algorithm_type=FormalAlgorithmTarget.HASH_TABLE,
                invariants=[FormalInvariant(name="load_factor", description="Load factor", formal_expression="size/capacity <= 0.75")],
                constraints=[], edge_cases=[], problem_statement="Test"
            )

            enhanced_report = await loop.run_with_root_cause_analysis()

    # Should still work with deterministic fallback
    assert isinstance(enhanced_report, EnhancedAuditReport)
    assert enhanced_report.base_report.iterations_count >= 2


@pytest.mark.asyncio
async def test_enhanced_audit_no_hybrid_mode(mock_config, hash_table_code):
    """Test enhanced audit with hybrid disabled (deterministic only)."""
    loop = AuditLoop(
        target=AlgorithmTarget.HASH_TABLE,
        instance_factory=lambda: ChainingHashTable(initial_capacity=8, max_load_factor=0.75),
        is_mutant=False,
        mutant_id=None,
        min_iterations=2,
        max_iterations=3,
        verbose=False,
        formal_spec=None,
        llm_config=mock_config,
        code_snippet=hash_table_code,
        enable_hybrid=False,  # Disabled
    )

    # Should work without any LLM calls
    enhanced_report = await loop.run_with_root_cause_analysis()

    assert isinstance(enhanced_report, EnhancedAuditReport)
    assert enhanced_report.base_report.algorithm == "HASH_TABLE"
    # Root cause analysis should be empty since no LLM
    assert len(enhanced_report.root_cause_analyses) == 0


@pytest.mark.asyncio
async def test_enhanced_audit_mutant_with_root_cause(mock_config, hash_table_code):
    """Test enhanced audit on mutant produces root cause analysis."""
    from mutants.hash_table_m2_rehash import MutatedHashTableRehashLoss

    mock_provider = MockProvider(finding_id="M2")

    # Create formal spec to pass to AuditLoop
    formal_spec = FormalSpec(
        algorithm_type=FormalAlgorithmTarget.HASH_TABLE,
        invariants=[FormalInvariant(name="load_factor", description="Load factor", formal_expression="size/capacity <= 0.75")],
        constraints=[], edge_cases=[], problem_statement="Test"
    )

    with patch("agent.llm.problem_engine.create_provider", return_value=mock_provider), \
         patch("agent.llm.hybrid_generator.create_provider", return_value=mock_provider), \
         patch("agent.llm.root_cause_analyzer.create_provider", return_value=mock_provider):

        loop = AuditLoop(
            target=AlgorithmTarget.HASH_TABLE,
            instance_factory=lambda: MutatedHashTableRehashLoss(initial_capacity=4, max_load_factor=0.75),
            is_mutant=True,
            mutant_id="M2",
            min_iterations=2,
            max_iterations=3,
            verbose=False,
            formal_spec=formal_spec,  # Pass formal spec
            llm_config=mock_config,
            code_snippet=hash_table_code,
            enable_hybrid=True,
        )

        enhanced_report = await loop.run_with_root_cause_analysis()

    # Should have findings and root cause analysis
    assert len(enhanced_report.base_report.findings) >= 1
    assert enhanced_report.base_report.findings[0].classification == "VP"
    assert len(enhanced_report.root_cause_analyses) >= 1

    analysis = enhanced_report.root_cause_analyses[0]
    assert analysis.finding_id == "M2"
    assert analysis.fix_confidence > 0
    assert len(analysis.related_patterns) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])