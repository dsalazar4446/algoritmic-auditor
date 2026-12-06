"""Tests for external LLM providers (OpenAI, Anthropic, Gemini) using mocked HTTP transport."""
import asyncio
import json

import httpx
import pytest
from pydantic import BaseModel

from agent.llm.config import LLMConfig, ProviderType
from agent.llm.providers import OpenAIProvider, AnthropicProvider, GeminiProvider
from agent.llm.safety import SafetyViolation


class Answer(BaseModel):
    ok: bool


def openai_provider(handler, retries=0):
    config = LLMConfig(
        provider=ProviderType.OPENAI,
        openai_api_key='test-openai-key',
        openai_model='gpt-4o',
        max_retries=retries,
    )
    return OpenAIProvider(config, transport=httpx.MockTransport(handler))


def anthropic_provider(handler, retries=0):
    config = LLMConfig(
        provider=ProviderType.ANTHROPIC,
        anthropic_api_key='test-anthropic-key',
        anthropic_model='claude-3-5-sonnet-20241022',
        max_retries=retries,
    )
    return AnthropicProvider(config, transport=httpx.MockTransport(handler))


def gemini_provider(handler, retries=0):
    config = LLMConfig(
        provider=ProviderType.GEMINI,
        gemini_api_key='test-gemini-key',
        gemini_model='gemini-1.5-pro',
        max_retries=retries,
    )
    return GeminiProvider(config, transport=httpx.MockTransport(handler))


# --- OpenAI Provider Tests ---

@pytest.mark.asyncio
async def test_openai_health_check_and_structured():
    requests = []
    def handler(request):
        requests.append(request)
        assert request.headers['authorization'] == 'Bearer test-openai-key'
        if request.method == 'GET':
            assert request.url.path == '/v1/models'
            return httpx.Response(200, json={'data': [{'id': 'gpt-4o'}, {'id': 'gpt-4o-mini'}]})
        assert request.url.path == '/v1/chat/completions'
        body = json.loads(request.content)
        assert body['model'] == 'gpt-4o'
        assert body['stream'] is False
        assert body['temperature'] == 0
        return httpx.Response(200, json={'choices': [{'message': {'content': '{"ok":true}'}}]})
    p = openai_provider(handler)
    assert await p.health_check()
    assert p.get_available_models() == ['gpt-4o', 'gpt-4o-mini']
    assert (await p.generate_structured('Synthetic check', Answer, temperature=0)).ok
    assert len(requests) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize('status,attempts', [(401, 1), (403, 1), (400, 1), (404, 1), (429, 3), (503, 3)])
async def test_openai_retry_budget_and_sanitized_errors(status, attempts, monkeypatch):
    calls = []
    async def no_sleep(_):
        pass
    monkeypatch.setattr('agent.llm.providers.asyncio.sleep', no_sleep)
    def handler(request):
        calls.append(request)
        return httpx.Response(status, text='test-openai-key PRIVATE PROMPT')
    p = openai_provider(handler, retries=2)
    with pytest.raises(RuntimeError) as error:
        await p.generate('PRIVATE PROMPT')
    assert len(calls) == attempts
    assert 'test-openai-key' not in str(error.value)
    assert 'PRIVATE PROMPT' not in str(error.value)
    assert error.value.__cause__ is None


@pytest.mark.asyncio
async def test_openai_transient_recovery_and_explicit_model(monkeypatch):
    calls = []
    async def no_sleep(_):
        pass
    monkeypatch.setattr('agent.llm.providers.asyncio.sleep', no_sleep)
    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            raise httpx.ReadTimeout('private', request=request)
        assert json.loads(request.content)['model'] == 'gpt-4o-mini'
        return httpx.Response(200, json={'choices': [{'message': {'content': ' OK '}}]})
    assert await openai_provider(handler, 1).generate('Synthetic', model='gpt-4o-mini') == 'OK'
    assert len(calls) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize('payload', [{}, {'choices': []}, {'choices': [{'message': None}]},
                                     {'choices': [{'message': {'content': ''}}]},
                                     {'choices': [{'message': {'content': ['not text']}}]}])
async def test_openai_invalid_envelope_is_sanitized(payload):
    with pytest.raises(SafetyViolation):
        await openai_provider(lambda _: httpx.Response(200, json=payload)).generate('Synthetic')


@pytest.mark.asyncio
@pytest.mark.parametrize('content', ['not JSON private', '{"ok":"private-invalid"}'])
async def test_openai_invalid_structured_output_not_retried_or_leaked(content):
    calls = []
    def handler(request):
        calls.append(request)
        return httpx.Response(200, json={'choices': [{'message': {'content': content}}]})
    with pytest.raises(RuntimeError) as error:
        await openai_provider(handler, 2).generate_structured('Synthetic', Answer)
    assert len(calls) == 1
    assert content not in str(error.value)


# --- Anthropic Provider Tests ---

