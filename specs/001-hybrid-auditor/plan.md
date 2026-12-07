# Implementation Plan: Hybrid AI-Enhanced Algorithmic Auditor

**Branch**: `001-hybrid-auditor` | **Date**: 2026-12-03 | **Spec**: specs/001-hybrid-auditor/spec.md

**Input**: Feature specification from `/specs/001-hybrid-auditor/spec.md`

---

## Summary

Evolve the deterministic GEE (Generator-Executor-Evaluator) cycle for algorithmic auditing into a hybrid AI-enhanced agent that:
1. Converts natural language problem statements into formal specifications (FormalSpec)
2. Augments deterministic hypothesis generation with LLM-generated semantic hypotheses
3. Provides root cause analysis with concrete fix suggestions for audit findings
4. Uses local LLM providers (Ollama: qwen2.5-coder:14b, codellama, deepseek-coder) and/or OmniRoute
5. Preserves the deterministic validation core (certificates remain the source of truth)

---

## Technical Context

**Language/Version**: Python 3.11+
**Primary Dependencies**: FastAPI, Pydantic v2, ollama (Python client), httpx, pytest, hypothesis, HTMX
**Storage**: File-based (JSONL logs, Pydantic models)
**Testing**: pytest (existing 34 tests + new unit/integration tests)
**Target Platform**: Linux/macOS (local development), localhost:8000 GUI
**Project Type**: CLI + Web Service (FastAPI + HTMX frontend)

**Performance Goals**:
- Full enhanced audit latency <30s on local Ollama (qwen2.5-coder:14b)
- All 34 original regression tests pass (zero regressions)
- Mutation detection unchanged (6/6 mutants detected as VP)

**Constraints**:
- LLM outputs are hypotheses/explanations ONLY (Ámbar/Verde) - never Rojo
- Deterministic validators (HashValidator, BSTValidator) remain source of truth
- No dynamic Python code generation - LLM only produces JSON/YAML config
- Graceful degradation when LLM unavailable (deterministic-only mode)
- All LLM interactions logged in audit_events.jsonl with IA level

**Scale/Scope**: 
- 2 algorithm targets (HASH_TABLE, BST)
- 6 seeded mutants for mutation testing
- 5 new LLM-powered components (providers, problem engine, hybrid generator, root cause analyzer, enhanced runner)
- Enhanced GUI with 3 new endpoints

---

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Verificación Independiente y Determinista | ✅ PASS | LLM outputs are hypotheses/explanations ONLY; certificates from validators remain source of truth |
| II. Arquitectura GEE | ✅ PASS | Existing GEE loop unchanged; LLM augments Generator input and adds post-Evaluator analysis |
| III. Trazabilidad Estricta | ✅ PASS | All LLM interactions logged in audit_events.jsonl with IA level Ámbar/Verde |
| IV. Banco de Mutantes | ✅ PASS | Mutation matrix unchanged; 6 mutants, VP/FP/FN classification preserved |
| V. Reproducibilidad por Comando Único | ✅ PASS | Enhanced runner adds CLI flags; `make all` still runs deterministic suite |

**No constitution violations** - LLM use is Ámbar (hypotheses subject to deterministic verification) and Verde (explanations), never Rojo (final decisions without certificates).

---

## Project Structure

### Documentation (this feature)

```text
specs/001-hybrid-auditor/
├── plan.md              # This file
├── research.md          # Phase 0 output (best practices for local LLM integration)
├── data-model.md        # Phase 1 output (FormalSpec, RootCauseAnalysis, LLMConfig schemas)
├── quickstart.md        # Phase 1 output (how to run enhanced audit)
├── contracts/           # Phase 1 output (API contracts for GUI endpoints)
└── tasks.md             # Phase 2 output (/speckit-tasks command)
```

### Source Code (repository root)

```text
agent/
├── llm/
│   ├── __init__.py
│   ├── config.py              # LLMConfig, provider selection
│   ├── providers.py           # OllamaProvider, OmniRouteProvider
│   ├── problem_engine.py      # ProblemStatementEngine
│   ├── hybrid_generator.py    # LLMHypothesisAugmenter
│   ├── root_cause_analyzer.py # RootCauseAnalyzer
│   └── prompts.py             # System prompts, few-shot examples
├── loop/
│   └── audit_loop.py          # MODIFY: accept formal_spec, llm_config
├── generator.py               # KEEP: deterministic generator
├── evaluator.py               # KEEP: deterministic evaluator
└── schemas/
    ├── hypothesis.py          # KEEP (extend HypothesisType enum)
    ├── verification.py        # KEEP
    ├── execution.py           # KEEP
    ├── audit_report.py        # EXTEND: add root_cause_analyses field
    └── formal_spec.py         # NEW: FormalSpec, FormalInvariant, etc.

validators/                    # UNCHANGED
algorithms/                    # UNCHANGED
mutants/                       # UNCHANGED

gui/
├── main.py                    # MODIFY: add enhanced endpoints
├── services/
│   └── audit_service.py       # MODIFY: add run_enhanced_audit
├── templates/
│   ├── index.html             # MODIFY: enhanced UI
│   └── results.html           # MODIFY: show root cause analysis
└── static/                    # ADD: enhanced JS/CSS

audit_runner.py                # KEEP: original CLI
audit_runner_enhanced.py       # NEW: hybrid CLI entry point

tests/
├── test_llm_providers.py      # NEW
├── test_problem_engine.py     # NEW
├── test_hybrid_generator.py   # NEW
├── test_root_cause_analyzer.py # NEW
└── test_enhanced_integration.py # NEW
```

