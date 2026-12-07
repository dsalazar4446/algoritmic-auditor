"""LLM module for Hybrid AI-Enhanced Algorithmic Auditor.

This module provides:
- Configuration management for LLM providers
- Provider abstraction (Ollama, OmniRoute, Auto)
- Problem Statement Engine (NL -> FormalSpec)
- Hybrid Hypothesis Generator (augments deterministic generator)
- Root Cause Analyzer (explains findings + suggests fixes)
- System prompts and few-shot examples
"""

from .config import LLMConfig, ProviderType, get_config, set_config
from .providers import (
    LLMProvider,
    OllamaProvider,
    OmniRouteProvider,
    AutoProvider,
    create_provider,
)

__all__ = [
    "LLMConfig",
    "ProviderType",
    "get_config",
    "set_config",
    "LLMProvider",
    "OllamaProvider",
    "OmniRouteProvider",
    "AutoProvider",
    "create_provider",
]