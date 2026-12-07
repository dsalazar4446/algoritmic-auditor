# Feature Specification: Hybrid AI-Enhanced Algorithmic Auditor

**Feature Branch**: `001-hybrid-auditor`

**Created**: 2026-12-03

**Status**: Draft

**Input**: User description: "Evolve deterministic GEE (Generator-Executor-Evaluator) cycle into a hybrid AI-enhanced agent that understands problem statements, generates semantic hypotheses, provides root cause analysis, uses local LLM providers (Ollama/OmniRoute), and preserves deterministic validation core."

---

## User Scenarios & Testing

### User Story 1 - Problem Statement to Formal Specification (Priority: P1)
**As a** developer or researcher, **I want to** provide a natural language problem statement (e.g., "Implement a session cache with TTL using a hash table") **so that** the system automatically extracts a formal specification with algorithm type, invariants, constraints, edge cases, and complexity requirements.

**Why this priority**: This is the entry point for the hybrid auditor - converting human intent into machine-verifiable formal specifications.

**Independent Test**: Can be tested by providing a problem statement and verifying the output FormalSpec matches expected invariants and constraints for Hash Table or BST.

**Acceptance Scenarios**:
1. **Given** a natural language description of a hash table session cache, **When** the Problem Statement Engine processes it, **Then** it outputs a FormalSpec with `algorithm_type: HASH_TABLE`, invariants for load factor and collision resolution, constraints for TTL, and edge cases for expiration.
2. **Given** a natural language description of a BST catalog, **When** the engine processes it, **Then** it outputs a FormalSpec with `algorithm_type: BST`, invariants for ordering property and height balance, and complexity requirements O(log n).
3. **Given** a code file upload, **When** the engine analyzes it, **Then** it extracts the algorithm type and invariants via AST parsing (deterministic fallback).

---

### User Story 2 - Hybrid Hypothesis Generation (Priority: P1)
**As a** developer, **I want** the Generator to produce both deterministic hypotheses (existing rules) AND LLM-generated semantic hypotheses **so that** I get broader bug coverage including business logic invariants, concurrency hazards, and API contract violations that deterministic rules miss.

**Why this priority**: Core value proposition - augmenting deterministic generation with AI semantic understanding while keeping deterministic rules as source of truth.

**Independent Test**: Run the hybrid generator on a known algorithm; verify output includes all original deterministic hypotheses plus ≥2 LLM-generated hypotheses of types SEMANTIC_INVARIANT, CONCURRENCY_HAZARD, or API_CONTRACT.

**Acceptance Scenarios**:
1. **Given** a Hash Table algorithm and formal spec, **When** hybrid generator runs, **Then** output includes all 3 deterministic hypotheses (INVARIANT, BOUNDARY_CASE, COMPLEXITY) plus LLM hypotheses.
2. **Given** duplicate hypotheses from both sources, **When** merge runs, **Then** deduplication removes semantic duplicates by embedding similarity.
3. **Given** LLM unavailable, **When** generator runs, **Then** it falls back to deterministic-only mode with warning log.

---

### User Story 3 - Root Cause Analysis with Fix Suggestions (Priority: P1)
**As a** developer, **I want** each audit finding explained in natural language with a concrete code fix suggestion **so that** I can understand and remediate bugs without manually analyzing certificates and counterexamples.

**Why this priority**: Closes the loop - certificates prove bugs exist; LLM explains why and how to fix.

**Independent Test**: Run enhanced audit on a mutant; verify RootCauseAnalysis output explains the violated invariant, why the counterexample triggers it, and provides a syntactically valid fix suggestion.

**Acceptance Scenarios**:
1. **Given** an audit finding with a HashCertificate counterexample showing load factor violation, **When** Root Cause Analyzer runs, **Then** it explains the rehash bug, identifies the missing redistribution, and suggests the exact `_resize` fix.
2. **Given** multiple findings, **When** analyzer runs in batch, **Then** each gets independent analysis with confidence scores.
3. **Given** a finding the LLM cannot explain confidently, **When** confidence < 0.5, **Then** output flags low confidence and suggests manual review.

---

### User Story 4 - Enhanced GUI with Problem Statement Input (Priority: P2)
**As a** user, **I want** a web interface where I can paste a problem statement, optionally upload code, select an LLM model, and see the full audit pipeline output **so that** I can use the auditor without CLI.

**Why this priority**: Makes the hybrid auditor accessible to non-CLI users and demonstrates the full pipeline visually.

**Independent Test**: Open localhost:8000, enter problem statement, select model, run audit; verify UI shows FormalSpec → Hypotheses (tagged) → Certificates → Root Cause Analysis.

**Acceptance Scenarios**:
1. **Given** GUI at localhost:8000, **When** I enter "Implement a session cache with TTL" and click Run, **Then** I see the formal spec, hypothesis list with deterministic/LLM tags, certificates, and root cause analysis panels.
2. **Given** WebSocket streaming, **When** LLM analysis runs, **Then** progress updates appear in real-time.

---

### User Story 5 - Local LLM Integration (Ollama/OmniRoute) (Priority: P2)
**As a** developer, **I want** the system to use local Ollama models (qwen2.5-coder:14b, codellama, deepseek-coder) or OmniRoute **so that** audit runs work offline/privately without external API keys.

**Why this priority**: Privacy, cost, and reliability - no dependency on external cloud LLMs.

**Independent Test**: With Ollama running locally, run enhanced audit; verify all LLM calls route to local models.

**Acceptance Scenarios**:
1. **Given** Ollama with qwen2.5-coder:14b, **When** health check runs, **Then** it returns true.
2. **Given** OmniRoute configured, **When** provider auto-selects, **Then** it routes to best available model.
3. **Given** both unavailable, **When** audit runs, **Then** graceful degradation to deterministic-only mode.

