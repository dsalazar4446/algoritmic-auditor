"""Bound real structured provider transport and preserve safe errors."""
import json
import logging
import httpx
import pytest
from pydantic import BaseModel
from agent.llm.config import LLMConfig
from agent.llm.providers import OmniRouteProvider, OllamaProvider

class Answer(BaseModel):
    ok: bool

class Chunks(httpx.AsyncByteStream):
    def __init__(self, payload):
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
@pytest.mark.parametrize('kind', ['omniroute', 'ollama'])
@pytest.mark.parametrize('mode', ['body', 'content', 'invalid'])
async def test_structured_rejection_is_bounded_private_closed_and_not_retried(kind, mode, caplog):
    from agent.llm.safety import SafetyViolation
    calls = []
    if mode == 'body':
        payload = b' ' * (1024 * 1024)
    else:
        text = 'PRIVATE' if mode == 'invalid' else 'x' * 131073
        envelope = {'response':text} if kind == 'ollama' else {'choices':[{'message':{'content':text}}]}
        payload = json.dumps(envelope).encode()
    stream = Chunks(payload)
    def handler(request):
        calls.append(request)
        return httpx.Response(200, stream=stream)
    config = LLMConfig(provider=kind, max_retries=2, omniroute_api_key='')
    provider = (OllamaProvider if kind == 'ollama' else OmniRouteProvider)(config, transport=httpx.MockTransport(handler))
    try:
        with caplog.at_level(logging.INFO), pytest.raises(SafetyViolation) as error:
            await provider.generate_structured('Synthetic', Answer)
        assert len(calls) == 1
        assert stream.closed
        if mode == 'body':
            assert stream.reads < 256
        assert 'PRIVATE' not in caplog.text + str(error.value)
    finally:
        await provider.close()

@pytest.mark.asyncio
@pytest.mark.parametrize('kind', ['omniroute','ollama'])
async def test_cancellation_closes_response_without_retry(kind):
    import asyncio
    class Cancelled(Chunks):
        async def __aiter__(self):
            yield b' '
            raise asyncio.CancelledError()
    stream = Cancelled(b'')
    calls = []
    def handler(request):
        calls.append(request)
        return httpx.Response(200, stream=stream)
    config = LLMConfig(provider=kind, max_retries=2, omniroute_api_key='')
    provider = (OllamaProvider if kind == 'ollama' else OmniRouteProvider)(config, transport=httpx.MockTransport(handler))
    try:
        with pytest.raises(asyncio.CancelledError):
            await provider.generate_structured('test', Answer)
        assert stream.closed and len(calls) == 1
    finally:
        await provider.close()


@pytest.mark.asyncio
@pytest.mark.parametrize('kind', ['omniroute','ollama'])
async def test_history_budget_rejects_before_http(kind):
    from agent.llm.safety import SafetyViolation
    def forbidden(_):
        pytest.fail('History over budget must not reach network')
    config = LLMConfig(provider=kind, max_retries=0, omniroute_api_key='')
    provider = (OllamaProvider if kind == 'ollama' else OmniRouteProvider)(config, transport=httpx.MockTransport(forbidden))
    try:
        for history in [[{'role':'user','content':'a'}]*17, [{'role':'user','content':'é'*32769}]]:
            with pytest.raises(SafetyViolation):
                await provider.generate_structured('Synthetic', Answer, extra_messages=history)
    finally:
        await provider.close()
