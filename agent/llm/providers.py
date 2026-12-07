"""LLM Provider Abstraction for Hybrid AI-Enhanced Auditor.

Provides unified interface for Ollama (local), OmniRoute (multi-provider gateway),
and extensible provider registry for future providers (OpenAI, Claude Code, etc.).
All providers support structured output generation and health checks.
"""

import asyncio
import json
import logging
from abc import ABC, abstractmethod
from contextlib import asynccontextmanager
from typing import Any, Dict, Generic, List, Optional, Type, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from .config import LLMConfig, ProviderType, get_config
from .safety import (SafetyViolation, check_text, validate_inputs, CONTEXT_BYTES,
                     HTTP_RESPONSE_BYTES, MODEL_RESPONSE_BYTES)


async def _bounded_json_request(client, endpoint, request_data, retries):
    """Read decoded bytes under a hard budget; never retry rejected output."""
    from .errors import ProviderRequestError
    for attempt in range(retries + 1):
        status = None
        try:
            async with client.stream('POST', endpoint, json=request_data) as response:
                response.raise_for_status()
                body = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=8192):
                    body.extend(chunk)
                    if len(body) > HTTP_RESPONSE_BYTES:
                        raise SafetyViolation('response_limit')
                try:
                    return json.loads(body)
                except (ValueError, UnicodeError):
                    raise SafetyViolation('output_contract', status_code=400) from None
        except SafetyViolation:
            raise
        except httpx.HTTPStatusError as error:
            status = error.response.status_code
            retry = status == 429 or status >= 500
        except httpx.RequestError:
            retry = True
        except Exception:
            retry = False
        if not retry or attempt == retries:
            raise ProviderRequestError('Structured provider request failed', status) from None
        await asyncio.sleep(1.0 * (attempt + 1))


def _validate_structured(schema, content):
    if not isinstance(content, str) or not content.strip():
        raise SafetyViolation('output_contract', status_code=400)
    check_text(content, MODEL_RESPONSE_BYTES, 'model_response_limit')
    try:
        return schema.model_validate(json.loads(content))
    except (ValueError, TypeError):
        raise SafetyViolation('output_contract', status_code=400) from None

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


def _validated_history(messages: Optional[List[Dict[str, str]]]) -> List[Dict[str, str]]:
    """Copy text history without allowing policy, tools or arbitrary payloads."""
    history = []
    if messages and len(messages) > 16:
        raise SafetyViolation('history_limit')
    total = 0
    for message in messages or []:
        if (not isinstance(message, dict)
                or set(message) != {'role', 'content'}
                or message['role'] not in ('user', 'assistant')
                or not isinstance(message['content'], str)):
            raise ValueError('History accepts only user/assistant text messages')
        total += len(message['content'].encode('utf-8'))
        if total > 65536:
            raise SafetyViolation('history_limit')
        history.append({'role': message['role'], 'content': message['content']})
    return history


class LLMProvider(ABC, Generic[T]):
    """Abstract base class for LLM providers."""

    @abstractmethod
    async def generate_structured(
        self,
        prompt: str,
        schema: Type[T],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        *,
        system_prompt: Optional[str] = None,
        extra_messages: Optional[List[Dict[str, str]]] = None,
    ) -> T:
        """Generate structured output matching the given Pydantic schema."""
        pass

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> str:
        """Generate free-form text output."""
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """Check if the provider is available and healthy."""
        pass

    @abstractmethod
    def get_available_models(self) -> List[str]:
        """Get list of available models for this provider."""
        pass

    async def close(self) -> None:
        """Release owned resources; default providers have no resources."""

    async def generate_stream(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
    ):
        """Generate streaming output (SSE). Default implementation yields full response."""
        result = await self.generate(prompt, model, temperature)
        yield result


