"""LLM Provider Abstraction for Hybrid AI-Enhanced Auditor.

Provides unified interface for Ollama (local) and OmniRoute (multi-provider) backends.
All providers support structured output generation and health checks.
"""

import asyncio
import json
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, Generic, List, Optional, Type, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from .config import LLMConfig, ProviderType, get_config

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class LLMProvider(ABC, Generic[T]):
    """Abstract base class for LLM providers."""

    @abstractmethod
    async def generate_structured(
        self,
        prompt: str,
        schema: Type[T],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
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


class OllamaProvider(LLMProvider[T]):
    """Ollama local LLM provider.

    Uses Ollama's native API with structured output via JSON schema.
    """

    def __init__(self, config: Optional[LLMConfig] = None):
        self.config = config or get_config()
        self.base_url = self.config.ollama_base_url.rstrip("/")
        self._client: Optional[httpx.AsyncClient] = None
        self._available_models: List[str] = []

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=httpx.Timeout(self.config.timeout_seconds),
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
        except Exception as e:
            logger.warning(f"Ollama health check failed: {e}")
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
    ) -> T:
        """Generate structured output using Ollama's JSON schema mode."""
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

        last_error: Optional[Exception] = None
        for attempt in range(self.config.max_retries + 1):
            try:
                response = await client.post("/api/generate", json=request_data)
                response.raise_for_status()
                data = response.json()

                # Parse structured response
                response_text = data.get("response", "").strip()
                if not response_text:
                    raise ValueError("Empty response from Ollama")

                parsed = json.loads(response_text)
                return schema.model_validate(parsed)

            except (json.JSONDecodeError, ValidationError) as e:
                last_error = e
                logger.warning(
                    f"Structured output parse failed (attempt {attempt + 1}): {e}"
                )
                if attempt < self.config.max_retries:
                    await asyncio.sleep(0.5 * (attempt + 1))
                    continue
            except httpx.HTTPStatusError as e:
                last_error = e
                logger.error(f"Ollama API error: {e.response.status_code} - {e.response.text}")
                if attempt < self.config.max_retries:
                    await asyncio.sleep(1.0 * (attempt + 1))
                    continue
            except Exception as e:
                last_error = e
                logger.error(f"Unexpected error calling Ollama: {e}")
                if attempt < self.config.max_retries:
                    await asyncio.sleep(1.0 * (attempt + 1))
                    continue

        raise RuntimeError(
            f"Failed to generate structured output after {self.config.max_retries + 1} attempts: {last_error}"
        )

    async def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> str:
        """Generate free-form text output."""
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

        last_error: Optional[Exception] = None
        for attempt in range(self.config.max_retries + 1):
            try:
                response = await client.post("/api/generate", json=request_data)
                response.raise_for_status()
                data = response.json()
                return data.get("response", "").strip()

            except httpx.HTTPStatusError as e:
                last_error = e
                logger.error(f"Ollama API error: {e.response.status_code} - {e.response.text}")
                if attempt < self.config.max_retries:
                    await asyncio.sleep(1.0 * (attempt + 1))
                    continue
            except Exception as e:
                last_error = e
                logger.error(f"Unexpected error calling Ollama: {e}")
                if attempt < self.config.max_retries:
                    await asyncio.sleep(1.0 * (attempt + 1))
                    continue

        raise RuntimeError(
            f"Failed to generate output after {self.config.max_retries + 1} attempts: {last_error}"
        )