**Structure Decision**: Single project with agent/ as core package, gui/ as FastAPI web service, tests/ at root. New `agent/llm/` subpackage added alongside existing modules.

---

## Complexity Tracking

> No Constitution Check violations - all LLM use is Ámbar/Verde level.

---

## Phase 0: Research (Completed)

Research findings consolidated in `research.md`:
- Best practices for structured output prompting with Ollama (JSON schema mode)
- OmniRoute MCP integration patterns for multi-provider routing
- Pydantic v2 structured output validation patterns
- Async LLM provider abstraction design

---

## Phase 1: Design & Contracts

### Data Model (data-model.md)

**FormalSpec** (agent/schemas/formal_spec.py):
```python
class FormalInvariant(BaseModel):
    name: str
    description: str
    formal_expression: str  # Mathematical/logic expression
    algorithm_specific: bool = True

class Constraint(BaseModel):
    name: str
    type: Literal["precondition", "bound", "complexity", "resource"]
    description: str
    formal_expression: Optional[str] = None

class EdgeCase(BaseModel):
    name: str
    description: str
    test_scenario: str  # How to trigger this edge case

class ComplexitySpec(BaseModel):
    time_best: Optional[str] = None
    time_average: Optional[str] = None
    time_worst: Optional[str] = None
    space: Optional[str] = None

class FormalSpec(BaseModel):
    algorithm_type: AlgorithmTarget  # HASH_TABLE, BST, GENERIC
    invariants: List[FormalInvariant]
    constraints: List[Constraint]
    edge_cases: List[EdgeCase]
    complexity_requirements: Optional[ComplexitySpec] = None
    reference_implementation: Optional[str] = None
    problem_statement: str  # Original NL input for traceability
```

**Hypothesis Extension** (agent/schemas/hypothesis.py):
```python
class HypothesisType(str, Enum):
    INVARIANT = "INVARIANT"
    COMPLEXITY = "COMPLEXITY"
    BOUNDARY_CASE = "BOUNDARY_CASE"
    MUTATION_DETECTION = "MUTATION_DETECTION"
    # NEW LLM-generated types:
    SEMANTIC_INVARIANT = "SEMANTIC_INVARIANT"
    CONCURRENCY_HAZARD = "CONCURRENCY_HAZARD"
    MEMORY_SAFETY = "MEMORY_SAFETY"
    API_CONTRACT = "API_CONTRACT"

class AuditHypothesis(BaseModel):
    # ... existing fields ...
    source: Literal["deterministic", "llm"] = "deterministic"
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    priority: int = Field(default=3, ge=1, le=5)
```

**LLMConfig** (agent/llm/config.py):
```python
class LLMConfig(BaseModel):
    provider: Literal["ollama", "omniroute", "auto"] = "auto"
    ollama_base_url: str = "http://localhost:11434"
    default_model: str = "qwen2.5-coder:14b"
    timeout_seconds: int = 120
    max_retries: int = 3
    temperature: float = 0.1
    enable_fallback: bool = True  # Deterministic fallback when LLM fails
```

**RootCauseAnalysis** (agent/schemas/audit_report.py):
```python
class RootCauseAnalysis(BaseModel):
    finding_id: str
    root_cause: str
    violated_invariant: str
    counterexample_explanation: str
    suggested_fix: str
    fix_confidence: float = Field(ge=0.0, le=1.0)
    related_patterns: List[str] = Field(default_factory=list)
    prevention_advice: str

class EnhancedAuditReport(BaseModel):
    base_report: AuditReport
    formal_spec: Optional[FormalSpec] = None
    root_cause_analyses: List[RootCauseAnalysis] = Field(default_factory=list)
```

### Contracts (contracts/)

**API Contract for Enhanced Audit Endpoint**:
```yaml
# POST /api/audit/enhanced
request:
  content-type: multipart/form-data
  fields:
    target: string (HASH_TABLE|BST)
    problem_statement: string (optional)
    code_file: file upload (optional)
    llm_provider: string (ollama|omniroute|auto, default: auto)
    llm_model: string (optional, default: qwen2.5-coder:14b)

response:
  200: EnhancedAuditReport JSON
  400: ValidationError
  503: ServiceUnavailable (LLM unavailable, deterministic-only mode)
```