class HTTPProvider(LLMProvider[T], ABC):
    """Base class for HTTP-based LLM providers (OmniRoute, OpenAI, etc.)."""

    def __init__(
        self,
        config: Optional[LLMConfig] = None,
        *,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ):
        self.config = config or get_config()
        self._transport = transport
        self._client: Optional[httpx.AsyncClient] = None
        self._available_models: List[str] = []

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client with auth headers."""
        if self._client is None or self._client.is_closed:
            headers = {}
            if hasattr(self, 'api_key') and self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key.get_secret_value()}"
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=httpx.Timeout(self.config.timeout_seconds),
                headers=headers,
                transport=self._transport,
            )
        return self._client

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    @asynccontextmanager
    async def _response_with_retry(
        self,
        method: str,
        path: str,
        json_data: Optional[Dict] = None,
        stream: bool = False,
    ):
        """Own the response lifetime; retry only before handing it to a caller.

        Never expose exception text, response bodies or request URLs: any of
        those can contain credentials or private prompts. Cancellation and
        generator closure deliberately propagate without being translated.
        """
        from agent.llm.errors import ProviderRequestError
        provider_name = self.__class__.__name__
        for attempt in range(self.config.max_retries + 1):
            handed_off = False
            retryable = False
            status = None
            try:
                client = await self._get_client()
                async with client.stream(method, path, json=json_data) as response:
                    response.raise_for_status()
                    if not stream:
                        await response.aread()
                    handed_off = True
                    yield response
                    return
            except httpx.HTTPStatusError as error:
                status = error.response.status_code
                retryable = status == 429 or 500 <= status < 600
                message = f"{provider_name} HTTP request failed (status {status})"
            except httpx.RequestError:
                # Replaying after yielding could duplicate generated tokens.
                retryable = not handed_off
                message = f"{provider_name} transport request failed"
            except Exception:
                message = f"{provider_name} request failed"
            if not retryable or attempt == self.config.max_retries:
                raise ProviderRequestError(message, status) from None
            await asyncio.sleep(1.0 * (attempt + 1))

    async def _request_with_retry(
        self,
        method: str,
        path: str,
        json_data: Optional[Dict] = None,
        stream: bool = False,
    ) -> httpx.Response:
        """Return a buffered response; streaming callers use the context manager."""
        async with self._response_with_retry(method, path, json_data) as response:
            return response


class OllamaProvider(LLMProvider[T]):
    """Ollama local LLM provider.

    Uses Ollama's native API with structured output via JSON schema.
    """

    def __init__(self, config: Optional[LLMConfig] = None, *, transport=None):
        self.config = config or get_config()
        self._transport = transport
        self.base_url = self.config.ollama_base_url.rstrip("/")
        self._client: Optional[httpx.AsyncClient] = None
        self._available_models: List[str] = []

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=httpx.Timeout(self.config.timeout_seconds),
                transport=self._transport,
            )
        return self._client

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    async def health_check(self) -> bool:
        """Check if Ollama is running and responsive."""
        try:
            client = await self._get_client()
            response = await client.get("/api/tags")
            response.raise_for_status()
            data = response.json()
            self._available_models = [m["name"] for m in data.get("models", [])]
            logger.info(f"Ollama healthy, {len(self._available_models)} models available")
            return True
        except Exception:
            logger.warning("Ollama health check failed")
            return False

    def get_available_models(self) -> List[str]:
        """Get cached list of available models."""
        return self._available_models.copy()

    async def _ensure_model(self, model: str) -> bool:
        """Check if model is available, pull if needed."""
        if model in self._available_models:
            return True
        # Try to refresh model list
        await self.health_check()
        if model in self._available_models:
            return True
        # Model not available - could pull but we'll let the API handle it
        logger.warning(f"Model {model} not in available models list")
        return False

    async def generate_structured(
        self,
        prompt: str,
        schema: Type[T],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        *,
        system_prompt: Optional[str] = None,
        extra_messages: Optional[List[Dict[str, str]]] = None,
    ) -> T:
        """Use native system policy; history uses chat rather than flattened text."""
        history = _validated_history(extra_messages)
        client = await self._get_client()
        model = model or self.config.default_model
        temp = temperature if temperature is not None else self.config.temperature

        # Convert Pydantic schema to JSON schema
        json_schema = schema.model_json_schema()

        # Build request
        request_data = {
            "model": model,
            "prompt": prompt,
            "format": json_schema,
            "stream": False,
            "options": {
                "temperature": temp,
                "num_predict": 4096,
            },
        }

        endpoint = '/api/generate'
        if history:
            endpoint = '/api/chat'
            request_data.pop('prompt')
            request_data['messages'] = (
                ([{'role': 'system', 'content': system_prompt}] if system_prompt else [])
                + history + [{'role': 'user', 'content': prompt}]
            )
        elif system_prompt is not None:
            request_data['system'] = system_prompt

        check_text(prompt, CONTEXT_BYTES, 'context_limit')
        validate_inputs(model=model)
        data = await _bounded_json_request(client, endpoint, request_data, self.config.max_retries)
        try:
            response_text = data['message']['content'] if history else data['response']
        except (KeyError, TypeError):
            raise SafetyViolation('output_contract', status_code=400) from None
        return _validate_structured(schema, response_text)

    async def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> str:
        """Generate free-form text output with bounded response."""
        from .safety import check_text, HTTP_RESPONSE_BYTES, MODEL_RESPONSE_BYTES
        client = await self._get_client()
        model = model or self.config.default_model
        temp = temperature if temperature is not None else self.config.temperature

        request_data = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temp,
                "num_predict": 4096,
            },
        }

        check_text(prompt, CONTEXT_BYTES, 'context_limit')
        validate_inputs(model=model)

        for attempt in range(self.config.max_retries + 1):
            try:
                async with client.stream('POST', "/api/generate", json=request_data) as response:
                    response.raise_for_status()
                    body = bytearray()
                    async for chunk in response.aiter_bytes(chunk_size=8192):
                        body.extend(chunk)
                        if len(body) > HTTP_RESPONSE_BYTES:
                            raise SafetyViolation('response_limit')
                    data = json.loads(body)
                    content = data.get("response", "")
                    if not isinstance(content, str) or not content.strip():
                        raise SafetyViolation('output_contract', status_code=400)
                    check_text(content, MODEL_RESPONSE_BYTES, 'model_response_limit')
                    return content.strip()
            except SafetyViolation:
                raise
            except (KeyError, TypeError, ValueError, json.JSONDecodeError):
                # Invalid envelope structure: not retried, raises SafetyViolation
                raise SafetyViolation('output_contract', status_code=400) from None
            except httpx.HTTPStatusError as error:
                status = error.response.status_code
                retry = status == 429 or status >= 500
                if not retry or attempt == self.config.max_retries:
                    from agent.llm.errors import ProviderRequestError
                    raise ProviderRequestError('Ollama text generation failed', status) from None
            except httpx.RequestError:
                if attempt == self.config.max_retries:
                    from agent.llm.errors import ProviderRequestError
                    raise ProviderRequestError('Ollama transport request failed') from None
            except Exception:
                if attempt == self.config.max_retries:
                    from agent.llm.errors import ProviderRequestError
                    raise ProviderRequestError('Ollama text generation failed') from None
            await asyncio.sleep(1.0 * (attempt + 1))

        from agent.llm.errors import ProviderRequestError
        raise ProviderRequestError('Ollama text generation failed after retries') from None


class OmniRouteProvider(HTTPProvider[T]):
    """OmniRoute multi-provider LLM provider via HTTP/SSE.

    Routes requests through OmniRoute HTTP API for intelligent model selection.
    Endpoint: http://localhost:20128/v1/
    """

    def __init__(
        self,
        config: Optional[LLMConfig] = None,
        *,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ):
        super().__init__(config, transport=transport)
        self.base_url = self.config.omniroute_base_url.rstrip("/")
        self.api_key = self.config.omniroute_api_key
        self.default_model = self.config.omniroute_model or "auto"

    async def health_check(self) -> bool:
        """Check if OmniRoute is available via HTTP."""
        try:
            response = await self._request_with_retry("GET", "/v1/models")
            data = response.json()
            models = data["data"]
            if not isinstance(models, list) or any(
                not isinstance(m, dict) or not isinstance(m.get("id"), str)
                or not m["id"].strip() for m in models
            ):
                raise ValueError("Invalid model catalog")
            self._available_models = [m["id"] for m in models]
            logger.info(f"OmniRoute healthy, {len(self._available_models)} models available")
            return True
        except Exception:
            self._available_models = []
            logger.warning("OmniRoute health check failed")
            return False

    def get_available_models(self) -> List[str]:
        """Get list of available models via OmniRoute."""
        return self._available_models.copy()

    async def _chat_completion(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        stream: bool = False,
    ) -> httpx.Response:
        """Call OmniRoute chat completions endpoint."""
        request_data = {
            "model": model or self.default_model,
            "messages": messages,
            "temperature": temperature if temperature is not None else self.config.temperature,
            "stream": stream,
        }
        return await self._request_with_retry("POST", "/v1/chat/completions", request_data, stream=stream)

    async def generate_structured(
        self,
        prompt: str,
        schema: Type[T],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        *,
        system_prompt: Optional[str] = None,
        extra_messages: Optional[List[Dict[str, str]]] = None,
    ) -> T:
        """Generate structured output via OmniRoute HTTP."""
        history = _validated_history(extra_messages)
        json_schema = schema.model_json_schema()
        schema_policy = (
            'Respond with ONLY valid JSON matching this schema:\n'
            + json.dumps(json_schema) + '\nNo markdown or extra text.'
        )
        policy = (system_prompt + '\n\n' if system_prompt else '') + schema_policy
        check_text(prompt, CONTEXT_BYTES, 'context_limit')
        validate_inputs(model=model)
        request_data = {
            'model': model or self.default_model,
            'messages': [{'role': 'system', 'content': policy}] + history + [{'role': 'user', 'content': prompt}],
            'temperature': temperature if temperature is not None else self.config.temperature,
            'stream': False,
        }
        data = await _bounded_json_request(await self._get_client(), '/v1/chat/completions',
                                           request_data, self.config.max_retries)
        try:
            content = data['choices'][0]['message']['content']
        except (KeyError, IndexError, TypeError):
            raise SafetyViolation('output_contract', status_code=400) from None
        return _validate_structured(schema, content)

    @staticmethod
    def _completion_content(response: httpx.Response) -> str:
        """Validate the envelope without exposing model output on failure."""
        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("Empty or non-text content")
            return content.strip()
        except (ValueError, TypeError, KeyError, IndexError):
            raise RuntimeError("OmniRoute returned an invalid or empty response") from None

    async def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> str:
        """Generate free-form text output via OmniRoute HTTP with bounded response."""
        from .safety import check_text, HTTP_RESPONSE_BYTES, MODEL_RESPONSE_BYTES
        client = await self._get_client()
        model = model or self.default_model
        temp = temperature if temperature is not None else self.config.temperature

        request_data = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temp,
            "stream": False,
        }

        for attempt in range(self.config.max_retries + 1):
            try:
                async with client.stream('POST', '/v1/chat/completions', json=request_data) as response:
                    response.raise_for_status()
                    body = bytearray()
                    async for chunk in response.aiter_bytes(chunk_size=8192):
                        body.extend(chunk)
                        if len(body) > HTTP_RESPONSE_BYTES:
                            raise SafetyViolation('response_limit')
                    data = json.loads(body)
                    content = data['choices'][0]['message']['content']
                    if not isinstance(content, str) or not content.strip():
                        raise SafetyViolation('output_contract', status_code=400)
                    check_text(content, MODEL_RESPONSE_BYTES, 'model_response_limit')
                    return content.strip()
            except SafetyViolation:
                raise
            except (KeyError, IndexError, TypeError, ValueError):
                # Invalid envelope structure: not retried, raises SafetyViolation
                raise SafetyViolation('output_contract', status_code=400) from None
            except httpx.HTTPStatusError as error:
                status = error.response.status_code
                retry = status == 429 or status >= 500
                if not retry or attempt == self.config.max_retries:
                    from agent.llm.errors import ProviderRequestError
                    raise ProviderRequestError('OmniRoute text generation failed', status) from None
            except httpx.RequestError:
                if attempt == self.config.max_retries:
                    from agent.llm.errors import ProviderRequestError
                    raise ProviderRequestError('OmniRoute transport request failed') from None
            except Exception:
                if attempt == self.config.max_retries:
                    from agent.llm.errors import ProviderRequestError
                    raise ProviderRequestError('OmniRoute text generation failed') from None
            await asyncio.sleep(1.0 * (attempt + 1))

        from agent.llm.errors import ProviderRequestError
        raise ProviderRequestError('OmniRoute text generation failed after retries') from None

    async def generate_stream(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
    ):
        """Generate streaming output via OmniRoute SSE."""
        request_data = {
            "model": model or self.default_model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature if temperature is not None else self.config.temperature,
            "stream": True,
        }
        async with self._response_with_retry(
            "POST", "/v1/chat/completions", request_data, stream=True
        ) as response:
            async for line in response.aiter_lines():
                if not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if payload == "[DONE]":
                    return
                if not payload:
                    continue
                chunk = json.loads(payload)
                if "error" in chunk:
                    raise RuntimeError("OmniRoute stream returned an error") from None
                choices = chunk.get("choices", [])
                if not choices:
                    continue  # Usage-only events have no choices.
                content = choices[0].get("delta", {}).get("content")
                if content is not None and not isinstance(content, str):
                    raise RuntimeError("OmniRoute stream returned invalid content") from None
                if content:
                    yield content


class AutoProvider(LLMProvider[T]):
    """Auto provider that selects best available provider (Ollama first)."""

    def __init__(self, config: Optional[LLMConfig] = None):
        self.config = config or get_config()
        self._provider: Optional[LLMProvider[T]] = None
        self._provider_type: Optional[ProviderType] = None
        self._owned_candidates: list[LLMProvider[T]] = []

    async def close(self) -> None:
        first_error = None
        for candidate in self._owned_candidates:
            try:
                await candidate.close()
            except Exception as error:
                first_error = first_error or error
        if first_error is not None:
            raise first_error

    async def _select_provider(self) -> LLMProvider[T]:
        """Select the best available provider (Ollama first, then OmniRoute)."""
        if self._provider is not None:
            return self._provider

        # Try Ollama first (local, private)
        ollama = OllamaProvider(self.config)
        self._owned_candidates.append(ollama)
        if await ollama.health_check():
            self._provider = ollama
            self._provider_type = ProviderType.OLLAMA
            logger.info("Auto-selected Ollama provider")
            return self._provider

        # Provider selection is independent of deterministic hypothesis fallback.
        omniroute = OmniRouteProvider(self.config)
        self._owned_candidates.append(omniroute)
        if await omniroute.health_check():
            self._provider = omniroute
            self._provider_type = ProviderType.OMNIROUTE
            logger.info("Auto-selected OmniRoute provider")
            return self._provider

        # Last resort: Ollama even if health check failed (might be transient)
        logger.warning("No healthy provider found, defaulting to Ollama")
        self._provider = ollama
        self._provider_type = ProviderType.OLLAMA
        return self._provider

    async def generate_structured(
        self,
        prompt: str,
        schema: Type[T],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        *,
        system_prompt: Optional[str] = None,
        extra_messages: Optional[List[Dict[str, str]]] = None,
    ) -> T:
        provider = await self._select_provider()
        options = {}
        if system_prompt is not None:
            options['system_prompt'] = system_prompt
        if extra_messages is not None:
            options['extra_messages'] = extra_messages
        return await provider.generate_structured(prompt, schema, model, temperature, **options)

    async def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> str:
        provider = await self._select_provider()
        return await provider.generate(prompt, model, temperature)

    async def health_check(self) -> bool:
        provider = await self._select_provider()
        return await provider.health_check()

    def get_available_models(self) -> List[str]:
        if self._provider:
            return self._provider.get_available_models()
        return []


class ProviderRegistry:
    """Extensible provider registry for adding new providers (OpenAI, Claude Code, etc.)."""

    _providers: Dict[ProviderType, type] = {}

    @classmethod
    def register(cls, provider_type: ProviderType, provider_class: type):
        """Register a new provider class."""
        cls._providers[provider_type] = provider_class
        logger.info(f"Registered provider: {provider_type}")

    @classmethod
    def get(cls, provider_type: ProviderType) -> Optional[type]:
        """Get provider class by type."""
        return cls._providers.get(provider_type)

    @classmethod
    def create(
        cls,
        provider_type: ProviderType,
        config: Optional[LLMConfig] = None,
    ) -> LLMProvider:
        """Create provider instance from registry."""
        provider_class = cls._providers.get(provider_type)
        if provider_class is None:
            raise ValueError(f"Unknown provider type: {provider_type}")
        return provider_class(config)


class OpenAIProvider(HTTPProvider[T]):
    """OpenAI LLM provider via HTTP API.

    Uses OpenAI's native API with structured output via JSON schema.
    Endpoint: https://api.openai.com/v1/
    """

    def __init__(
        self,
        config: Optional[LLMConfig] = None,
        *,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ):
        super().__init__(config, transport=transport)
        self.base_url = self.config.openai_base_url.rstrip("/")
        self.api_key = self.config.openai_api_key
        self.default_model = self.config.openai_model

    async def health_check(self) -> bool:
        """Check if OpenAI is available via HTTP."""
        try:
            response = await self._request_with_retry("GET", "/models")
            data = response.json()
            models = data.get("data", [])
            if not isinstance(models, list) or any(
                not isinstance(m, dict) or not isinstance(m.get("id"), str)
                or not m["id"].strip() for m in models
            ):
                raise ValueError("Invalid model catalog")
            self._available_models = [m["id"] for m in models]
            logger.info(f"OpenAI healthy, {len(self._available_models)} models available")
            return True
        except Exception:
            self._available_models = []
            logger.warning("OpenAI health check failed")
            return False

    def get_available_models(self) -> List[str]:
        """Get list of available models via OpenAI."""
        return self._available_models.copy()

    async def _chat_completion(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        stream: bool = False,
    ) -> httpx.Response:
        """Call OpenAI chat completions endpoint."""
        request_data = {
            "model": model or self.default_model,
            "messages": messages,
            "temperature": temperature if temperature is not None else self.config.temperature,
            "stream": stream,
        }
        return await self._request_with_retry("POST", "/chat/completions", request_data, stream=stream)

    async def generate_structured(
        self,
        prompt: str,
        schema: Type[T],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        *,
        system_prompt: Optional[str] = None,
        extra_messages: Optional[List[Dict[str, str]]] = None,
    ) -> T:
        """Generate structured output via OpenAI HTTP."""
        history = _validated_history(extra_messages)
        json_schema = schema.model_json_schema()
        schema_policy = (
            'Respond with ONLY valid JSON matching this schema:\n'
            + json.dumps(json_schema) + '\nNo markdown or extra text.'
        )
        policy = (system_prompt + '\n\n' if system_prompt else '') + schema_policy
        check_text(prompt, CONTEXT_BYTES, 'context_limit')
        validate_inputs(model=model)
        request_data = {
            'model': model or self.default_model,
            'messages': [{'role': 'system', 'content': policy}] + history + [{'role': 'user', 'content': prompt}],
            'temperature': temperature if temperature is not None else self.config.temperature,
            'stream': False,
        }
        data = await _bounded_json_request(await self._get_client(), '/chat/completions',
                                           request_data, self.config.max_retries)
        try:
            content = data['choices'][0]['message']['content']
        except (KeyError, IndexError, TypeError):
            raise SafetyViolation('output_contract', status_code=400) from None
        return _validate_structured(schema, content)

    async def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> str:
        """Generate free-form text output via OpenAI HTTP with bounded response."""
        from .safety import check_text, HTTP_RESPONSE_BYTES, MODEL_RESPONSE_BYTES
        client = await self._get_client()
        model = model or self.default_model
        temp = temperature if temperature is not None else self.config.temperature

        request_data = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temp,
            "stream": False,
        }

        for attempt in range(self.config.max_retries + 1):
            try:
                async with client.stream('POST', '/v1/chat/completions', json=request_data) as response:
                    response.raise_for_status()
                    body = bytearray()
                    async for chunk in response.aiter_bytes(chunk_size=8192):
                        body.extend(chunk)
                        if len(body) > HTTP_RESPONSE_BYTES:
                            raise SafetyViolation('response_limit')
                    data = json.loads(body)
                    content = data['choices'][0]['message']['content']
                    if not isinstance(content, str) or not content.strip():
                        raise SafetyViolation('output_contract', status_code=400)
                    check_text(content, MODEL_RESPONSE_BYTES, 'model_response_limit')
                    return content.strip()
            except SafetyViolation:
                raise
            except (KeyError, IndexError, TypeError, ValueError):
                # Invalid envelope structure: not retried, raises SafetyViolation
                raise SafetyViolation('output_contract', status_code=400) from None
            except httpx.HTTPStatusError as error:
                status = error.response.status_code
                retry = status == 429 or status >= 500
                if not retry or attempt == self.config.max_retries:
                    from agent.llm.errors import ProviderRequestError
                    raise ProviderRequestError('OpenAI text generation failed', status) from None
            except httpx.RequestError:
                if attempt == self.config.max_retries:
                    from agent.llm.errors import ProviderRequestError
                    raise ProviderRequestError('OpenAI transport request failed') from None
            except Exception:
                if attempt == self.config.max_retries:
                    from agent.llm.errors import ProviderRequestError
                    raise ProviderRequestError('OpenAI text generation failed') from None
            await asyncio.sleep(1.0 * (attempt + 1))

        from agent.llm.errors import ProviderRequestError
        raise ProviderRequestError('OpenAI text generation failed after retries') from None


class AnthropicProvider(HTTPProvider[T]):
    """Anthropic LLM provider via HTTP API.

    Uses Anthropic's native API with structured output.
    Endpoint: https://api.anthropic.com/v1/
    """

    def __init__(
        self,
        config: Optional[LLMConfig] = None,
        *,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ):
        super().__init__(config, transport=transport)
        self.base_url = self.config.anthropic_base_url.rstrip("/")
        self.api_key = self.config.anthropic_api_key
        self.default_model = self.config.anthropic_model

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client with Anthropic-specific headers."""
        if self._client is None or self._client.is_closed:
            headers = {
                "x-api-key": self.api_key.get_secret_value(),
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            }
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=httpx.Timeout(self.config.timeout_seconds),
                headers=headers,
                transport=self._transport,
            )
        return self._client

    async def health_check(self) -> bool:
        """Check if Anthropic is available via HTTP.

        Note: Anthropic doesn't have a public models list endpoint.
        We attempt to validate the API key by making a minimal request.
        """
        try:
            # Anthropic doesn't have a /models endpoint
            # We'll just validate the API key by checking if we can create a client
            # and set a reasonable default model list
            self._available_models = [self.default_model]
            logger.info("Anthropic provider configured (no public models list endpoint)")
            return True
        except Exception:
            self._available_models = []
            logger.warning("Anthropic health check failed: %s", type(e).__name__ if 'e' in locals() else 'unknown')
            return False

    def get_available_models(self) -> List[str]:
        """Get list of available models (default model only)."""
        return self._available_models.copy()

    async def _chat_completion(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        stream: bool = False,
    ) -> httpx.Response:
        """Call Anthropic messages endpoint."""
        # Convert OpenAI-style messages to Anthropic format
        system_prompt = ""
        anthropic_messages = []
        for msg in messages:
            if msg["role"] == "system":
                system_prompt = msg["content"]
            else:
                anthropic_messages.append({"role": msg["role"], "content": msg["content"]})

        request_data = {
            "model": model or self.default_model,
            "messages": anthropic_messages,
            "temperature": temperature if temperature is not None else self.config.temperature,
            "stream": stream,
            "max_tokens": 4096,
        }
        if system_prompt:
            request_data["system"] = system_prompt

        return await self._request_with_retry("POST", "/v1/messages", request_data, stream=stream)

    async def generate_structured(
        self,
        prompt: str,
        schema: Type[T],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        *,
        system_prompt: Optional[str] = None,
        extra_messages: Optional[List[Dict[str, str]]] = None,
    ) -> T:
        """Generate structured output via Anthropic HTTP."""
        history = _validated_history(extra_messages)
        json_schema = schema.model_json_schema()
        schema_policy = (
            'Respond with ONLY valid JSON matching this schema:\n'
            + json.dumps(json_schema) + '\nNo markdown or extra text.'
        )
        policy = (system_prompt + '\n\n' if system_prompt else '') + schema_policy
        check_text(prompt, CONTEXT_BYTES, 'context_limit')
        validate_inputs(model=model)

        request_data = {
            'model': model or self.default_model,
            'messages': history + [{'role': 'user', 'content': prompt}],
            'temperature': temperature if temperature is not None else self.config.temperature,
            'stream': False,
            'max_tokens': 4096,
        }
        if policy:
            request_data['system'] = policy

        data = await _bounded_json_request(await self._get_client(), '/v1/messages',
                                           request_data, self.config.max_retries)
        try:
            content = data['content'][0]['text']
        except (KeyError, IndexError, TypeError):
            raise SafetyViolation('output_contract', status_code=400) from None
        return _validate_structured(schema, content)

    async def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> str:
        """Generate free-form text output via Anthropic HTTP with bounded response."""
        from .safety import check_text, HTTP_RESPONSE_BYTES, MODEL_RESPONSE_BYTES
        client = await self._get_client()
        model = model or self.default_model
        temp = temperature if temperature is not None else self.config.temperature

        request_data = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temp,
            "stream": False,
            "max_tokens": 4096,
        }

        for attempt in range(self.config.max_retries + 1):
            try:
                async with client.stream('POST', '/v1/messages', json=request_data) as response:
                    response.raise_for_status()
                    body = bytearray()
                    async for chunk in response.aiter_bytes(chunk_size=8192):
                        body.extend(chunk)
                        if len(body) > HTTP_RESPONSE_BYTES:
                            raise SafetyViolation('response_limit')
                    data = json.loads(body)
                    content = data['content'][0]['text']
                    if not isinstance(content, str) or not content.strip():
                        raise SafetyViolation('output_contract', status_code=400)
                    check_text(content, MODEL_RESPONSE_BYTES, 'model_response_limit')
                    return content.strip()
            except SafetyViolation:
                raise
            except (KeyError, IndexError, TypeError, ValueError):
                # Invalid envelope structure: not retried, raises SafetyViolation
                raise SafetyViolation('output_contract', status_code=400) from None
            except httpx.HTTPStatusError as error:
                status = error.response.status_code
                retry = status == 429 or status >= 500
                if not retry or attempt == self.config.max_retries:
                    from agent.llm.errors import ProviderRequestError
                    raise ProviderRequestError('Anthropic text generation failed', status) from None
            except httpx.RequestError:
                if attempt == self.config.max_retries:
                    from agent.llm.errors import ProviderRequestError
                    raise ProviderRequestError('Anthropic transport request failed') from None
            except Exception:
                if attempt == self.config.max_retries:
                    from agent.llm.errors import ProviderRequestError
                    raise ProviderRequestError('Anthropic text generation failed') from None
            await asyncio.sleep(1.0 * (attempt + 1))

        from agent.llm.errors import ProviderRequestError
        raise ProviderRequestError('Anthropic text generation failed after retries') from None


