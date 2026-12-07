"""LLM Configuration for Hybrid AI-Enhanced Auditor.

Provides configuration management for LLM providers (Ollama, OmniRoute)
with environment variable loading and sensible defaults.
"""

import os
from enum import Enum
from pathlib import Path
from typing import Literal, Optional

from dotenv import dotenv_values
from pydantic import BaseModel, Field, SecretStr, model_validator

ENV_FILE = Path(__file__).resolve().parents[2] / '.env'


class ProviderType(str, Enum):
    """Supported LLM provider types."""
    OLLAMA = "ollama"
    OMNIROUTE = "omniroute"
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GEMINI = "gemini"
    AUTO = "auto"


class LLMConfig(BaseModel):
    """Configuration for LLM provider and model settings.

    Supports environment variable overrides:
    - OLLAMA_BASE_URL: Base URL for Ollama API (default: http://localhost:11434)
    - DEFAULT_LLM_MODEL: Default model name (default: qwen2.5-coder:14b)
    - OMNIROUTE_BASE_URL: Base URL for OmniRoute API (default: http://localhost:20128)
    - OMNIROUTE_API_KEY: API key for OmniRoute (default: '')
    - OMNIROUTE_MODEL: Model/combo to use with OmniRoute (default: '')
    - LLM_TIMEOUT_SECONDS: Request timeout (default: 120)
    - LLM_TEMPERATURE: Sampling temperature (default: 0.1)
    - LLM_MAX_RETRIES: Max retry attempts (default: 3)
    - LLM_ENABLE_FALLBACK: Enable deterministic fallback when LLM unavailable (default: true)
    """

    provider: ProviderType = Field(
        default=ProviderType.AUTO,
        description="LLM provider to use: ollama, omniroute, or auto"
    )
    omniroute_base_url: str = 'http://localhost:20128'
    omniroute_api_key: SecretStr = Field(default=SecretStr(''), exclude=True, repr=False)
    omniroute_model: str = ''

    openai_base_url: str = 'https://api.openai.com/v1'
    openai_api_key: SecretStr = Field(default=SecretStr(''), exclude=True, repr=False)
    openai_model: str = 'gpt-4o'

    anthropic_base_url: str = 'https://api.anthropic.com'
    anthropic_api_key: SecretStr = Field(default=SecretStr(''), exclude=True, repr=False)
    anthropic_model: str = 'claude-3-5-sonnet-20241022'

    gemini_base_url: str = 'https://generativelanguage.googleapis.com/v1beta'
    gemini_api_key: SecretStr = Field(default=SecretStr(''), exclude=True, repr=False)
    gemini_model: str = 'gemini-1.5-pro'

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

    audit_report_model: Optional[str] = None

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
        """Load all fields from environment variables if not explicitly provided.

        Single source of truth for env loading - process env takes precedence over .env file.
        """
        data = dict(data)
        local = dotenv_values(ENV_FILE, interpolate=False) if ENV_FILE.is_file() else {}

        env_map = {
            'omniroute_base_url': 'OMNIROUTE_BASE_URL',
            'omniroute_api_key': 'OMNIROUTE_API_KEY',
            'omniroute_model': 'OMNIROUTE_MODEL',
            'openai_base_url': 'OPENAI_BASE_URL',
            'openai_api_key': 'OPENAI_API_KEY',
            'openai_model': 'OPENAI_MODEL',
            'anthropic_base_url': 'ANTHROPIC_BASE_URL',
            'anthropic_api_key': 'ANTHROPIC_API_KEY',
            'anthropic_model': 'ANTHROPIC_MODEL',
            'gemini_base_url': 'GEMINI_BASE_URL',
            'gemini_api_key': 'GEMINI_API_KEY',
            'gemini_model': 'GEMINI_MODEL',
            'ollama_base_url': 'OLLAMA_BASE_URL',
            'default_model': 'DEFAULT_LLM_MODEL',
            'timeout_seconds': 'LLM_TIMEOUT_SECONDS',
            'max_retries': 'LLM_MAX_RETRIES',
            'temperature': 'LLM_TEMPERATURE',
            'enable_fallback': 'LLM_ENABLE_FALLBACK',
        }

        for field, variable in env_map.items():
            if field not in data or data[field] is None:
                # Check process env first, then .env file
                value = os.environ.get(variable)
                if value is None:
                    value = local.get(variable)  # Use .get() to avoid KeyError
                if value is not None:
                    data[field] = value

        # Handle special type conversions for fields that may have been set from env
        if "timeout_seconds" in data and data["timeout_seconds"] is not None:
            data["timeout_seconds"] = int(data["timeout_seconds"])
        if "max_retries" in data and data["max_retries"] is not None:
            data["max_retries"] = int(data["max_retries"])
        if "temperature" in data and data["temperature"] is not None:
            data["temperature"] = float(data["temperature"])
        if "enable_fallback" in data and data["enable_fallback"] is not None:
            if isinstance(data["enable_fallback"], str):
                data["enable_fallback"] = data["enable_fallback"].lower() == "true"

        # Wrap omniroute_api_key in SecretStr if it's a plain string
        if "omniroute_api_key" in data and data["omniroute_api_key"] is not None:
            if not isinstance(data["omniroute_api_key"], SecretStr):
                data["omniroute_api_key"] = SecretStr(data["omniroute_api_key"])

        return data

    @classmethod
    def from_env(cls, env_path: Optional[Path] = None) -> "LLMConfig":
        """Create config from environment variables, optionally loading .env file.

        Uses the same env loading logic as _load_from_env for consistency.
        """
        if env_path and env_path.exists():
            values = dotenv_values(env_path, interpolate=False)
            # Build config from both process env and .env file
            fields = {
                'OMNIROUTE_BASE_URL': 'omniroute_base_url',
                'OMNIROUTE_API_KEY': 'omniroute_api_key',
                'OMNIROUTE_MODEL': 'omniroute_model',
                'OLLAMA_BASE_URL': 'ollama_base_url',
                'DEFAULT_LLM_MODEL': 'default_model',
                'LLM_TIMEOUT_SECONDS': 'timeout_seconds',
                'LLM_MAX_RETRIES': 'max_retries',
                'LLM_TEMPERATURE': 'temperature',
                'LLM_ENABLE_FALLBACK': 'enable_fallback',
            }
            init_data = {}
            for key, field in fields.items():
                # Process env takes precedence over .env file
                value = os.environ.get(key)
                if value is None:
                    value = values.get(key)  # Use .get() to avoid KeyError
                if value is not None:
                    init_data[field] = value

            # Handle type conversions and SecretStr wrapping
            if "timeout_seconds" in init_data:
                init_data["timeout_seconds"] = int(init_data["timeout_seconds"])
            if "max_retries" in init_data:
                init_data["max_retries"] = int(init_data["max_retries"])
            if "temperature" in init_data:
                init_data["temperature"] = float(init_data["temperature"])
            if "enable_fallback" in init_data:
                if isinstance(init_data["enable_fallback"], str):
                    init_data["enable_fallback"] = init_data["enable_fallback"].lower() == "true"
            if "omniroute_api_key" in init_data:
                if not isinstance(init_data["omniroute_api_key"], SecretStr):
                    init_data["omniroute_api_key"] = SecretStr(init_data["omniroute_api_key"])

            return cls(**init_data)
        return cls()

    def get_task_model_override(self, task: str) -> Optional[str]:
        """Leave provider defaults unresolved until automatic selection finishes."""
        return {
            'problem_engine': self.problem_engine_model,
            'hybrid_generator': self.hybrid_generator_model,
            'root_cause': self.root_cause_model,
            'audit_report': self.audit_report_model,
        }.get(task) or None

    def get_model_for_task(self, task: str) -> str:
        """Get the model to use for a specific task."""
        task_models = {
            "problem_engine": self.problem_engine_model,
            "hybrid_generator": self.hybrid_generator_model,
            "root_cause": self.root_cause_model,
            "audit_report": self.audit_report_model,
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