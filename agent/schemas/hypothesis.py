"""
Esquema de Hipótesis Algorítmicas y Casos Límite.

Extended with LLM-generated hypothesis types and metadata for hybrid generation.
"""
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class HypothesisType(str, Enum):
    """Types of audit hypotheses.

    Deterministic (existing):
    - INVARIANT: Structural invariants from validators
    - COMPLEXITY: Time/space complexity bounds
    - BOUNDARY_CASE: Edge cases from spec
    - MUTATION_DETECTION: Mutant detection verification

    LLM-generated (new):
    - SEMANTIC_INVARIANT: Business logic / domain properties
    - CONCURRENCY_HAZARD: Race conditions, thread safety
    - MEMORY_SAFETY: Memory leaks, use-after-free
    - API_CONTRACT: Pre/post conditions from documentation
    """
    # Deterministic types
    INVARIANT = "INVARIANT"
    COMPLEXITY = "COMPLEXITY"
    BOUNDARY_CASE = "BOUNDARY_CASE"
    MUTATION_DETECTION = "MUTATION_DETECTION"

    # LLM-generated semantic types
    SEMANTIC_INVARIANT = "SEMANTIC_INVARIANT"
    CONCURRENCY_HAZARD = "CONCURRENCY_HAZARD"
    MEMORY_SAFETY = "MEMORY_SAFETY"
    API_CONTRACT = "API_CONTRACT"


class AlgorithmTarget(str, Enum):
    HASH_TABLE = "HASH_TABLE"
    BST = "BST"


class HypothesisStatus(str, Enum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    REFUTED = "REFUTED"
    INCONCLUSIVE = "INCONCLUSIVE"


class HypothesisSource(str, Enum):
    """Source of the hypothesis."""
    DETERMINISTIC = "deterministic"
    LLM = "llm"


class AuditHypothesis(BaseModel):
    """Complete audit hypothesis with metadata for hybrid generation."""

    id: str = Field(description="Unique identifier (e.g., HYP-HT-01)")
    target: AlgorithmTarget = Field(description="Target algorithm")
    hypothesis_type: HypothesisType = Field(description="Type of hypothesis")
    statement: str = Field(description="Natural language statement")
    formal_invariant: str = Field(description="Mathematical/logic expression")
    test_strategy: str = Field(description="How to test this hypothesis")
    status: HypothesisStatus = Field(default=HypothesisStatus.PENDING, description="Verification status")
    counterexample: Optional[Dict[str, Any]] = Field(default=None, description="Counterexample if refuted")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata (seed, iteration)")

    # NEW FIELDS for hybrid generation
    source: HypothesisSource = Field(
        default=HypothesisSource.DETERMINISTIC,
        description="Source: deterministic rules or LLM"
    )
    confidence: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Confidence score (0-1) for LLM hypotheses"
    )
    priority: int = Field(
        default=3,
        ge=1,
        le=10,
        description="Testing priority (1-10, 10=highest)"
    )

    @property
    def is_deterministic(self) -> bool:
        return self.source == HypothesisSource.DETERMINISTIC

    @property
    def is_llm_generated(self) -> bool:
        return self.source == HypothesisSource.LLM

    @property
    def is_high_priority(self) -> bool:
        return self.priority >= 4

    @property
    def is_high_confidence(self) -> bool:
        return self.confidence >= 0.8


class HypothesisSet(BaseModel):
    """Collection of hypotheses with merge/deduplication support."""

    hypotheses: List[AuditHypothesis] = Field(default_factory=list)

    def add(self, hypothesis: AuditHypothesis) -> None:
        """Add hypothesis, checking for duplicates."""
        if not self._is_duplicate(hypothesis):
            self.hypotheses.append(hypothesis)

    def add_all(self, hypotheses: List[AuditHypothesis]) -> int:
        """Add multiple hypotheses, return count added."""
        count = 0
        for h in hypotheses:
            if not self._is_duplicate(h):
                self.hypotheses.append(h)
                count += 1
        return count

    def _is_duplicate(self, hypothesis: AuditHypothesis) -> bool:
        """Check if hypothesis is semantically duplicate of existing."""
        for existing in self.hypotheses:
            if self._semantically_equivalent(existing, hypothesis):
                return True
        return False

    def _semantically_equivalent(self, h1: AuditHypothesis, h2: AuditHypothesis) -> bool:
        """Check semantic equivalence (simple text-based for now)."""
        # Simple check: same type and very similar formal invariant
        if h1.hypothesis_type != h2.hypothesis_type:
            return False
        # Compare formal invariants (normalize whitespace)
        inv1 = " ".join(h1.formal_invariant.split())
        inv2 = " ".join(h2.formal_invariant.split())
        if inv1 == inv2:
            return True
        # Compare statements
        stmt1 = " ".join(h1.statement.lower().split())
        stmt2 = " ".join(h2.statement.lower().split())
        if stmt1 == stmt2:
            return True
        return False

    def get_by_type(self, hypothesis_type: HypothesisType) -> List[AuditHypothesis]:
        """Get hypotheses by type."""
        return [h for h in self.hypotheses if h.hypothesis_type == hypothesis_type]

    def get_by_source(self, source: HypothesisSource) -> List[AuditHypothesis]:
        """Get hypotheses by source."""
        return [h for h in self.hypotheses if h.source == source]

    def get_sorted_by_priority(self) -> List[AuditHypothesis]:
        """Get hypotheses sorted by priority (highest first), then confidence."""
        return sorted(
            self.hypotheses,
            key=lambda h: (-h.priority, -h.confidence)
        )

    def get_deterministic(self) -> List[AuditHypothesis]:
        """Get deterministic hypotheses."""
        return self.get_by_source(HypothesisSource.DETERMINISTIC)

    def get_llm_generated(self) -> List[AuditHypothesis]:
        """Get LLM-generated hypotheses."""
        return self.get_by_source(HypothesisSource.LLM)

    def __len__(self) -> int:
        return len(self.hypotheses)

    def __iter__(self):
        return iter(self.hypotheses)