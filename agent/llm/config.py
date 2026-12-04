"""LLM Configuration for Hybrid AI-Enhanced Auditor.

Provides configuration management for LLM providers (Ollama, OmniRoute)
with environment variable loading and sensible defaults.
"""

import os
from enum import Enum
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator


class ProviderType(str, Enum):
    """Supported LLM provider types."""
    OLLAMA = "ollama"
    OMNIROUTE = "omniroute"
    AUTO = "auto"


class LLMConfig(BaseModel):
    """Configuration for LLM provider and model settings.

    Supports environment variable overrides:
    - OLLAMA_BASE_URL: Base URL for Ollama API (default: http://localhost:11434)
    - DEFAULT_LLM_MODEL: Default model name (default: qwen2.5-coder:14b)
    - OMNIROUTE_ENABLED: Enable OmniRoute (default: true)
    - LLM_TIMEOUT_SECONDS: Request timeout (default: 120)
    - LLM_TEMPERATURE: Sampling temperature (default: 0.1)
    - LLM_MAX_RETRIES: Max retry attempts (default: 3)
    """

    provider: ProviderType = Field(
        default=ProviderType.AUTO,
        description="LLM provider to use: ollama, omniroute, or auto"
    )
    ollama_base_url: str = Field(
        default="http://localhost:11434",
        description="Base URL for Ollama API"
    )
    default_model: str = Field(
        default="qwen2.5-coder:14b",
        description="Default model name for Ollama"
    )
    timeout_seconds: int = Field(
        default=120,
        ge=1,
        le=600,
        description="Request timeout in seconds"
    )
    max_retries: int = Field(
        default=3,
        ge=0,
        le=10,
        description="Maximum retry attempts for failed requests"
    )
    temperature: float = Field(
        default=0.1,
        ge=0.0,
        le=2.0,
        description="Sampling temperature (low for structured output)"
    )
    enable_fallback: bool = Field(
        default=True,
        description="Enable deterministic fallback when LLM unavailable"
    )

    # Optional model override for specific tasks
    problem_engine_model: Optional[str] = Field(
        default=None,
        description="Model override for Problem Statement Engine"
    )
    hybrid_generator_model: Optional[str] = Field(
        default=None,
        description="Model override for Hybrid Hypothesis Generator"
    )
    root_cause_model: Optional[str] = Field(
        default=None,
        description="Model override for Root Cause Analyzer"
    )

    @model_validator(mode="before")
    @classmethod
    def _load_from_env(cls, data: dict) -> dict:
        """Load all fields from environment variables if not explicitly provided."""
        # Only load from env if the field is not in the input data
        if "ollama_base_url" not in data or data["ollama_base_url"] is None or data["ollama_base_url"] == "":
            data["ollama_base_url"] = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

        if "default_model" not in data or data["default_model"] is None or data["default_model"] == "":
            data["default_model"] = os.getenv("DEFAULT_LLM_MODEL", "qwen2.5-coder:14b")

        if "timeout_seconds" not in data or data["timeout_seconds"] is None:
            data["timeout_seconds"] = int(os.getenv("LLM_TIMEOUT_SECONDS", "120"))

        if "max_retries" not in data or data["max_retries"] is None:
            data["max_retries"] = int(os.getenv("LLM_MAX_RETRIES", "3"))

        if "temperature" not in data or data["temperature"] is None:
            data["temperature"] = float(os.getenv("LLM_TEMPERATURE", "0.1"))

        if "enable_fallback" not in data or data["enable_fallback"] is None:
            data["enable_fallback"] = os.getenv("LLM_ENABLE_FALLBACK", "true").lower() == "true"

        return data

    @classmethod
    def from_env(cls, env_path: Optional[Path] = None) -> "LLMConfig":
        """Create config from environment variables, optionally loading .env file."""
        if env_path and env_path.exists():
            # Load .env file if it exists
            with open(env_path) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        key, value = line.split("=", 1)
                        os.environ.setdefault(key.strip(), value.strip())

        return cls()

    def get_model_for_task(self, task: str) -> str:
        """Get the model to use for a specific task."""
        task_models = {
            "problem_engine": self.problem_engine_model,
            "hybrid_generator": self.hybrid_generator_model,
            "root_cause": self.root_cause_model,
        }
        return task_models.get(task, self.default_model) or self.default_model


# Global config instance (loaded lazily)
_config: Optional[LLMConfig] = None


def get_config() -> LLMConfig:
    """Get the global LLM configuration, loading from env if needed."""
    global _config
    if _config is None:
        _config = LLMConfig.from_env()
    return _config


def set_config(config: LLMConfig) -> None:
    """Set the global LLM configuration (for testing)."""
    global _config
    _config = config