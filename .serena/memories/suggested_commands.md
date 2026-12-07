# Suggested Commands

## Development Workflow
```bash
# Full suite from clean clone (reproducibility)
make all
# or
bash run_all.sh

# Individual commands
make setup      # Create venv + install deps
make test       # Run pytest suite (601 tests)
make audit      # Run audit_runner.py (deterministic only)
make experiments # Run benchmarks + generate plots
make gui        # Start FastAPI GUI at http://localhost:8000
make clean      # Remove __pycache__, .pytest_cache
```

## Test Commands (always use venv python)
```bash
# Full test suite
.venv/bin/python -m pytest -v

# Specific test files
.venv/bin/python -m pytest tests/test_llm_output_contracts.py -v
.venv/bin/python -m pytest tests/test_owasp_response_bounding.py -v
.venv/bin/python -m pytest tests/test_owasp_inputs.py -v
.venv/bin/python -m pytest tests/test_owasp_transport.py -v

# OWASP Section 3 tests (109 tests)
.venv/bin/python -m pytest tests/test_llm_output_contracts.py tests/test_owasp_response_bounding.py -v

# Mutation testing
.venv/bin/python -m pytest tests/test_mutants_matrix.py -v
```

## Audit Runner Commands
```bash
# Enhanced runner (hybrid features)
.venv/bin/python audit_runner_enhanced.py --help

# Full mutant bank audit
.venv/bin/python audit_runner_enhanced.py --full --provider ollama --model qwen2.5-coder:14b

# Single target
.venv/bin/python audit_runner_enhanced.py --target HASH_TABLE --problem "Session cache with TTL"
.venv/bin/python audit_runner_enhanced.py --target BST --code-file ./my_bst.py

# Specific mutant
.venv/bin/python audit_runner_enhanced.py --target HASH_TABLE --mutant M1 --problem "Hash table with resize"

# Disable hybrid features (deterministic only)
.venv/bin/python audit_runner_enhanced.py --full --no-hybrid
```

## GUI
```bash
# Start GUI server
make gui
# or
.venv/bin/python -m uvicorn gui.main:app --reload

# Access at http://localhost:8000
# Streaming endpoint: POST /api/audit/enhanced/stream
```

## Critical Notes
- **ALWAYS use `.venv/bin/python`** - system python is 2.7.18 (pyenv default)
- Project requires Python 3.11+
- No `pyproject.toml` - run from source with sys.path.insert