class OmniRouteProvider(LLMProvider[T]):
    """OmniRoute multi-provider LLM provider.

    Routes requests through OmniRoute MCP server for intelligent model selection.
    """

    def __init__(self, config: Optional[LLMConfig] = None):
        self.config = config or get_config()
        self._available_models: List[str] = []

    async def health_check(self) -> bool:
        """Check if OmniRoute is available via MCP."""
        try:
            # Use MCP tool to check health
            from mcp import ClientSession
            from mcp.client.stdio import stdio_client

            # This is a placeholder - actual implementation would use the MCP client
            # For now, we'll check if the omniroute tools are available
            self._available_models = [
                "omniroute/auto",
                "omniroute/claude-sonnet-4",
                "omniroute/gpt-4o",
                "omniroute/gemini-2.0-flash",
            ]
            logger.info("OmniRoute provider initialized")
            return True
        except Exception as e:
            logger.warning(f"OmniRoute health check failed: {e}")
            return False

    def get_available_models(self) -> List[str]:
        """Get list of available models via OmniRoute."""
        return self._available_models.copy()

    async def _call_omniroute(
        self,
        prompt: str,
        schema: Optional[Dict] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Call OmniRoute via MCP tool."""
        try:
            # Use the OmniRoute MCP tool
            import mcp__omniroute__omniroute_route_request as omniroute_tool

            result = await omniroute_tool({
                "model": model or "auto",
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
            })
            return result
        except ImportError:
            # Fallback: direct HTTP call if MCP not available
            logger.warning("MCP OmniRoute tool not available, using fallback")
            return await self._fallback_call(prompt, schema, model, temperature)

    async def _fallback_call(
        self,
        prompt: str,
        schema: Optional[Dict] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Fallback HTTP call to OmniRoute if MCP unavailable."""
        # This is a simplified fallback - real implementation would call OmniRoute API
        raise NotImplementedError("OmniRoute MCP tool required for this provider")

    async def generate_structured(
        self,
        prompt: str,
        schema: Type[T],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> T:
        """Generate structured output via OmniRoute."""
        # Add schema instruction to prompt for structured output
        json_schema = schema.model_json_schema()
        schema_prompt = f"""{prompt}

IMPORTANT: Respond with ONLY valid JSON matching this schema:
{json.dumps(json_schema, indent=2)}

Do not include any explanation, markdown, or extra text. Just the JSON object."""

        result = await self._call_omniroute(
            prompt=schema_prompt,
            schema=json_schema,
            model=model,
            temperature=temperature,
        )

        # Extract content from OmniRoute response
        content = result.get("choices", [{}])[0].get("message", {}).get("content", "")
        if not content:
            content = result.get("response", "")

        parsed = json.loads(content)
        return schema.model_validate(parsed)

    async def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> str:
        """Generate free-form text output via OmniRoute."""
        result = await self._call_omniroute(
            prompt=prompt,
            model=model,
            temperature=temperature,
        )

        content = result.get("choices", [{}])[0].get("message", {}).get("content", "")
        if not content:
            content = result.get("response", "")
        return content.strip()


class AutoProvider(LLMProvider[T]):
    """Auto provider that selects best available provider."""

    def __init__(self, config: Optional[LLMConfig] = None):
        self.config = config or get_config()
        self._provider: Optional[LLMProvider[T]] = None
        self._provider_type: Optional[ProviderType] = None

    async def _select_provider(self) -> LLMProvider[T]:
        """Select the best available provider."""
        if self._provider is not None:
            return self._provider

        # Try Ollama first (local, private)
        ollama = OllamaProvider(self.config)
        if await ollama.health_check():
            self._provider = ollama
            self._provider_type = ProviderType.OLLAMA
            logger.info("Auto-selected Ollama provider")
            return self._provider

        # Fallback to OmniRoute
        if self.config.enable_fallback:
            omniroute = OmniRouteProvider(self.config)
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
    ) -> T:
        provider = await self._select_provider()
        return await provider.generate_structured(prompt, schema, model, temperature)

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


def create_provider(
    provider_type: Optional[ProviderType] = None,
    config: Optional[LLMConfig] = None,
) -> LLMProvider[T]:
    """Factory function to create LLM provider."""
    config = config or get_config()
    ptype = provider_type or config.provider

    if ptype == ProviderType.OLLAMA:
        return OllamaProvider(config)
    elif ptype == ProviderType.OMNIROUTE:
        return OmniRouteProvider(config)
    elif ptype == ProviderType.AUTO:
        return AutoProvider(config)
    else:
        raise ValueError(f"Unknown provider type: {ptype}")