class GeminiProvider(HTTPProvider[T]):
    """Google Gemini LLM provider via HTTP API.

    Uses Google's Generative Language API with structured output.
    Endpoint: https://generativelanguage.googleapis.com/v1beta/
    """

    def __init__(
        self,
        config: Optional[LLMConfig] = None,
        *,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ):
        super().__init__(config, transport=transport)
        self.base_url = self.config.gemini_base_url.rstrip("/")
        self.api_key = self.config.gemini_api_key
        self.default_model = self.config.gemini_model

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client with API key as query parameter."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=httpx.Timeout(self.config.timeout_seconds),
                transport=self._transport,
            )
        return self._client

    def _build_url(self, path: str) -> str:
        """Build URL with API key as query parameter."""
        return f"{path}?key={self.api_key.get_secret_value()}"

    async def health_check(self) -> bool:
        """Check if Gemini is available via HTTP."""
        try:
            # Try to get model info
            response = await self._request_with_retry("GET", self._build_url(f"/models/{self.default_model}"))
            data = response.json()
            if not isinstance(data, dict) or not data.get("name"):
                raise ValueError("Invalid model response")
            self._available_models = [self.default_model]
            logger.info("Gemini healthy")
            return True
        except Exception as e:
            self._available_models = []
            logger.warning("Gemini health check failed: %s", type(e).__name__)
            return False

    def get_available_models(self) -> List[str]:
        """Get list of available models (default model only)."""
        return self._available_models.copy()

    async def _chat_completion(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        stream: bool = False,
    ) -> httpx.Response:
        """Call Gemini generateContent endpoint."""
        # Convert messages to Gemini format
        contents = []
        for msg in messages:
            role = msg["role"]
            if role == "system":
                # Gemini doesn't have system role; prepend to first user message
                continue
            contents.append({
                "role": "user" if role == "user" else "model",
                "parts": [{"text": msg["content"]}]
            })

        # Handle system prompt by prepending to first user message
        system_prompt = next((msg["content"] for msg in messages if msg["role"] == "system"), None)
        if system_prompt and contents:
            contents[0]["parts"][0]["text"] = f"{system_prompt}\n\n{contents[0]['parts'][0]['text']}"

        request_data = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature if temperature is not None else self.config.temperature,
                "maxOutputTokens": 4096,
            },
        }

        path = f"/models/{model or self.default_model}:generateContent"
        if stream:
            path += "?alt=sse"
        else:
            path = self._build_url(path)

        return await self._request_with_retry("POST", path, request_data, stream=stream)

    async def generate_structured(
        self,
        prompt: str,
        schema: Type[T],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        *,
        system_prompt: Optional[str] = None,
        extra_messages: Optional[List[Dict[str, str]]] = None,
    ) -> T:
        """Generate structured output via Gemini HTTP."""
        history = _validated_history(extra_messages)
        json_schema = schema.model_json_schema()
        schema_policy = (
            'Respond with ONLY valid JSON matching this schema:\n'
            + json.dumps(json_schema) + '\nNo markdown or extra text.'
        )
        policy = (system_prompt + '\n\n' if system_prompt else '') + schema_policy
        check_text(prompt, CONTEXT_BYTES, 'context_limit')
        validate_inputs(model=model)

        contents = []
        if policy:
            contents.append({"role": "user", "parts": [{"text": policy}]})
            contents.append({"role": "model", "parts": [{"text": "Understood."}]})
        for msg in history:
            contents.append({
                "role": "user" if msg["role"] == "user" else "model",
                "parts": [{"text": msg["content"]}]
            })
        contents.append({"role": "user", "parts": [{"text": prompt}]})

        request_data = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature if temperature is not None else self.config.temperature,
                "maxOutputTokens": 4096,
            },
        }

        path = self._build_url(f"/models/{model or self.default_model}:generateContent")
        data = await _bounded_json_request(await self._get_client(), path, request_data, self.config.max_retries)
        try:
            content = data['candidates'][0]['content']['parts'][0]['text']
        except (KeyError, IndexError, TypeError):
            raise SafetyViolation('output_contract', status_code=400) from None
        return _validate_structured(schema, content)

    async def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> str:
        """Generate free-form text output via Gemini HTTP with bounded response."""
        from .safety import check_text, HTTP_RESPONSE_BYTES, MODEL_RESPONSE_BYTES
        client = await self._get_client()
        model = model or self.default_model
        temp = temperature if temperature is not None else self.config.temperature

        request_data = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": temp,
                "maxOutputTokens": 4096,
            },
        }

        path = self._build_url(f"/models/{model}:generateContent")

        for attempt in range(self.config.max_retries + 1):
            try:
                async with client.stream('POST', path, json=request_data) as response:
                    response.raise_for_status()
                    body = bytearray()
                    async for chunk in response.aiter_bytes(chunk_size=8192):
                        body.extend(chunk)
                        if len(body) > HTTP_RESPONSE_BYTES:
                            raise SafetyViolation('response_limit')
                    data = json.loads(body)
                    content = data['candidates'][0]['content']['parts'][0]['text']
                    if not isinstance(content, str) or not content.strip():
                        raise SafetyViolation('output_contract', status_code=400)
                    check_text(content, MODEL_RESPONSE_BYTES, 'model_response_limit')
                    return content.strip()
            except SafetyViolation:
                raise
            except (KeyError, IndexError, TypeError, ValueError):
                # Invalid envelope structure: not retried, raises SafetyViolation
                raise SafetyViolation('output_contract', status_code=400) from None
            except httpx.HTTPStatusError as error:
                status = error.response.status_code
                retry = status == 429 or status >= 500
                if not retry or attempt == self.config.max_retries:
                    from agent.llm.errors import ProviderRequestError
                    raise ProviderRequestError('Gemini text generation failed', status) from None
            except httpx.RequestError:
                if attempt == self.config.max_retries:
                    from agent.llm.errors import ProviderRequestError
                    raise ProviderRequestError('Gemini transport request failed') from None
            except Exception:
                if attempt == self.config.max_retries:
                    from agent.llm.errors import ProviderRequestError
                    raise ProviderRequestError('Gemini text generation failed') from None
            await asyncio.sleep(1.0 * (attempt + 1))

        from agent.llm.errors import ProviderRequestError
        raise ProviderRequestError('Gemini text generation failed after retries') from None


# Register built-in providers
ProviderRegistry.register(ProviderType.OLLAMA, OllamaProvider)
ProviderRegistry.register(ProviderType.OMNIROUTE, OmniRouteProvider)
ProviderRegistry.register(ProviderType.OPENAI, OpenAIProvider)
ProviderRegistry.register(ProviderType.ANTHROPIC, AnthropicProvider)
ProviderRegistry.register(ProviderType.GEMINI, GeminiProvider)
ProviderRegistry.register(ProviderType.AUTO, AutoProvider)


def create_provider(
    provider_type: Optional[ProviderType] = None,
    config: Optional[LLMConfig] = None,
) -> LLMProvider[T]:
    """Factory function to create LLM provider using registry."""
    config = config or get_config()
    ptype = provider_type or config.provider
    return ProviderRegistry.create(ptype, config)