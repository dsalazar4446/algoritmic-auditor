# Task Completion Checklist

## Commands and Verification Steps
To consider a task done:

1. **Run tests** - `make test` or `./venv/bin/pytest -v` to ensure no regressions
2. **Check formatting** - `git diff --check` to ensure no whitespace/formatting issues  
3. **Update bitacora.md** - Add task completion entry (via `obsidian_append_note`)
4. **Update _resumen.md** - Update status if necessary (via `obsidian_write_note` or `obsidian_patch_note`)
5. **If changing GUI or API** - Run preview server and verify changes

## Python Environment
- ALWAYS use `.venv/bin/python` for tests (system python is 2.7.18)
- Virtual environment must be activated for any Python commands

## OWASP Section Tests
- Section 3 (Response bounding + contracts): `test_llm_output_contracts.py` (90 tests), `test_owasp_response_bounding.py` (5 tests)
- Section 2 (Input validation + transport + log sanitization): `test_owasp_inputs.py`, `test_owasp_transport.py`, `test_owasp_log_sanitization.py`, `test_owasp_screening.py`
- Full OWASP suite: 36+ tests