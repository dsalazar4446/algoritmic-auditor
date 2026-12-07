# Public API Documentation

This document describes the public API for the **Hybrid AI-Enhanced Algorithmic Auditor** for Hash Tables and BSTs.

## Coordinated runs (schema version 2)

The coordinated runner is the preferred entry point for retained evidence and standard coverage. Direct `AuditLoop` calls remain legacy-compatible; `/api/audit` is unchanged. The older examples below describe the legacy consumer interfaces, not the coordinated coverage guarantee.

```python
async def run_enhanced_audit(
    target, problem_statement=None, code_file=None, code_path=None,
    instance_factory=None, llm_config=None, is_mutant=False, mutant_id=None,
    enable_hybrid=True, verbose=False, session_id=None, run_id=None,
    output_language='es', coverage_profile='standard', seed=None,
    run_registry=None,
) -> EnhancedAuditReport: ...
```

CLI options: `--output-language {es,en}`, `--coverage-profile {standard,legacy}`, `--seed INTEGER`. Seed is an unsigned 64-bit integer; an omitted seed is resolved once and retained. Attachments are bounded UTF-8 context, never executed. The audited implementation is the registered built-in factory, not uploaded code.

### HTTP API

| Route | Contract |
|---|---|
| `POST /api/audit/enhanced` | Multipart synchronous audit; response includes `run_id` and report |
| `POST /api/audit/enhanced/stream` | Multipart start; returns `run_id`; work continues independently of the connection |
| `GET /api/audit/runs/{run_id}/report` | Authoritative `AuditRunSnapshot` version `2`, including partial evidence |
| `GET /api/audit/runs/{run_id}/events?after=N` | Ordered diagnostic event history after sequence N |
| `POST /api/audit/runs/{run_id}/cancel` | Explicit cancellation; closing a modal/socket does not cancel |
| `WS /api/logs/ws?run_id=...` | Run-isolated diagnostic event delivery |

Both enhanced forms accept `target` (`HASH_TABLE`/`BST`), `audit_mode` (`classic`/`enhanced`), optional `problem_statement`, `code_file`, `provider`, `model`, plus `output_language`, `coverage_profile`, `seed`. Invalid language/profile/seed returns 400 before work; oversized input returns 413. Registry capacity rejection returns 409. Unknown or expired snapshots return 404.

`AuditRunSnapshot` contains immutable `options`, `output_language`, `status`, `steps`, `workers`, `report` (nullable), `partial_evidence`, `reason_code`, and `warnings`. Terminal failure can retain useful evidence even with no report. `EnhancedAuditReport` retains `base_report`, `formal_spec`, and `root_cause_analyses`, adding coverage plan/result, `cases`, reproductions, steps/workers and optional advisory narrative. Consumers must not substitute `mutant_id` for the new `finding_id`.

Process status (`completed`/`failed`/`cancelled`, etc.), coverage (`complete`/`partial`/`not_started`), and outcome (`violation_found`/`no_violation_observed`/`inconclusive`) are independent. Partial coverage without a finding is inconclusive. A completed process is not proof of correctness. Standard coverage requires all directed cases and 100 unique seeded sequences for each of six families, bounded by 200 candidates per family and 30 accumulated active seconds, excluding LLM waits. Replay does not fill quotas.

Up to 100 runs are retained in memory; only least-recently-accessed terminal runs are evicted, with their event history. Active runs are never evicted; restarting loses all retention. Persist downloads yourself if needed. See [coverage, lifecycle, timeouts and limitations](goldfish-cobertura-informes.md) for exact catalog/seed/return contracts and synthesis limits.

## Table of Contents