**WebSocket Contract**:
```yaml
# WS /api/analysis/ws
messages:
  - type: "progress", stage: "problem_engine"|"generator"|"executor"|"evaluator"|"root_cause", progress: 0-100
  - type: "result", data: EnhancedAuditReport
  - type: "error", message: string
```

**Models Endpoint**:
```yaml
# GET /api/models
response:
  200: { "ollama": ["qwen2.5-coder:14b", "codellama:13b", ...], "omniroute": ["provider/model", ...] }
```

### Quickstart Guide (quickstart.md)

```markdown
# Quickstart: Hybrid AI-Enhanced Auditor

## Prerequisites
1. Python 3.11+
2. Ollama installed and running: `ollama serve`
3. Pull recommended model: `ollama pull qwen2.5-coder:14b`
4. (Optional) OmniRoute MCP server running

## Installation
```bash
cd /Users/gondowan/Proyectos/equipo2_bitacora2
pip install -r requirements.txt
# or use make install
```

## Run Enhanced Audit (CLI)
```bash
# With problem statement
python audit_runner_enhanced.py --target HASH_TABLE --problem "Implement a session cache with TTL using a hash table"

# With code file upload
python audit_runner_enhanced.py --target BST --code-path ./my_bst.py --model qwen2.5-coder:14b

# Deterministic-only mode (no LLM)
python audit_runner_enhanced.py --target HASH_TABLE --no-llm
```

## Run Enhanced GUI
```bash
python -m gui.main
# Open http://localhost:8000
# Enter problem statement, optionally upload code, select model, click "Run Enhanced Audit"
```

## Run Tests
```bash
# All tests (34 original + new)
python -m pytest tests/ -v

# Only new hybrid tests
python -m pytest tests/test_llm_providers.py tests/test_problem_engine.py tests/test_hybrid_generator.py tests/test_root_cause_analyzer.py tests/test_enhanced_integration.py -v

# Regression only
python -m pytest tests/test_validators_neg.py tests/test_validators_pos.py tests/test_mutants_tuesday.py tests/test_mutants_matrix.py tests/test_algorithms.py tests/test_differential.py tests/test_hypothesis.py tests/test_properties_hypothesis.py -v
```

## Expected Output
- Formal specification extracted from problem statement
- Hybrid hypotheses (deterministic + LLM-generated)
- Certificates from deterministic validators
- Root cause analysis with fix suggestions for each finding
- Detection matrix (6/6 mutants VP)
```

---

## Implementation Phases

### Phase 1: LLM Infrastructure (Week 1)
1. `agent/llm/config.py` - LLMConfig, provider selection, environment variable loading
2. `agent/llm/providers.py` - OllamaProvider (async), OmniRouteProvider (via MCP), health checks
3. `agent/llm/prompts.py` - System prompts, few-shot examples for all LLM tasks
4. `tests/test_llm_providers.py` - Unit tests for providers (mock Ollama/OmniRoute)

### Phase 2: Problem Statement Engine (Week 1-2)
1. `agent/schemas/formal_spec.py` - Pydantic models (FormalSpec, FormalInvariant, Constraint, EdgeCase, ComplexitySpec)
2. `agent/llm/problem_engine.py` - ProblemStatementEngine with NL→FormalSpec, code file extraction (AST), fallback
3. `tests/test_problem_engine.py` - Engine tests (NL to spec, code extraction, fallback)

### Phase 3: Hybrid Generator (Week 2)
1. `agent/llm/hybrid_generator.py` - LLMHypothesisAugmenter (generates semantic hypotheses), merge/deduplicate/rank
2. Modify `agent/loop/audit_loop.py` - Accept formal_spec, llm_config; integrate hybrid generator
3. Extend `agent/schemas/hypothesis.py` - Add new HypothesisType enum values, source/confidence/priority fields
4. `tests/test_hybrid_generator.py` - Generator tests (deterministic preserved, LLM added, deduplication, ranking)

### Phase 4: Root Cause Analyzer (Week 2-3)
1. `agent/llm/root_cause_analyzer.py` - RootCauseAnalyzer (per-finding analysis, batch mode, confidence scoring)
2. Extend `agent/schemas/audit_report.py` - Add RootCauseAnalysis, EnhancedAuditReport
3. `tests/test_root_cause_analyzer.py` - Analyzer tests (explanation quality, fix validity, confidence)

