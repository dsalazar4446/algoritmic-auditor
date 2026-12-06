"""Real provider exercised through HTTP, without network or real credentials."""
import asyncio
import json

import httpx
import pytest
from pydantic import BaseModel

from agent.llm.config import LLMConfig, ProviderType
from agent.llm.providers import OmniRouteProvider, AutoProvider, OllamaProvider
from agent.llm.safety import SafetyViolation


class Answer(BaseModel):
    ok: bool


@pytest.fixture(autouse=True)
def isolate_config(monkeypatch, tmp_path):
    monkeypatch.setattr('agent.llm.config.ENV_FILE', tmp_path / 'missing', raising=False)
    for key in ('OMNIROUTE_API_KEY', 'OMNIROUTE_MODEL', 'OMNIROUTE_BASE_URL'):
        monkeypatch.delenv(key, raising=False)


def provider(handler, retries=0):
    config = LLMConfig(provider=ProviderType.OMNIROUTE, omniroute_api_key='test-secret',
                       omniroute_model='test-combo', max_retries=retries)
    return OmniRouteProvider(config, transport=httpx.MockTransport(handler))


@pytest.mark.asyncio
async def test_catalog_and_structured_generation_use_real_http_contract():
    requests = []
    def handler(request):
        requests.append(request)
        assert request.headers['authorization'] == 'Bearer test-secret'
        if request.method == 'GET':
            assert request.url.path == '/v1/models'
            return httpx.Response(200, json={'data': [{'id': 'test-combo'}]})
        assert request.url.path == '/v1/chat/completions'
        body = json.loads(request.content)
        assert body['model'] == 'test-combo'
        assert body['stream'] is False
        assert body['temperature'] == 0
        return httpx.Response(200, json={'choices': [{'message': {'content': '{"ok":true}'}}]})
    p = provider(handler)
    assert await p.health_check()
    assert p.get_available_models() == ['test-combo']
    assert (await p.generate_structured('Synthetic check', Answer, temperature=0)).ok
    assert len(requests) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize('status,attempts', [(401, 1), (403, 1), (400, 1), (404, 1), (429, 3), (503, 3)])
async def test_http_retry_budget_and_sanitized_errors(status, attempts, monkeypatch):
    calls = []
    async def no_sleep(_):
        pass
    monkeypatch.setattr('agent.llm.providers.asyncio.sleep', no_sleep)
    def handler(request):
        calls.append(request)
        return httpx.Response(status, text='test-secret PRIVATE PROMPT')
    p = provider(handler, retries=2)
    with pytest.raises(RuntimeError) as error:
        await p.generate('PRIVATE PROMPT')
    assert len(calls) == attempts
    assert 'test-secret' not in str(error.value)
    assert 'PRIVATE PROMPT' not in str(error.value)
    assert error.value.__cause__ is None


@pytest.mark.asyncio
async def test_transient_recovery_and_explicit_model(monkeypatch):
    calls = []
    async def no_sleep(_):
        pass
    monkeypatch.setattr('agent.llm.providers.asyncio.sleep', no_sleep)
    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            raise httpx.ReadTimeout('private', request=request)
        assert json.loads(request.content)['model'] == 'override'
        return httpx.Response(200, json={'choices': [{'message': {'content': ' OK '}}]})
    assert await provider(handler, 1).generate('Synthetic', model='override') == 'OK'
    assert len(calls) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize('payload', [{}, {'choices': []}, {'choices': [{'message': None}]},
                                     {'choices': [{'message': {'content': ''}}]},
                                     {'choices': [{'message': {'content': ['not text']}}]}])
async def test_invalid_envelope_is_sanitized(payload):
    with pytest.raises(SafetyViolation):
        await provider(lambda _: httpx.Response(200, json=payload)).generate('Synthetic')


