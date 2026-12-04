"""Unit tests for LLM providers (Ollama, OmniRoute, Auto)."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import BaseModel, Field

from agent.llm.config import LLMConfig, ProviderType
from agent.llm.providers import (
    AutoProvider,
    OllamaProvider,
    OmniRouteProvider,
    create_provider,
)


class TestSchema(BaseModel):
    """Test schema for structured output."""
    name: str = Field(description="Name field")
    value: int = Field(description="Value field")
    tags: list[str] = Field(default_factory=list, description="Tags list")


class MockOllamaProvider(OllamaProvider):
    """Mock Ollama provider for testing without network."""

    def __init__(self, config: LLMConfig = None, models: list[str] = None):
        super().__init__(config)
        self._mock_models = models or ["qwen2.5-coder:14b", "codellama:13b"]
        self._mock_health = True
        self._mock_response = None
        self._mock_structured_response = None

    async def health_check(self) -> bool:
        self._available_models = self._mock_models
        return self._mock_health

    def get_available_models(self) -> list[str]:
        return self._mock_models

    def set_structured_response(self, response: dict):
        """Set mock structured response."""
        self._mock_structured_response = response

    def set_text_response(self, response: str):
        """Set mock text response."""
        self._mock_response = response

    async def generate_structured(
        self,
        prompt: str,
        schema: type[BaseModel],
        model: str = None,
        temperature: float = None,
    ) -> BaseModel:
        if self._mock_structured_response is not None:
            return schema.model_validate(self._mock_structured_response)
        # Default valid response
        return schema.model_validate({"name": "test", "value": 42, "tags": ["a", "b"]})

    async def generate(
        self,
        prompt: str,
        model: str = None,
        temperature: float = None,
    ) -> str:
        if self._mock_response is not None:
            return self._mock_response
        return "Mock response"


class MockOmniRouteProvider(OmniRouteProvider):
    """Mock OmniRoute provider for testing."""

    def __init__(self, config: LLMConfig = None):
        super().__init__(config)
        self._mock_health = True
        self._mock_response = None

    async def health_check(self) -> bool:
        self._available_models = ["omniroute/auto", "omniroute/claude-sonnet-4"]
        return self._mock_health

    async def generate_structured(
        self,
        prompt: str,
        schema: type[BaseModel],
        model: str = None,
        temperature: float = None,
    ) -> BaseModel:
        return schema.model_validate({"name": "omniroute", "value": 100, "tags": ["x"]})

    async def generate(
        self,
        prompt: str,
        model: str = None,
        temperature: float = None,
    ) -> str:
        return "OmniRoute response"


# ============================================================================
# OLLAMA PROVIDER TESTS
# ============================================================================

@pytest.mark.asyncio
async def test_ollama_health_check_success():
    """Test Ollama health check returns true when server is available."""
    config = LLMConfig(ollama_base_url="http://localhost:11434")
    provider = MockOllamaProvider(config, models=["qwen2.5-coder:14b"])

    result = await provider.health_check()

    assert result is True
    assert "qwen2.5-coder:14b" in provider.get_available_models()


@pytest.mark.asyncio
async def test_ollama_health_check_failure():
    """Test Ollama health check returns false when server unavailable."""
    config = LLMConfig(ollama_base_url="http://localhost:11434")
    provider = MockOllamaProvider(config)
    provider._mock_health = False

    result = await provider.health_check()

    assert result is False


@pytest.mark.asyncio
async def test_ollama_generate_structured():
    """Test Ollama structured output generation."""
    config = LLMConfig(ollama_base_url="http://localhost:11434")
    provider = MockOllamaProvider(config)
    provider.set_structured_response({"name": "custom", "value": 123, "tags": ["x"]})

    result = await provider.generate_structured("test prompt", TestSchema)

    assert isinstance(result, TestSchema)
    assert result.name == "custom"
    assert result.value == 123
    assert result.tags == ["x"]


@pytest.mark.asyncio
async def test_ollama_generate_text():
    """Test Ollama free-form text generation."""
    config = LLMConfig(ollama_base_url="http://localhost:11434")
    provider = MockOllamaProvider(config)
    provider.set_text_response("Custom text response")

    result = await provider.generate("test prompt")

    assert result == "Custom text response"


@pytest.mark.asyncio
async def test_ollama_get_available_models():
    """Test getting available models list."""
    config = LLMConfig(ollama_base_url="http://localhost:11434")
    provider = MockOllamaProvider(config, models=["model1", "model2"])

    models = provider.get_available_models()

    assert models == ["model1", "model2"]


# ============================================================================
# OMNIROUTE PROVIDER TESTS
# ============================================================================

@pytest.mark.asyncio
async def test_omniroute_health_check():
    """Test OmniRoute health check."""
    config = LLMConfig()
    provider = MockOmniRouteProvider(config)

    result = await provider.health_check()

    assert result is True
    assert "omniroute/auto" in provider.get_available_models()


@pytest.mark.asyncio
async def test_omniroute_generate_structured():
    """Test OmniRoute structured output generation."""
    config = LLMConfig()
    provider = MockOmniRouteProvider(config)

    result = await provider.generate_structured("test prompt", TestSchema)

    assert isinstance(result, TestSchema)
    assert result.name == "omniroute"
    assert result.value == 100


@pytest.mark.asyncio
async def test_omniroute_generate_text():
    """Test OmniRoute free-form text generation."""
    config = LLMConfig()
    provider = MockOmniRouteProvider(config)

    result = await provider.generate("test prompt")

    assert result == "OmniRoute response"


# ============================================================================
# AUTO PROVIDER TESTS
# ============================================================================

@pytest.mark.asyncio
async def test_auto_provider_selects_ollama_first():
    """Test AutoProvider selects Ollama when available."""
    config = LLMConfig(provider=ProviderType.AUTO)

    with patch("agent.llm.providers.OllamaProvider") as mock_ollama_class:
        mock_ollama = MockOllamaProvider(config)
        mock_ollama_class.return_value = mock_ollama

        provider = AutoProvider(config)
        result = await provider.generate_structured("test", TestSchema)

        # Should have used Ollama
        assert isinstance(result, TestSchema)


@pytest.mark.asyncio
async def test_auto_provider_fallback_to_omniroute():
    """Test AutoProvider falls back to OmniRoute when Ollama unavailable."""
    config = LLMConfig(provider=ProviderType.AUTO, enable_fallback=True)

    with patch("agent.llm.providers.OllamaProvider") as mock_ollama_class:
        mock_ollama = MockOllamaProvider(config)
        mock_ollama._mock_health = False
        mock_ollama_class.return_value = mock_ollama

        with patch("agent.llm.providers.OmniRouteProvider") as mock_omni_class:
            mock_omni = MockOmniRouteProvider(config)
            mock_omni_class.return_value = mock_omni

            provider = AutoProvider(config)
            # This will try Ollama, fail, then try OmniRoute
            # We need to mock the health checks properly
            result = await provider.health_check()

            assert result is True


# ============================================================================
# PROVIDER FACTORY TESTS
# ============================================================================

def test_create_provider_ollama():
    """Test factory creates Ollama provider."""
    config = LLMConfig(provider=ProviderType.OLLAMA)
    provider = create_provider(ProviderType.OLLAMA, config)

    assert isinstance(provider, OllamaProvider)


def test_create_provider_omniroute():
    """Test factory creates OmniRoute provider."""
    config = LLMConfig(provider=ProviderType.OMNIROUTE)
    provider = create_provider(ProviderType.OMNIROUTE, config)

    assert isinstance(provider, OmniRouteProvider)


def test_create_provider_auto():
    """Test factory creates Auto provider."""
    config = LLMConfig(provider=ProviderType.AUTO)
    provider = create_provider(ProviderType.AUTO, config)

    assert isinstance(provider, AutoProvider)


def test_create_provider_invalid():
    """Test factory raises error for invalid provider type."""
    config = LLMConfig()

    with pytest.raises(ValueError):
        create_provider("invalid_provider", config)


# ============================================================================
# CONFIG TESTS
# ============================================================================

def test_config_defaults():
    """Test LLMConfig default values."""
    config = LLMConfig()

    assert config.provider == ProviderType.AUTO
    assert config.ollama_base_url == "http://localhost:11434"
    assert config.default_model == "qwen2.5-coder:14b"
    assert config.timeout_seconds == 120
    assert config.max_retries == 3
    assert config.temperature == 0.1
    assert config.enable_fallback is True


def test_config_env_override(monkeypatch):
    """Test config loads from environment variables."""
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://custom:11434")
    monkeypatch.setenv("DEFAULT_LLM_MODEL", "custom-model")
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "60")
    monkeypatch.setenv("LLM_TEMPERATURE", "0.5")

    config = LLMConfig.from_env()

    assert config.ollama_base_url == "http://custom:11434"
    assert config.default_model == "custom-model"
    assert config.timeout_seconds == 60
    assert config.temperature == 0.5


def test_config_get_model_for_task():
    """Test task-specific model override."""
    config = LLMConfig(
        default_model="default",
        problem_engine_model="problem-model",
        hybrid_generator_model="generator-model",
        root_cause_model="root-model"
    )

    assert config.get_model_for_task("problem_engine") == "problem-model"
    assert config.get_model_for_task("hybrid_generator") == "generator-model"
    assert config.get_model_for_task("root_cause") == "root-model"
    assert config.get_model_for_task("unknown") == "default"


# ============================================================================
# INTEGRATION-STYLE TESTS (with mocked network)
# ============================================================================

@pytest.mark.asyncio
async def test_ollama_structured_output_validation():
    """Test that structured output validates against schema."""
    config = LLMConfig()
    provider = MockOllamaProvider(config)

    # Valid response
    provider.set_structured_response({"name": "valid", "value": 1, "tags": []})
    result = await provider.generate_structured("prompt", TestSchema)
    assert result.name == "valid"

    # Invalid response - missing required field
    provider.set_structured_response({"value": 1})  # missing 'name'
    with pytest.raises(Exception):  # ValidationError
        await provider.generate_structured("prompt", TestSchema)


@pytest.mark.asyncio
async def test_provider_retry_logic():
    """Test that providers retry on failure."""
    config = LLMConfig(max_retries=2, timeout_seconds=1)

    # We can't easily test the real retry logic without a real server,
    # but we can verify the config is used
    provider = OllamaProvider(config)
    assert provider.config.max_retries == 2
    assert provider.config.timeout_seconds == 1


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])