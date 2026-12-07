# Code Conventions

## Python Style
- **Type hints mandatory** - All functions/methods annotated
- **Pydantic v2** - `model_config = ConfigDict(extra="forbid", strict=True)` on all output models
- **Immutable data** - `@dataclass(frozen=True)` or Pydantic `frozen=True`
- **Async/await** - All LLM provider methods async, consumer methods async
- **Error handling** - Custom exceptions in `agent/llm/errors.py`, public errors sanitized

## LLM Provider Contract (`HTTPProvider`)
```python
async def generate(prompt: str, system_prompt: str | None = None, **kwargs) -> str
async def generate_structured(prompt: str, schema: type[BaseModel], system_prompt: str | None = None, **kwargs) -> BaseModel
async def generate_stream(prompt: str, system_prompt: str | None = None, **kwargs) -> AsyncGenerator[str, None]
async def health_check() -> bool
async def get_available_models() -> list[str]
```

## OWASP Safety Patterns
- **Response bounding** - `HTTP_RESPONSE_BYTES = 512 * 1024`, `MODEL_RESPONSE_BYTES = 128 * 1024`
- **Streaming byte counting** - Count during stream, raise `SafetyViolation("response_limit")` or `SafetyViolation("model_response_limit")`
- **Output contracts** - `LLMOutputModel` base with `extra="forbid"`, bounded fields:
  - `Identifier`: max 200 chars
  - `OutputText`: max 8 KiB UTF-8
  - `OutputCode`: max 32 KiB UTF-8
  - Lists: max 50 elements
- **Authority containment** - Server assigns IDs (`finding_id`, `hypothesis_id`), model cannot inject

## Testing Patterns
- `httpx.MockTransport` for provider tests
- `pytest.mark.asyncio` for async tests
- Property-based with Hypothesis where applicable
- Deterministic seeds for reproducibility

## Naming Conventions
- Modules: snake_case (`root_cause_analyzer.py`)
- Classes: PascalCase (`RootCauseAnalyzer`)
- Functions: snake_case (`analyze_root_causes`)
- Constants: UPPER_SNAKE_CASE (`HTTP_RESPONSE_BYTES`)
- Private: leading underscore (`_fallback_analysis`)

## File Organization
- One class per file typically
- Schemas grouped by domain in `agent/schemas/`
- Tests mirror source structure in `tests/`
- No `__pycache__` commits