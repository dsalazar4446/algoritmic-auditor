from pathlib import Path
import json
import httpx
import pytest
from agent.schemas.audit_narrative import AuditNarrative, EvidenceManifest
from agent.schemas.audit_run import AuditRunSnapshot, AuditRunOptions
from agent.schemas.formal_spec import AlgorithmTarget
from agent.coverage.adapters import resolve_adapter
from agent.coverage.catalog import build_plan
from agent.schemas.coverage import CoverageResult
from algorithms.bst import BinarySearchTree
from agent.llm.config import LLMConfig
from agent.llm.providers import OmniRouteProvider
from agent.llm.safety import SafetyViolation


def narrative(ref='run:r', **extra):
    return dict(executive_summary='Observed plan only', methodology='Deterministic checks', observations=[{'text':'Observation', 'evidence_ids':[ref]}], recommendations=[], limitations=['Not a global guarantee'], **extra)


@pytest.fixture
def config(monkeypatch):
    monkeypatch.setattr('agent.llm.config.ENV_FILE', Path('/nonexistent/env'))
    return LLMConfig(provider='omniroute', enable_fallback=False, audit_report_model='report-model', max_retries=0)


def manifest():
    from agent.llm.audit_report_writer import build_manifest
    snapshot = AuditRunSnapshot(run_id='r', session_id='s', options=AuditRunOptions(seed=42), partial_evidence={'cases':[{'operations':['PRIVATE operation']}]})
    a = resolve_adapter(AlgorithmTarget.BST, BinarySearchTree)
    plan = build_plan(AlgorithmTarget.BST, a, snapshot.options)
    return build_manifest(snapshot, plan, CoverageResult())


@pytest.mark.asyncio
async def test_narrative_uses_real_provider_and_only_manifest_references(config):
    from agent.llm.audit_report_writer import AuditReportWriter
    requests = []
    def handle(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json={'choices':[{'message':{'content':json.dumps(narrative())}}]})
    provider = OmniRouteProvider(config)
    provider._client = httpx.AsyncClient(transport=httpx.MockTransport(handle), base_url='http://synthetic.invalid')
    m = manifest()
    result = await AuditReportWriter(config, provider=provider, output_language='en').write(m)
    assert result.observations[0].evidence_ids == ['run:r']
    assert requests[0]['model'] == 'report-model'
    assert 'Write explanatory text in English' in requests[0]['messages'][0]['content']
    payload = json.loads(requests[0]['messages'][1]['content'])
    assert payload['untrusted_data']['manifest'] == m.model_dump(mode='json')
    assert 'PRIVATE operation' not in json.dumps(requests)
    assert not provider._client.is_closed
    await provider.close()


def test_unknown_reference_rejects_entire_narrative():
    from agent.llm.audit_report_writer import validate_references
    with pytest.raises(SafetyViolation): validate_references(AuditNarrative(**narrative('invented')), manifest())


@pytest.mark.asyncio
async def test_oversize_manifest_unavailable_without_truncation(config):
    from agent.llm.audit_report_writer import AuditReportWriter, manifest_prompt
    m = EvidenceManifest(evidence_ids=['run:r'], summary={'text':''})
    baseline = len(json.dumps({'untrusted_data':{'manifest':m.model_dump(mode='json')}}, ensure_ascii=False).encode())
    m.summary['text'] = 'é' * ((256*1024-baseline)//2) + 'x' * ((256*1024-baseline)%2)
    assert len(manifest_prompt(m).encode()) == 256*1024
    m.summary['text'] += 'x'
    class NoNetwork:
        async def generate_structured(self, *args, **kwargs): pytest.fail('provider invoked for excess manifest')
    with pytest.raises(SafetyViolation): await AuditReportWriter(config, provider=NoNetwork()).write(m)
    assert len(m.summary['text'].encode()) == 256*1024-baseline+1


@pytest.mark.asyncio
async def test_writer_cannot_change_verdict_counts_or_findings(config):
    from agent.llm.audit_report_writer import AuditReportWriter
    def handle(request):
        return httpx.Response(200, json={'choices':[{'message':{'content':json.dumps(narrative(verdict='CONFIRMED', accepted_count=999, findings=[]))}}]})
    provider = OmniRouteProvider(config)
    provider._client = httpx.AsyncClient(transport=httpx.MockTransport(handle), base_url='http://synthetic.invalid')
    with pytest.raises(Exception): await AuditReportWriter(config, provider=provider).write(manifest())
    await provider.close()