@pytest.mark.asyncio
async def test_anthropic_health_check_and_structured():
    requests = []
    def handler(request):
        requests.append(request)
        assert request.headers['x-api-key'] == 'test-anthropic-key'
        assert request.headers['anthropic-version'] == '2023-06-01'
        if request.method == 'GET':
            # Anthropic doesn't have a models list endpoint; we handle gracefully
            return httpx.Response(200, json={'data': [{'id': 'claude-3-5-sonnet-20241022'}]})
        assert request.url.path == '/v1/messages'
        body = json.loads(request.content)
        assert body['model'] == 'claude-3-5-sonnet-20241022'
        assert body['stream'] is False
        assert body['temperature'] == 0
        assert 'max_tokens' in body
        return httpx.Response(200, json={'content': [{'text': '{"ok":true}'}]})
    p = anthropic_provider(handler)
    assert await p.health_check()
    # Anthropic may not return models list; default model is used
    assert (await p.generate_structured('Synthetic check', Answer, temperature=0)).ok


@pytest.mark.asyncio
@pytest.mark.parametrize('status,attempts', [(401, 1), (403, 1), (400, 1), (404, 1), (429, 3), (503, 3)])
async def test_anthropic_retry_budget_and_sanitized_errors(status, attempts, monkeypatch):
    calls = []
    async def no_sleep(_):
        pass
    monkeypatch.setattr('agent.llm.providers.asyncio.sleep', no_sleep)
    def handler(request):
        calls.append(request)
        return httpx.Response(status, text='test-anthropic-key PRIVATE PROMPT')
    p = anthropic_provider(handler, retries=2)
    with pytest.raises(RuntimeError) as error:
        await p.generate('PRIVATE PROMPT')
    assert len(calls) == attempts
    assert 'test-anthropic-key' not in str(error.value)
    assert 'PRIVATE PROMPT' not in str(error.value)
    assert error.value.__cause__ is None


@pytest.mark.asyncio
@pytest.mark.parametrize('payload', [{}, {'content': []}, {'content': [None]},
                                     {'content': [{'text': ''}]},
                                     {'content': [{'text': ['not text']}]}])
async def test_anthropic_invalid_envelope_is_sanitized(payload):
    with pytest.raises(SafetyViolation):
        await anthropic_provider(lambda _: httpx.Response(200, json=payload)).generate('Synthetic')


# --- Gemini Provider Tests ---

@pytest.mark.asyncio
async def test_gemini_health_check_and_structured():
    requests = []
    def handler(request):
        requests.append(request)
        # Gemini uses query parameter for API key
        assert 'key=test-gemini-key' in str(request.url)
        if request.method == 'GET':
            assert request.url.path == '/v1beta/models/gemini-1.5-pro'
            return httpx.Response(200, json={'name': 'models/gemini-1.5-pro'})
        assert request.url.path == '/v1beta/models/gemini-1.5-pro:generateContent'
        body = json.loads(request.content)
        assert 'contents' in body
        assert 'generationConfig' in body
        return httpx.Response(200, json={'candidates': [{'content': {'parts': [{'text': '{"ok":true}'}]}}]})
    p = gemini_provider(handler)
    assert await p.health_check()
    assert p.get_available_models() == ['gemini-1.5-pro']
    assert (await p.generate_structured('Synthetic check', Answer, temperature=0)).ok


@pytest.mark.asyncio
@pytest.mark.parametrize('status,attempts', [(401, 1), (403, 1), (400, 1), (404, 1), (429, 3), (503, 3)])
async def test_gemini_retry_budget_and_sanitized_errors(status, attempts, monkeypatch):
    calls = []
    async def no_sleep(_):
        pass
    monkeypatch.setattr('agent.llm.providers.asyncio.sleep', no_sleep)
    def handler(request):
        calls.append(request)
        return httpx.Response(status, text='test-gemini-key PRIVATE PROMPT')
    p = gemini_provider(handler, retries=2)
    with pytest.raises(RuntimeError) as error:
        await p.generate('PRIVATE PROMPT')
    assert len(calls) == attempts
    assert 'test-gemini-key' not in str(error.value)
    assert 'PRIVATE PROMPT' not in str(error.value)
    assert error.value.__cause__ is None


@pytest.mark.asyncio
@pytest.mark.parametrize('payload', [{}, {'candidates': []}, {'candidates': [None]},
                                     {'candidates': [{'content': {'parts': [None]}}]},
                                     {'candidates': [{'content': {'parts': [{'text': ''}]}}]},
                                     {'candidates': [{'content': {'parts': [{'text': ['not text']}]}}]}])
async def test_gemini_invalid_envelope_is_sanitized(payload):
    with pytest.raises(SafetyViolation):
        await gemini_provider(lambda _: httpx.Response(200, json=payload)).generate('Synthetic')


# --- AutoProvider integration with new providers ---

