"""An empty structured batch is a contract failure, not availability fallback."""
import json

import httpx
import pytest

from agent.llm.config import LLMConfig
from agent.llm.hybrid_generator import LLMHypothesisAugmenter
from agent.llm.providers import OmniRouteProvider
from agent.llm.safety import SafetyViolation
from agent.schemas.formal_spec import FormalSpec


@pytest.mark.asyncio
async def test_empty_batch_cannot_be_replaced_by_fallback(monkeypatch, tmp_path):
    monkeypatch.setattr('agent.llm.config.ENV_FILE', tmp_path / 'missing')
    config = LLMConfig(provider='omniroute', omniroute_api_key='', enable_fallback=True, max_retries=0)
    def handler(request):
        return httpx.Response(200, json={'choices': [{'message': {'content': json.dumps({'hypotheses': []})}}]})
    provider = OmniRouteProvider(config, transport=httpx.MockTransport(handler))
    monkeypatch.setattr('agent.llm.hybrid_generator.create_provider', lambda *args: provider)
    augmenter = LLMHypothesisAugmenter(config)
    try:
        with pytest.raises(SafetyViolation):
            await augmenter.generate(FormalSpec(algorithm_type='HASH_TABLE', problem_statement='Audit hash table'), 'class HashTable: pass')
    finally:
        await provider.close()
