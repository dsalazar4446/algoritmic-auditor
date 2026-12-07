# Tech Stack

## Language & Runtime
- **Python 3.11+** (strictly required, system python 2.7.18 is NOT used)
- Virtual environment: `.venv/bin/python` (always use this for tests)

## Core Dependencies (requirements.txt)
- `pydantic>=2.7.0` - Strict schema validation, extra="forbid"
- `pytest>=8.0.0` - Test runner
- `hypothesis>=6.100.0` - Property-based testing
- `matplotlib>=3.8.0` - Plotting for experiments
- `tabulate>=0.9.0` - Table formatting
- `fastapi` - Web API framework (GUI)
- `uvicorn` - ASGI server
- `jinja2` - Template engine
- `websockets` - WebSocket support
- `httpx` - HTTP client (all LLM providers)
- `python-multipart` - Form parsing
- `python-dotenv` - Environment config
- `pytest-asyncio` - Async test support

## Build/Dev Tools
- `make` - Primary build automation (Makefile)
- `run_all.sh` - Single-command full suite execution
- `pytest.ini` - Test configuration (asyncio mode auto)

## Project Structure
- No `pyproject.toml` / `setup.py` - Not a package, run from source
- Source layout: modules at root (`agent/`, `algorithms/`, `validators/`, `mutants/`, `tests/`, `experiments/`, `gui/`)
- `sys.path.insert(0, ...)` used in entry points for imports

## GUI Stack
- FastAPI + HTMX + WebSocket ("Comando estelar" / "Stellar Command")
- Real-time streaming audit via `/api/audit/enhanced/stream`