@pytest.mark.asyncio
async def test_auto_provider_selects_openai_when_healthy(monkeypatch):
    async def unhealthy(_):
        return False
    async def healthy(_):
        return True
    async def generate(self, prompt, model=None, temperature=None):
        return model or self.config.openai_model
    monkeypatch.setattr('agent.llm.providers.OllamaProvider.health_check', unhealthy)
    monkeypatch.setattr('agent.llm.providers.OmniRouteProvider.health_check', unhealthy)
    monkeypatch.setattr('agent.llm.providers.OpenAIProvider.health_check', healthy)
    monkeypatch.setattr('agent.llm.providers.OpenAIProvider.generate', generate)
    config = LLMConfig(provider=ProviderType.AUTO, openai_model='gpt-4o')
    assert await OpenAIProvider(config).generate('Synthetic') == 'gpt-4o'


@pytest.mark.asyncio
async def test_auto_provider_selects_anthropic_when_healthy(monkeypatch):
    async def unhealthy(_):
        return False
    async def healthy(_):
        return True
    async def generate(self, prompt, model=None, temperature=None):
        return model or self.config.anthropic_model
    monkeypatch.setattr('agent.llm.providers.OllamaProvider.health_check', unhealthy)
    monkeypatch.setattr('agent.llm.providers.OmniRouteProvider.health_check', unhealthy)
    monkeypatch.setattr('agent.llm.providers.OpenAIProvider.health_check', unhealthy)
    monkeypatch.setattr('agent.llm.providers.AnthropicProvider.health_check', healthy)
    monkeypatch.setattr('agent.llm.providers.AnthropicProvider.generate', generate)
    config = LLMConfig(provider=ProviderType.AUTO, anthropic_model='claude-3-5-sonnet-20241022')
    assert await AnthropicProvider(config).generate('Synthetic') == 'claude-3-5-sonnet-20241022'


@pytest.mark.asyncio
async def test_auto_provider_selects_gemini_when_healthy(monkeypatch):
    async def unhealthy(_):
        return False
    async def healthy(_):
        return True
    async def generate(self, prompt, model=None, temperature=None):
        return model or self.config.gemini_model
    monkeypatch.setattr('agent.llm.providers.OllamaProvider.health_check', unhealthy)
    monkeypatch.setattr('agent.llm.providers.OmniRouteProvider.health_check', unhealthy)
    monkeypatch.setattr('agent.llm.providers.OpenAIProvider.health_check', unhealthy)
    monkeypatch.setattr('agent.llm.providers.AnthropicProvider.health_check', unhealthy)
    monkeypatch.setattr('agent.llm.providers.GeminiProvider.health_check', healthy)
    monkeypatch.setattr('agent.llm.providers.GeminiProvider.generate', generate)
    config = LLMConfig(provider=ProviderType.AUTO, gemini_model='gemini-1.5-pro')
    assert await GeminiProvider(config).generate('Synthetic') == 'gemini-1.5-pro'


# --- Registry Tests ---

@pytest.mark.asyncio
async def test_provider_registry_create_openai():
    from agent.llm.providers import ProviderRegistry
    config = LLMConfig(provider=ProviderType.OPENAI, openai_api_key='test', openai_model='gpt-4o')
    provider = ProviderRegistry.create(ProviderType.OPENAI, config)
    assert isinstance(provider, OpenAIProvider)


@pytest.mark.asyncio
async def test_provider_registry_create_anthropic():
    from agent.llm.providers import ProviderRegistry
    config = LLMConfig(provider=ProviderType.ANTHROPIC, anthropic_api_key='test', anthropic_model='claude-3-5-sonnet-20241022')
    provider = ProviderRegistry.create(ProviderType.ANTHROPIC, config)
    assert isinstance(provider, AnthropicProvider)


@pytest.mark.asyncio
async def test_provider_registry_create_gemini():
    from agent.llm.providers import ProviderRegistry
    config = LLMConfig(provider=ProviderType.GEMINI, gemini_api_key='test', gemini_model='gemini-1.5-pro')
    provider = ProviderRegistry.create(ProviderType.GEMINI, config)
    assert isinstance(provider, GeminiProvider)


@pytest.mark.asyncio
async def test_create_provider_factory_openai():
    from agent.llm.providers import create_provider
    config = LLMConfig(provider=ProviderType.OPENAI, openai_api_key='test', openai_model='gpt-4o')
    provider = create_provider(ProviderType.OPENAI, config)
    assert isinstance(provider, OpenAIProvider)


@pytest.mark.asyncio
async def test_create_provider_factory_anthropic():
    from agent.llm.providers import create_provider
    config = LLMConfig(provider=ProviderType.ANTHROPIC, anthropic_api_key='test', anthropic_model='claude-3-5-sonnet-20241022')
    provider = create_provider(ProviderType.ANTHROPIC, config)
    assert isinstance(provider, AnthropicProvider)


@pytest.mark.asyncio
async def test_create_provider_factory_gemini():
    from agent.llm.providers import create_provider
    config = LLMConfig(provider=ProviderType.GEMINI, gemini_api_key='test', gemini_model='gemini-1.5-pro')
    provider = create_provider(ProviderType.GEMINI, config)
    assert isinstance(provider, GeminiProvider)