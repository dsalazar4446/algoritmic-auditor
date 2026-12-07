"""Formal Specification schemas for Hybrid AI-Enhanced Auditor.

Defines the Pydantic models for converting natural language problem statements
into formal specifications suitable for automated algorithmic auditing.
"""

from enum import Enum
from functools import partial
from typing import Annotated, List, Optional

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


def _bounded_utf8(value: str, *, limit: int) -> str:
    """Bound model-supplied data without an LLM dependency or input disclosure."""
    if len(value.encode("utf-8")) > limit:
        raise ValueError("Output text exceeds its byte limit")
    return value


Identifier = Annotated[str, Field(max_length=200)]
OutputText = Annotated[str, AfterValidator(partial(_bounded_utf8, limit=8192))]
OutputCode = Annotated[str, AfterValidator(partial(_bounded_utf8, limit=32768))]
OriginalStatement = Annotated[str, AfterValidator(partial(_bounded_utf8, limit=16384))]


class LLMOutputModel(BaseModel):
    """Strict model data only; never silently accept execution/identity fields."""

    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)


class AlgorithmTarget(str, Enum):
    """Supported algorithm targets for auditing."""
    HASH_TABLE = "HASH_TABLE"
    BST = "BST"
    GENERIC = "GENERIC"


class ConstraintType(str, Enum):
    """Types of constraints in a formal specification."""
    PRECONDITION = "precondition"
    BOUND = "bound"
    COMPLEXITY = "complexity"
    RESOURCE = "resource"


class FormalInvariant(LLMOutputModel):
    """A formal invariant - a mathematical property that must always hold."""

    name: Identifier = Field(
        description="Unique identifier for this invariant"
    )
    description: OutputText = Field(
        description="Human-readable description of the invariant"
    )
    formal_expression: OutputText = Field(
        description="Mathematical/logic expression (e.g., 'size / capacity <= 0.75')"
    )
    algorithm_specific: bool = Field(
        default=True,
        description="Whether this invariant is specific to the algorithm type"
    )


class Constraint(LLMOutputModel):
    """A constraint on the algorithm (precondition, bound, complexity, resource)."""

    name: Identifier = Field(
        description="Unique identifier for this constraint"
    )
    type: ConstraintType = Field(
        strict=False,
        description="Type of constraint"
    )
    description: OutputText = Field(
        description="Human-readable description"
    )
    formal_expression: Optional[OutputText] = Field(
        default=None,
        description="Optional formal expression (e.g., 'capacity >= 10000')"
    )


class EdgeCase(LLMOutputModel):
    """An edge case scenario that needs specific testing."""

    name: Identifier = Field(
        description="Unique identifier for this edge case"
    )
    description: OutputText = Field(
        description="Human-readable description of the edge case"
    )
    test_scenario: OutputText = Field(
        description="How to trigger this edge case in a test"
    )


class ComplexitySpec(LLMOutputModel):
    """Complexity requirements for the algorithm."""

    time_best: Optional[OutputText] = Field(
        default=None,
        description="Best case time complexity (e.g., 'O(1)')"
    )
    time_average: Optional[OutputText] = Field(
        default=None,
        description="Average case time complexity (e.g., 'O(log n)')"
    )
    time_worst: Optional[OutputText] = Field(
        default=None,
        description="Worst case time complexity (e.g., 'O(n)')"
    )
    space: Optional[OutputText] = Field(
        default=None,
        description="Space complexity (e.g., 'O(n)')"
    )