@pytest.mark.asyncio
@pytest.mark.parametrize('content', ['not JSON private', '{"ok":"private-invalid"}'])
async def test_invalid_structured_output_is_not_retried_or_leaked(content):
    calls = []
    def handler(request):
        calls.append(request)
        return httpx.Response(200, json={'choices': [{'message': {'content': content}}]})
    with pytest.raises(RuntimeError) as error:
        await provider(handler, 2).generate_structured('Synthetic', Answer)
    assert len(calls) == 1
    assert content not in str(error.value)


@pytest.mark.asyncio
async def test_catalog_failure_clears_cache_and_cancellation_propagates():
    p = provider(lambda _: httpx.Response(401, json={'error': 'private'}))
    p._available_models = ['stale']
    assert not await p.health_check()
    assert p.get_available_models() == []
    def cancelled(_):
        raise asyncio.CancelledError()
    with pytest.raises(asyncio.CancelledError):
        await provider(cancelled).generate('Synthetic')


@pytest.mark.asyncio
async def test_auto_provider_uses_selected_backend_default(monkeypatch):
    async def unhealthy(_):
        return False
    async def healthy(_):
        return True
    async def generate(self, prompt, model=None, temperature=None):
        return model or self.config.omniroute_model
    monkeypatch.setattr(OllamaProvider, 'health_check', unhealthy)
    monkeypatch.setattr(OmniRouteProvider, 'health_check', healthy)
    monkeypatch.setattr(OmniRouteProvider, 'generate', generate)
    config = LLMConfig(omniroute_model='combo')
    assert await AutoProvider(config).generate('Synthetic') == 'combo'


class TrackedSSE(httpx.AsyncByteStream):
    def __init__(self, failure=None):
        self.reads = 0
        self.closed = False
        self.failure = failure

    async def __aiter__(self):
        self.reads += 1
        yield b'data: {"choices":[{"delta":{"content":"Hello"}}]}\n\n'
        if self.failure is not None:
            raise self.failure
        self.reads += 1
        yield b'data: {"choices":[{"delta":{"content":" world"}}]}\n\n'
        yield b'data: [DONE]\n\n'
        raise AssertionError('Must stop reading after DONE')

    async def aclose(self):
        self.closed = True


@pytest.mark.asyncio
async def test_stream_is_incremental_and_closes_on_early_exit():
    body = TrackedSSE()
    def handler(request):
        assert json.loads(request.content)['stream'] is True
        return httpx.Response(200, stream=body)
    p = provider(handler)
    output = p.generate_stream('Synthetic')
    try:
        assert await anext(output) == 'Hello'
        assert body.reads == 1
        assert not body.closed
    finally:
        await output.aclose()
        await p.close()
    assert body.closed


@pytest.mark.asyncio
async def test_stream_stops_at_done_and_closes_response():
    body = TrackedSSE()
    p = provider(lambda _: httpx.Response(200, stream=body))
    try:
        assert [chunk async for chunk in p.generate_stream('Synthetic')] == ['Hello', ' world']
        assert body.closed
    finally:
        await p.close()


@pytest.mark.asyncio
@pytest.mark.parametrize('failure', [httpx.ReadError('test-secret PRIVATE PROMPT'),
                                     asyncio.CancelledError()])
async def test_stream_failure_closes_without_replaying_partial_output(failure):
    calls = []
    body = TrackedSSE(failure)
    def handler(request):
        calls.append(request)
        return httpx.Response(200, stream=body)
    p = provider(handler, retries=2)
    output = p.generate_stream('PRIVATE PROMPT')
    try:
        assert await anext(output) == 'Hello'
        expected = asyncio.CancelledError if isinstance(failure, asyncio.CancelledError) else RuntimeError
        with pytest.raises(expected) as error:
            await anext(output)
        assert 'test-secret' not in str(error.value)
        assert 'PRIVATE PROMPT' not in str(error.value)
        assert error.value.__cause__ is None
        assert body.closed
        assert len(calls) == 1
    finally:
        await output.aclose()
        await p.close()
