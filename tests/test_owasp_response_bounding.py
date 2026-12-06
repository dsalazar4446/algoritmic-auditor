"""Tests for OWASP response bounding: HTTP body 512 KiB, model content 128 KiB."""

import json
import httpx
import pytest
from agent.llm.config import LLMConfig
from agent.llm.providers import OllamaProvider
from agent.llm.safety import SafetyViolation, HTTP_RESPONSE_BYTES, MODEL_RESPONSE_BYTES


class Chunks(httpx.AsyncByteStream):
    """Helper to stream response in chunks."""
    def __init__(self, payload: bytes):
        self.payload = payload
        self.closed = False
        self.reads = 0

    async def __aiter__(self):
        for i in range(0, len(self.payload), 4096):
            self.reads += 1
            yield self.payload[i:i+4096]

    async def aclose(self):
        self.closed = True


@pytest.mark.asyncio
async def test_ollama_generate_enforces_http_response_limit():
    """OllamaProvider.generate should enforce 512 KiB HTTP response body limit."""
    # Create a response that exceeds HTTP_RESPONSE_BYTES
    large_response = "x" * (HTTP_RESPONSE_BYTES + 1000)
    envelope = {"response": large_response}
    payload = json.dumps(envelope).encode()

    def handler(request):
        return httpx.Response(200, stream=Chunks(payload))

    config = LLMConfig(provider="ollama", max_retries=0)
    provider = OllamaProvider(config, transport=httpx.MockTransport(handler))

    try:
        with pytest.raises(SafetyViolation) as exc_info:
            await provider.generate("test prompt")
        assert exc_info.value.reason == "response_limit"
    finally:
        await provider.close()


@pytest.mark.asyncio
async def test_ollama_generate_enforces_model_content_limit():
    """OllamaProvider.generate should enforce 128 KiB model content limit."""
    # Response body is within HTTP limit but content exceeds MODEL_RESPONSE_BYTES
    large_content = "x" * (MODEL_RESPONSE_BYTES + 1000)
    envelope = {"response": large_content}
    payload = json.dumps(envelope).encode()

    def handler(request):
        return httpx.Response(200, stream=Chunks(payload))

    config = LLMConfig(provider="ollama", max_retries=0)
    provider = OllamaProvider(config, transport=httpx.MockTransport(handler))

    try:
        with pytest.raises(SafetyViolation) as exc_info:
            await provider.generate("test prompt")
        assert exc_info.value.reason == "model_response_limit"
    finally:
        await provider.close()


@pytest.mark.asyncio
async def test_ollama_generate_accepts_within_limits():
    """OllamaProvider.generate should accept responses within both limits."""
    content = "Valid response within limits"
    envelope = {"response": content}
    payload = json.dumps(envelope).encode()

    def handler(request):
        return httpx.Response(200, stream=Chunks(payload))

    config = LLMConfig(provider="ollama", max_retries=0)
    provider = OllamaProvider(config, transport=httpx.MockTransport(handler))

    try:
        result = await provider.generate("test prompt")
        assert result == content
    finally:
        await provider.close()


@pytest.mark.asyncio
async def test_ollama_generate_structured_enforces_limits():
    """OllamaProvider.generate_structured should enforce response bounds."""
    from pydantic import BaseModel, Field

    class TestSchema(BaseModel):
        name: str = Field(description="Name field")
        value: int = Field(description="Value field")

    # Create response with content exceeding MODEL_RESPONSE_BYTES
    large_content = "x" * (MODEL_RESPONSE_BYTES + 1000)
    envelope = {"response": large_content}
    payload = json.dumps(envelope).encode()

    def handler(request):
        return httpx.Response(200, stream=Chunks(payload))

    config = LLMConfig(provider="ollama", max_retries=0)
    provider = OllamaProvider(config, transport=httpx.MockTransport(handler))

    try:
        with pytest.raises(SafetyViolation) as exc_info:
            await provider.generate_structured("test prompt", TestSchema)
        assert exc_info.value.reason == "model_response_limit"
    finally:
        await provider.close()


@pytest.mark.asyncio
async def test_ollama_generate_no_content_length():
    """OllamaProvider.generate should enforce limits even without Content-Length header."""
    # Large response, no Content-Length provided in mock
    large_response = "x" * (HTTP_RESPONSE_BYTES + 1000)
    envelope = {"response": large_response}
    payload = json.dumps(envelope).encode()

    def handler(request):
        # Return response without Content-Length
        return httpx.Response(200, content=payload)

    config = LLMConfig(provider="ollama", max_retries=0)
    provider = OllamaProvider(config, transport=httpx.MockTransport(handler))

    try:
        with pytest.raises(SafetyViolation) as exc_info:
            await provider.generate("test prompt")
        assert exc_info.value.reason == "response_limit"
    finally:
        await provider.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])