class FormalSpec(LLMOutputModel):
    """Complete formal specification extracted from a problem statement."""

    algorithm_type: AlgorithmTarget = Field(
        strict=False,
        description="Type of algorithm to audit"
    )
    invariants: List[FormalInvariant] = Field(
        default_factory=list,
        max_length=50,
        description="Formal invariants that must hold"
    )
    constraints: List[Constraint] = Field(
        default_factory=list,
        max_length=50,
        description="Constraints on the algorithm"
    )
    edge_cases: List[EdgeCase] = Field(
        default_factory=list,
        max_length=50,
        description="Edge cases to test"
    )
    complexity_requirements: Optional[ComplexitySpec] = Field(
        default=None,
        description="Time/space complexity requirements"
    )
    reference_implementation: Optional[OutputCode] = Field(
        default=None,
        description="Optional path or code snippet of reference implementation"
    )
    problem_statement: OriginalStatement = Field(
        description="Original natural language problem statement for traceability"
    )

    def get_invariants_by_type(self, algorithm_specific: bool = True) -> List[FormalInvariant]:
        """Filter invariants by whether they're algorithm-specific."""
        return [inv for inv in self.invariants if inv.algorithm_specific == algorithm_specific]

    def get_constraints_by_type(self, constraint_type: ConstraintType) -> List[Constraint]:
        """Filter constraints by type."""
        return [c for c in self.constraints if c.type == constraint_type]

    def to_dict(self) -> dict:
        """Convert to dictionary for LLM prompts."""
        return self.model_dump(mode="json")


class SpecConsistencyError(ValueError):
    """Mismatch with a caller-selected target; only enum values are exposed."""

    def __init__(self, expected: AlgorithmTarget, actual: AlgorithmTarget):
        self.expected = AlgorithmTarget(expected)
        self.actual = AlgorithmTarget(actual)
        super().__init__(
            f"Especificación incompatible: se solicitó {self.expected.value}, "
            f"pero se obtuvo {self.actual.value}. La auditoría se ha detenido."
        )


def validate_spec_consistency(
    spec: FormalSpec, expected_target: Optional[AlgorithmTarget] = None,
) -> None:
    """Enforce the caller's concrete target, not a keyword guess from input.

    None/GENERIC keep standalone extraction unconstrained. GENERIC output
    cannot satisfy a concrete target. Normalize the two existing target enums
    by their values without changing either public schema.
    """
    if expected_target is None:
        return
    expected = AlgorithmTarget(expected_target)
    if expected == AlgorithmTarget.GENERIC:
        return
    actual = AlgorithmTarget(spec.algorithm_type)
    if actual != expected:
        raise SpecConsistencyError(expected, actual)


# Default specifications for each algorithm target (fallback when no problem statement)

DEFAULT_HASH_TABLE_SPEC = FormalSpec(
    algorithm_type=AlgorithmTarget.HASH_TABLE,
    invariants=[
        FormalInvariant(
            name="load_factor_bound",
            description="Load factor must not exceed maximum threshold",
            formal_expression="size / capacity <= max_load_factor",
            algorithm_specific=True
        ),
        FormalInvariant(
            name="key_uniqueness",
            description="Each key maps to exactly one value",
            formal_expression="forall k in keys: count(entries with key=k) == 1",
            algorithm_specific=True
        ),
        FormalInvariant(
            name="collision_resolution_chaining",
            description="Collisions resolved via separate chaining",
            formal_expression="forall i: table[i] is List or None",
            algorithm_specific=True
        ),
        FormalInvariant(
            name="rehash_preserves_keys",
            description="Resize/rehash preserves all accessible keys",
            formal_expression="forall k in old_keys: get(k) after resize == get(k) before resize",
            algorithm_specific=True
        ),
    ],
    constraints=[
        Constraint(
            name="max_load_factor",
            type=ConstraintType.BOUND,
            description="Maximum load factor before resize",
            formal_expression="max_load_factor <= 1.0"
        ),
        Constraint(
            name="capacity_power_of_two",
            type=ConstraintType.BOUND,
            description="Capacity should be power of two for bitmask indexing",
            formal_expression="capacity & (capacity - 1) == 0"
        ),
    ],
    edge_cases=[
        EdgeCase(
            name="empty_table_operations",
            description="Operations on empty table",
            test_scenario="Insert into empty table, lookup missing key, delete missing key"
        ),
        EdgeCase(
            name="resize_trigger",
            description="Insert that triggers resize",
            test_scenario="Insert until load factor exceeded, verify resize occurs"
        ),
        EdgeCase(
            name="collision_chain",
            description="Multiple keys hashing to same bucket",
            test_scenario="Insert keys with same hash, verify all accessible"
        ),
    ],
    complexity_requirements=ComplexitySpec(
        time_best="O(1)",
        time_average="O(1)",
        time_worst="O(n)",
        space="O(n)"
    ),
    reference_implementation=None,
    problem_statement="Default hash table specification with chaining collision resolution."
)