---

## Requirements

### Functional Requirements

- **FR-001**: System MUST convert natural language problem statements into FormalSpec Pydantic models with algorithm_type, invariants, constraints, edge_cases, complexity_requirements.
- **FR-002**: System MUST generate deterministic hypotheses using existing Generator rules (INVARIANT, BOUNDARY_CASE, COMPLEXITY types).
- **FR-003**: System MUST generate LLM semantic hypotheses (SEMANTIC_INVARIANT, CONCURRENCY_HAZARD, MEMORY_SAFETY, API_CONTRACT types) via structured output prompting.
- **FR-004**: System MUST merge and deduplicate hypotheses from both sources, ranking by priority (1-5) and confidence (0-1).
- **FR-005**: System MUST execute the GEE loop with hybrid hypotheses through existing Executor and Evaluator (unchanged deterministic core).
- **FR-006**: System MUST produce RootCauseAnalysis for each finding with root_cause, violated_invariant, counterexample_explanation, suggested_fix, fix_confidence, related_patterns, prevention_advice.
- **FR-007**: System MUST provide LLMProvider abstraction with OllamaProvider and OmniRouteProvider implementations supporting generate_structured, generate, health_check.
- **FR-008**: System MUST accept LLMConfig with provider selection (ollama/omniroute/auto), model, timeout, temperature.
- **FR-009**: System MUST provide enhanced CLI entry point (audit_runner_enhanced.py) accepting --problem, --code-path, --model, --target.
- **FR-010**: System MUST provide enhanced GUI endpoints: POST /api/audit/enhanced, GET /api/models, WebSocket /api/analysis/ws.
- **FR-011**: System MUST extend AuditReport schema with root_cause_analyses field.
- **FR-012**: System MUST preserve all 34 existing tests passing (zero regressions on deterministic core).
- **FR-013**: System MUST detect all 6 mutants as Verdaderos Positivos (VP) in mutation matrix (unchanged).
- **FR-014**: System MUST log all LLM interactions in audit_events.jsonl with IA level Ámbar (hypotheses) / Verde (explanations).

### Key Entities

- **FormalSpec**: Algorithm type (HASH_TABLE, BST, GENERIC), invariants (mathematical properties), constraints (preconditions, bounds), edge cases, complexity requirements, optional reference implementation.
- **Hypothesis**: Statement, formal_invariant, test_strategy, hypothesis_type (INVARIANT/BOUNDARY_CASE/COMPLEXITY/SEMANTIC_INVARIANT/CONCURRENCY_HAZARD/MEMORY_SAFETY/API_CONTRACT), confidence, priority, source (deterministic/LLM).
- **RootCauseAnalysis**: Finding ID, natural language root cause, violated invariant, counterexample explanation, suggested code fix, confidence, related patterns, prevention advice.
- **LLMConfig**: Provider, base URL, model, timeout, retries, temperature.
- **EnhancedAuditReport**: Base AuditReport + FormalSpec + RootCauseAnalyses[].

---

## Success Criteria

### Measurable Outcomes

- **SC-001**: All 34 original regression tests pass (zero regressions).
- **SC-002**: Enhanced audit accepts problem statement → produces valid FormalSpec with ≥3 invariants.
- **SC-003**: Hybrid generator produces ≥2 LLM hypotheses + all deterministic ones per audit run.
- **SC-004**: Root cause analyzer explains each finding with fix suggestion; ≥80% fix suggestions syntactically valid.
- **SC-005**: GUI shows formal spec, hypotheses (tagged deterministic/LLM), certificates, root cause analysis.
- **SC-006**: Mutation detection unchanged - 6/6 mutants detected as VP.
- **SC-007**: Full enhanced audit latency <30s on local Ollama (qwen2.5-coder:14b).
- **SC-008**: Graceful degradation - deterministic GEE runs when LLM unavailable.

---

## Assumptions

- **A-001**: Ollama is installed and running locally with at least one code-specialized model (qwen2.5-coder:14b recommended).
- **A-002**: OmniRoute MCP server is available for multi-provider routing (optional fallback).
- **A-003**: Existing deterministic GEE core (Generator, Executor, Evaluator, Validators) remains unchanged - only extended via new llm/ module.
- **A-004**: Pydantic v2 is used for all structured schemas (existing codebase standard).
- **A-005**: Python 3.11+ with asyncio for async LLM calls.
- **A-006**: FastAPI + HTMX GUI continues to serve at localhost:8000.
- **A-007**: Structured output prompting (JSON schema) works reliably with selected local models.
- **A-008**: Deterministic fallback (AST parsing for code, rule-based for hypotheses) covers LLM failures.
- **A-009**: Project structure follows existing agent/ layout; new llm/ subpackage added alongside context/, prompts/, loop/, tools/, memory/, schemas/.

---

## Constitution Check (from .specify/memory/constitution.md)

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Verificación Independiente y Determinista | ✅ PASS | LLM outputs are hypotheses/explanations ONLY; certificates from validators remain source of truth |
| II. Arquitectura GEE | ✅ PASS | Existing GEE loop unchanged; LLM augments Generator input and adds post-Evaluator analysis |
| III. Trazabilidad Estricta | ✅ PASS | All LLM interactions logged in audit_events.jsonl with IA level Ámbar/Verde |
| IV. Banco de Mutantes | ✅ PASS | Mutation matrix unchanged; 6 mutants, VP/FP/FN classification preserved |
| V. Reproducibilidad por Comando Único | ✅ PASS | Enhanced runner adds CLI flags; `make all` still runs deterministic suite |

**No constitution violations** - LLM use is Ámbar (hypotheses subject to deterministic verification) and Verde (explanations), never Rojo (final decisions without certificates).