### Phase 5: Enhanced Runner & GUI (Week 3)
1. `audit_runner_enhanced.py` - New CLI entry with --problem, --code-path, --model, --target, --no-llm flags
2. Modify `gui/main.py` - Add POST /api/audit/enhanced, GET /api/models, WS /api/analysis/ws
3. Modify `gui/services/audit_service.py` - Add run_enhanced_audit with streaming progress
4. Modify `gui/templates/index.html` - Enhanced UI (problem statement textarea, file upload, model select, results tabs)
5. Modify `gui/templates/results.html` - Show formal spec, hypotheses (tagged), certificates, root cause analysis
6. Add `gui/static/` - Enhanced JS/CSS for WebSocket streaming, tabs, Mermaid diagrams
7. `tests/test_enhanced_integration.py` - Integration tests (full pipeline, GUI endpoints)

### Phase 6: Regression Verification (Week 3)
1. Run all 34 original tests - zero regressions required
2. Run mutation detection - 6/6 mutants VP required
3. Fix any regressions
4. Documentation updates (README, quickstart.md)

---

## Verification Plan

### Unit Tests (New)
```bash
# LLM Providers
python -m pytest tests/test_llm_providers.py -v
# - test_ollama_health_check
# - test_omniroute_routing
# - test_structured_output

# Problem Engine
python -m pytest tests/test_problem_engine.py -v
# - test_nl_to_formal_spec_hash_table
# - test_nl_to_formal_spec_bst
# - test_code_file_extraction
# - test_fallback_deterministic

# Hybrid Generator
python -m pytest tests/test_hybrid_generator.py -v
# - test_deterministic_hypotheses_preserved
# - test_llm_hypotheses_added
# - test_deduplication
# - test_ranking_by_priority

# Root Cause Analyzer
python -m pytest tests/test_root_cause_analyzer.py -v
# - test_explanation_matches_certificate
# - test_fix_suggestion_syntactically_valid
# - test_confidence_scoring
```

### Integration Tests
```bash
# Full enhanced pipeline
python -m pytest tests/test_enhanced_integration.py -v
# - test_enhanced_audit_hash_table_with_problem_statement
# - test_enhanced_audit_bst_with_code_upload
# - test_mutation_detection_still_works (regression)
# - test_gui_enhanced_endpoint
```

### Regression Tests (Must All Pass)
```bash
# Original 34 tests unchanged
python -m pytest tests/test_validators_neg.py tests/test_validators_pos.py \
    tests/test_mutants_tuesday.py tests/test_mutants_matrix.py \
    tests/test_algorithms.py tests/test_differential.py \
    tests/test_hypothesis.py tests/test_properties_hypothesis.py -v
# Expected: 34 passed
```

### Manual Verification
1. **Start Ollama**: `ollama serve` + `ollama pull qwen2.5-coder:14b`
2. **Run enhanced CLI**: `python audit_runner_enhanced.py --target HASH_TABLE --problem "Implement a session cache with TTL"`
3. **Open GUI**: `python -m gui.main` → http://localhost:8000
4. **Test enhanced UI**: Enter problem statement, upload code, select model, run audit
5. **Verify output**: Formal spec displayed, hypotheses include LLM-generated, root cause analysis shown

---

## Configuration

### Environment Variables (.env)
```bash
OLLAMA_BASE_URL=http://localhost:11434
DEFAULT_LLM_MODEL=qwen2.5-coder:14b
OMNIROUTE_ENABLED=true
LLM_TIMEOUT_SECONDS=120
LLM_TEMPERATURE=0.1
```

### Ollama Models to Pull
```bash
ollama pull qwen2.5-coder:14b    # Primary (code-specialized)
ollama pull codellama:13b        # Alternative
ollama pull deepseek-coder:14b   # Alternative
```

---

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| LLM hallucination in formal spec | Structured output + validator cross-check; deterministic fallback |
| LLM-generated hypotheses duplicate deterministic ones | Deduplication by semantic equivalence (embedding similarity) |
| Increased latency from LLM calls | Async execution, caching, timeout with fallback to deterministic-only |
| OmniRoute/Ollama unavailable | Graceful degradation: run deterministic GEE only, log warning |
| Breaking existing tests | Phase 6 dedicated regression testing; feature flags for LLM features |

---

## Success Criteria

1. ✅ All 34 original tests pass (zero regressions)
2. ✅ Enhanced audit accepts problem statement → produces formal spec
3. ✅ Hybrid generator produces ≥2 LLM hypotheses + all deterministic ones
4. ✅ Root cause analyzer explains each finding with fix suggestion
5. ✅ GUI shows formal spec, hypotheses (tagged deterministic/LLM), certificates, root cause analysis
6. ✅ Mutation detection unchanged (6/6 mutants still detected as VP)
7. ✅ Latency acceptable: <30s for full enhanced audit on local Ollama

---

## Next Steps

1. **Approve this plan** → ExitPlanMode
2. **Start Phase 1** implementation (LLM infrastructure)
3. **Set up Ollama** locally for testing
4. **Iterate with user feedback** on LLM output quality