1. [AuditLoop](#auditloop) - Main orchestration class
2. [ValidatorTool](#validatortool) - Deterministic validator interface
3. [ProblemStatementEngine](#problemstatementengine) - Natural language to formal spec
4. [RootCauseAnalyzer](#rootcauseanalyzer) - Finding explanations and fix suggestions
5. [Enhanced Audit Runner](#enhanced-audit-runner) - High-level CLI entry point
6. [Data Models](#data-models) - Pydantic schemas

---

## AuditLoop

**File:** `agent/loop/audit_loop.py`

### Overview

Main orchestrator for the GEE (Generator-Executor-Evaluator) audit cycle. Supports both deterministic and hybrid (LLM-augmented) modes.

### Class Definition

```python
class AuditLoop:
    def __init__(
        self,
        target: AlgorithmTarget,
        instance_factory: Callable[[], Any],
        is_mutant: bool = False,
        mutant_id: Optional[str] = None,
        min_iterations: int = 2,
        max_iterations: int = 5,
        stop_on_first_refutation: bool = False,
        logger: Optional[AuditLogger] = None,
        verbose: bool = False,
        # Hybrid AI parameters
        formal_spec: Optional[FormalSpec] = None,
        llm_config: Optional[LLMConfig] = None,
        code_snippet: Optional[str] = None,
        enable_hybrid: bool = True,
    )
```

### Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `target` | `AlgorithmTarget` | Required | `HASH_TABLE`, `BST`, or `GENERIC` |
| `instance_factory` | `Callable[[], Any]` | Required | Factory function returning instance to audit |
| `is_mutant` | `bool` | `False` | Whether target is a seeded mutant |
| `mutant_id` | `Optional[str]` | `None` | Identifier for the mutant being tested |
| `min_iterations` | `int` | `2` | Minimum audit iterations |
| `max_iterations` | `int` | `5` | Maximum audit iterations |
| `stop_on_first_refutation` | `bool` | `False` | Stop immediately on first violation |
| `logger` | `Optional[AuditLogger]` | `None` | Custom logger instance |
| `verbose` | `bool` | `False` | Print detailed iteration logs |
| `formal_spec` | `Optional[FormalSpec]` | `None` | Formal spec from ProblemStatementEngine |
| `llm_config` | `Optional[LLMConfig]` | `None` | LLM configuration (auto-created if None) |
| `code_snippet` | `Optional[str]` | `None` | Source code for LLM context |
| `enable_hybrid` | `bool` | `True` | Enable LLM-augmented hypothesis generation |

### Methods

#### `run() -> AuditReport`

Synchronous entry point. Runs the complete audit cycle and returns an `AuditReport`.

```python
# Basic usage
loop = AuditLoop(
    target=AlgorithmTarget.HASH_TABLE,
    instance_factory=lambda: ChainingHashTable(),
    is_mutant=True,
    mutant_id="M2"
)
report = loop.run()

# With hybrid AI
from agent.llm.config import LLMConfig
from agent.schemas.formal_spec import FormalSpec

config = LLMConfig(provider="omniroute", model="auto")
spec = await extract_formal_spec(problem_statement="Implement a session cache with TTL")
loop = AuditLoop(
    target=AlgorithmTarget.HASH_TABLE,
    instance_factory=lambda: MyHashTable(),
    formal_spec=spec,
    llm_config=config,
    enable_hybrid=True
)
report = loop.run()
```

#### `run_async() -> AuditReport`

Async version for use in async contexts.

```python
report = await loop.run_async()
```

#### `run_with_root_cause_analysis() -> EnhancedAuditReport`

Runs audit and performs LLM-based root cause analysis on findings.

```python
enhanced_report = await loop.run_with_root_cause_analysis()
# enhanced_report.root_cause_analyses contains explanations
```

### Example: Complete Audit with Root Cause

```python
from agent.loop.audit_loop import AuditLoop
from agent.llm.config import LLMConfig
from agent.schemas.formal_spec import extract_formal_spec
from algorithms.hash_table import ChainingHashTable
from mutants.hash_table_m2_rehash import MutatedHashTableRehashLoss

async def audit_mutant():
    # 1. Get formal spec
    spec = await extract_formal_spec(
        problem_statement="Hash table with dynamic rehash at 0.75 load factor"
    )
    
    # 2. Configure LLM
    config = LLMConfig(provider="omniroute", model="auto")
    
    # 3. Create loop for mutant
    loop = AuditLoop(
        target=AlgorithmTarget.HASH_TABLE,
        instance_factory=lambda: MutatedHashTableRehashLoss(initial_capacity=4),
        is_mutant=True,
        mutant_id="M2",
        formal_spec=spec,
        llm_config=config,
        enable_hybrid=True,
        min_iterations=2,
        max_iterations=5
    )
    
    # 4. Run with root cause analysis
    enhanced = await loop.run_with_root_cause_analysis()
    
    print(f"Verdict: {enhanced.base_report.summary}")
    print(f"Findings: {len(enhanced.base_report.findings)}")
    for analysis in enhanced.root_cause_analyses:
        print(f"Root cause: {analysis.root_cause}")
        print(f"Suggested fix: {analysis.suggested_fix}")
```

---

## ValidatorTool

**File:** `agent/tools/validator_tool.py`

### Overview

Interface for running deterministic validators and obtaining formal certificates.

### Class Definition

```python
class ValidatorTool(BaseTool):
    def __init__(self)
    
    def run(self, target_instance: Any, target_type: str) -> Dict[str, Any]
```

### Usage

```python
from agent.tools.validator_tool import ValidatorTool
from algorithms.hash_table import ChainingHashTable
from algorithms.bst import BinarySearchTree

validator = ValidatorTool()

# Hash table validation
ht = ChainingHashTable()
for i in range(10):
    ht.put(f"key{i}", i)
    
result = validator.run(ht, "HASH_TABLE")
print(result)
# {
#     "validator": "HashValidator",
#     "is_valid": True,
#     "violations": [],
#     "metrics": {
#         "size_reported": 10,
#         "size_actual": 10,
#         "capacity": 16,
#         "load_factor": 0.625,
#         "max_chain_length": 2,
#         "empty_buckets": 6
#     },
#     "timestamp": "2026-12-04T..."
# }

# BST validation
bst = BinarySearchTree()
for i in [5, 3, 7, 1, 4, 6, 8]:
    bst.insert(i)
    
result = validator.run(bst, "BST")
```

### Return Value

Dictionary with:
- `validator`: Validator name (`"HashValidator"` or `"BSTValidator"`)
- `is_valid`: Boolean indicating structural correctness
- `violations`: List of violation strings (empty if valid)
- `metrics`: Algorithm-specific metrics
- `timestamp`: ISO timestamp

---

## ProblemStatementEngine

**File:** `agent/llm/problem_engine.py`

### Overview

Converts natural language problem statements (and optional code) into `FormalSpec` Pydantic models using LLM structured output.

### Class Definition

```python
class ProblemStatementEngine:
    def __init__(self, config: Optional[LLMConfig] = None)
    
    async def extract(
        self,
        problem_statement: Optional[str] = None,
        code_path: Optional[Path] = None,
    ) -> FormalSpec
```

### Methods

#### `extract(problem_statement, code_path) -> FormalSpec`

Extract formal specification from natural language and/or code file.

```python
from agent.llm.problem_engine import ProblemStatementEngine
from agent.llm.config import LLMConfig
from pathlib import Path

engine = ProblemStatementEngine(LLMConfig(provider="omniroute"))

# From natural language
spec = await engine.extract(
    problem_statement="Implement a session cache with TTL using a hash table. "
                      "Sessions expire after 30 minutes of inactivity. "
                      "Must support concurrent access."
)

# From code file
spec = await engine.extract(
    code_path=Path("my_hash_table.py")
)

# From both
spec = await engine.extract(
    problem_statement="Custom hash table for caching",
    code_path=Path("my_hash_table.py")
)
```

#### Convenience Function

```python
from agent.llm.problem_engine import extract_formal_spec

spec = await extract_formal_spec(
    problem_statement="Session cache with TTL",
    code_path=Path("cache.py")
)
```

### Return Value

`FormalSpec` with:
- `algorithm_type`: `HASH_TABLE`, `BST`, or `GENERIC`
- `invariants`: List of `FormalInvariant` (mathematical properties)
- `constraints`: List of `Constraint` (preconditions, bounds, complexity)
- `edge_cases`: List of `EdgeCase` (specific test scenarios)
- `complexity_requirements`: `ComplexitySpec` (time/space complexity)
- `reference_implementation`: Optional code snippet
- `problem_statement`: Original or extracted problem description

---

## RootCauseAnalyzer

**File:** `agent/llm/root_cause_analyzer.py`

### Overview

Analyzes audit findings to provide natural language explanations and concrete fix suggestions.

### Class Definition

```python
class RootCauseAnalyzer:
    def __init__(self, config: Optional[LLMConfig] = None)
    
    async def analyze(
        self,
        finding: AuditFinding,
        formal_spec: FormalSpec,
        code_snippet: str,
        certificates: List[VerificationCertificate],
    ) -> RootCauseAnalysis
    
    async def analyze_all(
        self,
        findings: List[Dict[str, Any]],
        formal_spec: FormalSpec,
        code_snippet: str,
        certificates: List[VerificationCertificate],
    ) -> List[RootCauseAnalysis]
```

### Usage

```python
from agent.llm.root_cause_analyzer import RootCauseAnalyzer
from agent.llm.config import LLMConfig
from agent.schemas.audit_report import AuditFinding, RootCauseAnalysis
from agent.schemas.formal_spec import FormalSpec
from agent.schemas.verification import VerificationCertificate

analyzer = RootCauseAnalyzer(LLMConfig(provider="omniroute"))

analysis = await analyzer.analyze(
    finding=finding,
    formal_spec=spec,
    code_snippet=source_code,
    certificates=certs
)

print(analysis.root_cause)          # Natural language explanation
print(analysis.violated_invariant)  # Which formal property failed
print(analysis.counterexample_explanation)
print(analysis.suggested_fix)       # Concrete code change
print(analysis.fix_confidence)      # 0-1 confidence score
print(analysis.related_patterns)    # Known bug patterns
print(analysis.prevention_advice)   # How to avoid in future
```

### Return Value

`RootCauseAnalysis` with:
- `finding_id`: Identifier linking to original finding
- `root_cause`: Natural language explanation
- `violated_invariant`: Formal property that was violated
- `counterexample_explanation`: Why the counterexample triggers the bug
- `suggested_fix`: Concrete code change suggestion
- `fix_confidence`: Confidence score (0-1)
- `related_patterns`: List of known bug pattern names
- `prevention_advice`: Preventive guidance

---

## Enhanced Audit Runner

**File:** `audit_runner_enhanced.py`

### Overview

High-level CLI entry point orchestrating the full hybrid pipeline.

### Main Function

```python
async def run_enhanced_audit(
    target: AlgorithmTarget,
    problem_statement: Optional[str] = None,
    code_path: Optional[Path] = None,
    instance_factory: Callable[[], Any],
    llm_config: Optional[LLMConfig] = None,
) -> EnhancedAuditReport
```

### Usage

```python
from audit_runner_enhanced import run_enhanced_audit
from agent.llm.config import LLMConfig
from algorithms.hash_table import ChainingHashTable
from agent.schemas.formal_spec import AlgorithmTarget

config = LLMConfig(provider="omniroute", model="auto")

report = await run_enhanced_audit(
    target=AlgorithmTarget.HASH_TABLE,
    problem_statement="Session cache with TTL using hash table",
    instance_factory=lambda: ChainingHashTable(),
    llm_config=config
)
```

### CLI Usage

```bash
# With problem statement
python audit_runner_enhanced.py --target HASH_TABLE \
    --problem "Session cache with TTL using hash table" \
    --provider omniroute --model auto

# With code file upload
python audit_runner_enhanced.py --target BST \
    --code-file my_bst.py \
    --provider ollama --model qwen2.5-coder:14b

# Classic mode (deterministic only)
python audit_runner_enhanced.py --target HASH_TABLE \
    --mutant M2 \
    --no-hybrid
```

---

## Data Models

### Key Pydantic Models

**File:** `agent/schemas/formal_spec.py`

```python
class FormalSpec(BaseModel):
    algorithm_type: AlgorithmTarget
    invariants: List[FormalInvariant]
    constraints: List[Constraint]
    edge_cases: List[EdgeCase]
    complexity_requirements: Optional[ComplexitySpec]
    reference_implementation: Optional[str]
    problem_statement: str
```

**File:** `agent/schemas/audit_report.py`

```python
class AuditReport(BaseModel):
    session_id: str
    algorithm: str
    iterations_count: int
    total_hypotheses: int
    accepted_count: int
    refuted_count: int
    findings: List[AuditFinding]
    summary: str
    detection_matrix: DetectionMatrix

class EnhancedAuditReport(BaseModel):
    base_report: AuditReport
    formal_spec: Optional[FormalSpec]
    root_cause_analyses: List[RootCauseAnalysis]

class RootCauseAnalysis(BaseModel):
    finding_id: str
    root_cause: str
    violated_invariant: str
    counterexample_explanation: str
    suggested_fix: str
    fix_confidence: float
    related_patterns: List[str]
    prevention_advice: str
```

**File:** `agent/schemas/hypothesis.py`

```python
class AuditHypothesis(BaseModel):
    id: str
    statement: str
    formal_invariant: str
    test_strategy: str
    hypothesis_type: HypothesisType
    source: HypothesisSource  # DETERMINISTIC or LLM
    confidence: float
    priority: int
```

---

## LLM Configuration

**File:** `agent/llm/config.py`

```python
class LLMConfig(BaseModel):
    provider: Literal["ollama", "omniroute", "auto"] = "auto"
    ollama_base_url: str = "http://localhost:11434"
    default_model: str = "qwen2.5-coder:14b"
    timeout_seconds: int = 120
    max_retries: int = 3
    temperature: float = 0.1
    enable_fallback: bool = True
    
    def get_model_for_task(self, task: str) -> str:
        """Return model for specific task type."""
```

### Supported Providers

| Provider | Models | Use Case |
|----------|--------|----------|
| `ollama` | qwen2.5-coder:14b, codellama:13b, deepseek-coder:14b | Local, private, low latency |
| `omniroute` | auto, claude-sonnet-4, gpt-4o, gemini-2.0-flash | Cloud, multi-provider routing |
| `auto` | Tries ollama first, falls back to omniroute | Automatic selection |

### Example Configuration

```python
from agent.llm.config import LLMConfig

# Local Ollama (preferred for privacy)
config = LLMConfig(
    provider="ollama",
    model="qwen2.5-coder:14b",
    temperature=0.1,
    timeout_seconds=120
)

# OmniRoute with specific model
config = LLMConfig(
    provider="omniroute",
    model="claude-sonnet-4",
    temperature=0.1
)

# Auto (tries ollama, falls back to omniroute)
config = LLMConfig(provider="auto")
```

---

## Complete Example: End-to-End Hybrid Audit

```python
import asyncio
from agent.loop.audit_loop import AuditLoop
from agent.llm.config import LLMConfig
from agent.llm.problem_engine import extract_formal_spec
from agent.llm.root_cause_analyzer import RootCauseAnalyzer
from agent.schemas.formal_spec import AlgorithmTarget
from algorithms.hash_table import ChainingHashTable
from mutants.hash_table_m2_rehash import MutatedHashTableRehashLoss

async def main():
    # 1. Problem statement → Formal Spec
    spec = await extract_formal_spec(
        problem_statement="Hash table with dynamic rehash at 0.75 load factor. "
                          "Must not lose elements during resize."
    )
    
    # 2. Configure LLM
    config = LLMConfig(provider="omniroute", model="auto")
    
    # 3. Audit the mutant with hybrid AI
    loop = AuditLoop(
        target=AlgorithmTarget.HASH_TABLE,
        instance_factory=lambda: MutatedHashTableRehashLoss(initial_capacity=4),
        is_mutant=True,
        mutant_id="M2",
        formal_spec=spec,
        llm_config=config,
        enable_hybrid=True,
        min_iterations=2,
        max_iterations=5,
        verbose=True
    )
    
    # 4. Run with root cause analysis
    enhanced = await loop.run_with_root_cause_analysis()
    
    # 5. Results
    print(f"\n{'='*60}")
    print(f"VERDICT: {enhanced.base_report.summary}")
    print(f"FINDINGS: {len(enhanced.base_report.findings)}")
    print(f"ITERATIONS: {enhanced.base_report.iterations_count}")
    print(f"HYPOTHESES: {enhanced.base_report.total_hypotheses}")
    print(f"DETECTION MATRIX: {enhanced.base_report.detection_matrix}")
    
    if enhanced.root_cause_analyses:
        print(f"\nROOT CAUSE ANALYSES:")
        for a in enhanced.root_cause_analyses:
            print(f"  Finding: {a.finding_id}")
            print(f"  Root cause: {a.root_cause}")
            print(f"  Violated invariant: {a.violated_invariant}")
            print(f"  Suggested fix: {a.suggested_fix}")
            print(f"  Confidence: {a.fix_confidence:.0%}")
            print()

if __name__ == "__main__":
    asyncio.run(main())
```

---

## GUI Integration

**Endpoints:** `gui/main.py`

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/audit` | POST | Classic deterministic audit |
| `/api/audit/enhanced` | POST | Hybrid audit with problem statement + code upload |
| `/api/models` | GET | List available LLM models |

### Enhanced Audit Request

```javascript
const formData = new FormData();
formData.append('target', 'HASH_TABLE');
formData.append('problem_statement', 'Session cache with TTL...');
formData.append('provider', 'omniroute');
formData.append('model', 'auto');
formData.append('code_file', fileInput.files[0]); // Optional

const response = await fetch('/api/audit/enhanced', {
    method: 'POST',
    body: formData
});
const result = await response.json();
```

---

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | 2026-12-04 | Initial hybrid AI-enhanced API |
| 0.x | 2026-12-01 | Deterministic GEE core only |

---

## Support

For issues or questions, refer to:
- `MANUAL_DEMOSTRACION.md` - Complete usage guide
- `README.md` - Project overview
- `logs/audit_events.jsonl` - Audit traces
- `bitacora/bitacora_final.md` - Decision log