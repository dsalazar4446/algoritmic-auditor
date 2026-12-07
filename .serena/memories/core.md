# Core Project Memory

## Project Overview
**Hybrid AI-Enhanced Algorithmic Auditor** - Sistema de auditoría algorítmica que combina validación determinista (GEE: Generator-Executor-Evaluator) con aumento LLM para detectar defectos en estructuras de datos fundamentales.

## Target Algorithms
1. **ChainingHashTable** - Tabla hash con encadenamiento, factor de carga α ≤ 0.75, rehash dinámico
2. **BinarySearchTree** - BST con invariante de orden, eliminación en 3 casos (incluyendo sucesor in-order), altura iterativa

## Core Architecture (6 Pillars)
```
agent/
├── context/       # Especificaciones formales, cotas e invariantes (algorithm_specs.py)
├── prompts/       # Catálogo de prompts tipados y directivas deontológicas
├── loop/          # Orquestador GEE (audit_loop.py) y criterios de parada
├── tools/         # Sandbox aislado, oráculos diferenciales, certificadores
├── memory/        # Memoria de trabajo, historial hipótesis, almacén evidencias
└── schemas/       # Modelos Pydantic inmutables
```

## Mutant Bank (6 mutants for detection testing)
- M1: Hash collapse (constant 0 return)
- M2: Rehash element loss
- M3: Broken chain on delete
- M4: BST order violation
- M5: Successor bug in delete (2 children)
- M6: Subtle height calculation error

## Deterministic Validation Core (Source of Truth)
- `validators/hash_validator.py` - Buckets, dispersion, load factors
- `validators/bst_validator.py` - BST invariant, acyclicity, heights
- Certificates: `HashCertificate`, `BSTCertificate` (Pydantic, immutable)

## LLM Augmentation Layers
1. **Problem Statement Engine** - NL → FormalSpec extraction
2. **Hybrid Hypothesis Generator** - LLM proposes adversarial test sequences
3. **Root Cause Analyzer** - LLM explains findings, suggests fixes

## 5 LLM Providers (all HTTP native)
- Ollama (local), OmniRoute (gateway), OpenAI, Anthropic/Claude, Google Gemini

## OWASP Prompt Injection Defenses
- **Sección 2** (Complete): Input validation, transport security, log sanitization, private monitoring
- **Sección 3** (Complete): Response bounding (512 KiB HTTP, 128 KiB model), typed output contracts, finding_id validation
- **Sección 4** (Pending): DOM regression tests, authority containment, inert outputs

## Key Files
- `audit_runner_enhanced.py` - Enhanced CLI with hybrid features
- `agent/llm/providers.py` - All 5 providers with bounded streaming
- `agent/schemas/formal_spec.py` - Strict output contracts (LLMOutputModel)
- `agent/llm/safety.py` - Safety constants and violations
- `agent/llm/root_cause_analyzer.py` - finding_id validation
- `tests/test_llm_output_contracts.py` - 90 tests for output contracts
- `tests/test_owasp_response_bounding.py` - 5 tests for response limits

## Test Suite
- 601 tests passing (full suite)
- 109 OWASP Section 3 tests passing
- Python 3.11+ required (venv at `.venv/bin/python`)