DEFAULT_BST_SPEC = FormalSpec(
    algorithm_type=AlgorithmTarget.BST,
    invariants=[
        FormalInvariant(
            name="bst_ordering",
            description="Left subtree keys < node key < right subtree keys",
            formal_expression="forall n: (n.left != null -> max(n.left.keys) < n.key) and (n.right != null -> min(n.right.keys) > n.key)",
            algorithm_specific=True
        ),
        FormalInvariant(
            name="height_balance",
            description="Tree height bounded for balanced BST",
            formal_expression="height <= 2 * log2(size + 1)",
            algorithm_specific=True
        ),
        FormalInvariant(
            name="unique_keys",
            description="All keys in tree are unique",
            formal_expression="size(keys) == size(set(keys))",
            algorithm_specific=True
        ),
        FormalInvariant(
            name="parent_pointers_valid",
            description="Parent pointers consistent with child pointers",
            formal_expression="forall n: (n.left != null -> n.left.parent == n) and (n.right != null -> n.right.parent == n)",
            algorithm_specific=True
        ),
    ],
    constraints=[
        Constraint(
            name="search_complexity",
            type=ConstraintType.COMPLEXITY,
            description="Search must be O(log n)",
            formal_expression="search_time = O(log n)"
        ),
        Constraint(
            name="insert_complexity",
            type=ConstraintType.COMPLEXITY,
            description="Insert must be O(log n)",
            formal_expression="insert_time = O(log n)"
        ),
        Constraint(
            name="delete_complexity",
            type=ConstraintType.COMPLEXITY,
            description="Delete must be O(log n)",
            formal_expression="delete_time = O(log n)"
        ),
    ],
    edge_cases=[
        EdgeCase(
            name="single_node_tree",
            description="Operations on tree with single node",
            test_scenario="Insert one node, search, delete, verify empty"
        ),
        EdgeCase(
            name="delete_root_two_children",
            description="Delete root when it has two children",
            test_scenario="Build tree with root having two children, delete root, verify BST property"
        ),
        EdgeCase(
            name="insert_duplicate",
            description="Insert duplicate key is rejected",
            test_scenario="Insert key, insert same key again, verify rejection"
        ),
        EdgeCase(
            name="delete_leaf",
            description="Delete leaf node",
            test_scenario="Insert nodes, delete leaf, verify tree structure"
        ),
    ],
    complexity_requirements=ComplexitySpec(
        time_best="O(log n)",
        time_average="O(log n)",
        time_worst="O(log n)",
        space="O(n)"
    ),
    reference_implementation=None,
    problem_statement="Default balanced BST specification."
)


def get_default_spec(algorithm_type: AlgorithmTarget) -> FormalSpec:
    """Get default formal specification for an algorithm type."""
    if algorithm_type == AlgorithmTarget.HASH_TABLE:
        return DEFAULT_HASH_TABLE_SPEC
    elif algorithm_type == AlgorithmTarget.BST:
        return DEFAULT_BST_SPEC
    else:
        return FormalSpec(
            algorithm_type=AlgorithmTarget.GENERIC,
            invariants=[],
            constraints=[],
            edge_cases=[],
            problem_statement="Generic algorithm - no specific formal spec."
        )