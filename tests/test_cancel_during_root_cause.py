"""Regression test for Hallazgo 1: cancellation during root cause analysis should preserve findings and coverage."""
import asyncio
import json
import pytest
from pathlib import Path
import httpx
from agent.events.bus import EventBus
from agent.llm.config import LLMConfig
from agent.llm.providers import OmniRouteProvider
from agent.runs.registry import RunRegistry
from agent.schemas.run_types import AuditRunOptions
from agent.schemas.formal_spec import AlgorithmTarget, get_default_spec
from algorithms.hash_table import ChainingHashTable
from mutants.hash_table_m1_hash import MutatedHashTableHashFailure


@pytest.fixture
def harness(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr('agent.llm.config.ENV_FILE', Path('/nonexistent/env'))
    registry = RunRegistry(EventBus())
    config = LLMConfig(provider='omniroute', enable_fallback=True, max_retries=0, timeout_seconds=1)
    requests, clients = [], []
    failures = set()
    entered = asyncio.Event()
    async def handle(request):
        data = json.loads(request.content)
        requests.append(data)
        payload = json.loads(data['messages'][1]['content'])['untrusted_data']
        if 'manifest' in payload:
            stage = 'audit_report'
            answer = dict(executive_summary='Summary', methodology='Catalog', observations=[], recommendations=[], limitations=['No global guarantee'])
        elif 'finding' in payload:
            stage = 'root_cause'
            answer = dict(finding_id=payload['finding']['finding_id'], root_cause='Wrong hash', violated_invariant='retrieval', counterexample_explanation='Lost key', suggested_fix='Review hash', fix_confidence=0.8, related_patterns=[], prevention_advice='Test retrieval')
        elif 'formal_spec' in payload:
            stage = 'refinement' if 'coverage_summary' in payload else 'generation'
            answer = {'hypotheses':[dict(hypothesis_type='SEMANTIC_INVARIANT', statement='Check hash collision', formal_invariant='retrieval', test_strategy='hash.collision', confidence=0.8, priority=5)]}
        else:
            stage = 'specification'
            answer = get_default_spec(AlgorithmTarget.HASH_TABLE).model_dump(mode='json')
        if stage == 'root_cause' and payload['finding']['finding_id'] == 'f1':
            return httpx.Response(200, json={'choices': [{'message': {'content': '{"unexpected":true}'}}]})
        if stage in ('generation', 'audit_report'): entered.set()
        if stage + '_wait' in failures: await asyncio.Event().wait()
        if stage in failures: return httpx.Response(200, json={'choices':[{'message':{'content':'{"unexpected":true}'}}]})
        return httpx.Response(200, json={'choices':[{'message':{'content':json.dumps(answer)}}]})
    def factory(*, config):
        provider = OmniRouteProvider(config, transport=httpx.MockTransport(handle))
        clients.append(provider)
        return provider
    monkeypatch.setattr('agent.agents.elephant.create_provider', factory)
    return registry, config, requests, clients, failures, entered


def coordinator(harness, **kwargs):
    from agent.agents.elephant import ElephantOrchestrator
    registry, config, *_ = harness
    factory = kwargs.pop('instance_factory', lambda: MutatedHashTableHashFailure(8))
    return ElephantOrchestrator(AlgorithmTarget.HASH_TABLE, factory,
        options=AuditRunOptions(output_language='en', seed=42), llm_config=config,
        registry=registry, session_id='s', run_id='r', code_snippet='# context',
        is_mutant=True, mutant_id='M1', **kwargs)


@pytest.mark.asyncio
async def test_cancel_during_root_cause_preserves_findings_and_coverage(harness):
    """
    Regression test for Hallazgo 1: cancellation during the first root cause analysis
    should preserve the canonical findings and coverage result in the terminal snapshot.
    """
    # Block at root_cause_wait (after first root cause analysis starts, before it completes)
    harness[4].add('root_cause_wait')
    elephant = coordinator(harness)
    task = asyncio.create_task(elephant.run())
    # Wait for generation to complete (which signals via entered event)
    await harness[5].wait()
    harness[5].clear()
    # Wait for first root cause to start
    await harness[5].wait()
    # Cancel immediately
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    snapshot = harness[0].get('r')
    # The terminal snapshot should be cancelled
    assert snapshot.status == 'cancelled'
    # BUT it should still contain the base report with findings and coverage
    assert snapshot.report is not None
    assert snapshot.report.base_report.findings, "Findings should be preserved in cancelled snapshot"
    assert snapshot.report.coverage_result.outcome == 'violation_found', "Coverage result should be preserved"
    assert snapshot.report.cases, "Cases should be preserved"
    # The root cause analysis worker should be marked as cancelled
    root_cause_workers = [w for w in snapshot.workers if w.task_kind == 'root_cause']
    assert len(root_cause_workers) >= 1, "At least one root_cause worker should exist"
    # The last step should be cancelled
    assert snapshot.steps[-1].status == 'cancelled', "Last step should be cancelled"
