"""Real coordinator/workers/consumers; replace only the inference HTTP transport."""
import asyncio
import json
from pathlib import Path
import httpx
import pytest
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
    # Patch the coordinator factory, never the worker or the consumer.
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
async def test_elephant_exists_before_spec_and_owns_all_workers(harness):
    elephant = coordinator(harness, problem_statement='Check retrieval')
    assert elephant.parent_id == 'elephant-r'
    assert harness[0].get('r').options.seed == 42
    report = await elephant.run()
    snapshot = harness[0].get('r')
    assert snapshot.status == 'completed'
    assert [w.task_kind for w in report.workers] == ['specification','generation_initial','root_cause','audit_report']
    assert all(w.parent_id == elephant.parent_id and w.status == 'completed' for w in report.workers)
    assert len({w.worker_id for w in report.workers}) == len(report.workers)
    assert report.base_report.ai_generation_succeeded
    assert all(p.status.value == 'INCONCLUSIVE' and p.metadata['executed'] is False for p in report.base_report.ai_proposals)
    assert report.coverage_result.outcome == 'violation_found'
    assert report.root_cause_analyses[0].finding_id != 'M1'
    assert harness[1].enable_fallback is True  # strict copy must not mutate caller config
    assert all('Write explanatory text in English' in r['messages'][0]['content'] for r in harness[2])
    llm_steps = [s for s in report.steps if s.kind == 'llm']
    assert all(s.accepted_output is not None for s in llm_steps)
    assert all(s.evidence_ids for s in llm_steps)
    generation = next(s for s in llm_steps if s.phase.value == 'generation')
    assert generation.accepted_output[0]['id'] == report.base_report.ai_proposals[0].id


@pytest.mark.asyncio
async def test_required_failure_stops_dependents_with_partial_snapshot(harness):
    harness[4].add('generation')
    elephant = coordinator(harness)
    with pytest.raises(Exception): await elephant.run()
    snapshot = harness[0].get('r')
    assert snapshot.status == 'failed' and snapshot.report is None
    assert [w.task_kind for w in snapshot.workers] == ['generation_initial']
    assert snapshot.workers[0].status == 'failed'
    assert not any(s.phase.value == 'execution' for s in snapshot.steps)


@pytest.mark.asyncio
async def test_classic_zero_llm_workers_and_no_narrative(harness):
    report = await coordinator(harness, enable_hybrid=False).run()
    assert report.workers == [] and harness[2] == []
    assert report.narrative.status == 'not_requested'
    assert report.cases and report.base_report.findings


@pytest.mark.asyncio
async def test_report_includes_narrative_step_without_recursive_delivery(harness):
    report = await coordinator(harness).run()
    assert report.narrative.status == 'available'
    assert report.steps[-1].task_id == report.workers[-1].task_id
    assert report.steps[-1].status == 'completed'
    events = harness[0].bus.history('r')
    delivered = [e for e in events if e.event_type.value == 'AUDIT_REPORT_EMITTED']
    assert len(delivered) == 1 and 'report' not in delivered[0].details
    assert not any(e.event_type.value in ('AUDIT_COMPLETED','AUDIT_FAILED') for e in events)
    assert not any(s.step_id == delivered[0].event_id for s in report.steps)


@pytest.mark.asyncio
@pytest.mark.parametrize('failure', ['audit_report', 'audit_report_wait'])
async def test_writer_timeout_or_bad_contract_preserves_evidence(harness, failure):
    harness[4].add(failure)
    report = await coordinator(harness).run()
    assert report.narrative.status == 'unavailable' and report.narrative.narrative is None
    assert report.base_report.findings and report.cases and report.coverage_result.outcome == 'violation_found'
    assert report.status == 'completed' and report.workers[-1].status == 'failed'


@pytest.mark.asyncio
async def test_no_running_worker_after_cancel_or_failure(harness):
    harness[4].add('generation_wait')
    elephant = coordinator(harness)
    task = asyncio.create_task(elephant.run())
    await harness[5].wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError): await task
    snapshot = harness[0].get('r')
    assert snapshot.status == 'cancelled'
    assert not any(w.status == 'running' for w in snapshot.workers)
    assert snapshot.workers[-1].status == 'cancelled'


@pytest.mark.asyncio
async def test_cancel_during_narrative_keeps_partial_report_consistent(harness):
    harness[4].add('audit_report_wait')
    elephant = coordinator(harness)
    task = asyncio.create_task(elephant.run())
    await harness[5].wait()
    harness[5].clear()
    await harness[5].wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    snapshot = harness[0].get('r')
    assert snapshot.status == 'cancelled'
    assert snapshot.report.status == 'cancelled'
    assert snapshot.report.steps[-1].status == 'cancelled'
    assert snapshot.report.workers[-1].status == 'cancelled'
    assert snapshot.report.base_report.findings


@pytest.mark.asyncio
async def test_refinement_failure_keeps_plan_and_max_two_proposal_tasks(harness):
    harness[4].add('refinement')
    elephant = coordinator(harness, instance_factory=lambda: ChainingHashTable(8))
    report = await elephant.run()
    assert report.coverage_result.status == 'complete'
    assert sum(f.unique_sequences for f in report.coverage_result.families) == 600
    assert len([w for w in report.workers if w.task_kind.startswith('generation')]) == 2
    assert next(w for w in report.workers if w.task_kind == 'generation_refinement').status == 'failed'
    assert 'refinement_unavailable' in report.warnings
    assert report.coverage_plan.seed == 42


@pytest.mark.asyncio
async def test_root_cause_cap_and_partial_results(harness):
    from agent.schemas.audit_report import AuditFinding
    elephant = coordinator(harness)
    elephant.formal_spec = get_default_spec(AlgorithmTarget.HASH_TABLE)
    findings = [AuditFinding(finding_id='f'+str(i), mutant_id='M1', expected_behavior='retrieval', observed_behavior='wrong', classification='VP') for i in range(22)]
    await elephant._analyze_findings(findings, [])
    assert len(elephant.analyses) == 19
    assert elephant.analyses[0].finding_id == 'f0'
    assert elephant.analyses[-1].finding_id == 'f19'
    assert len(harness[0].get('r').workers) == 20
    assert 'root_cause_unavailable' in elephant.warnings
    assert 'root_cause_cap_reached' in elephant.warnings


@pytest.mark.asyncio
async def test_complete_campaign_narrative_manifest_fits_and_runs(harness):
    report = await coordinator(harness, instance_factory=lambda: ChainingHashTable(8)).run()
    assert report.coverage_result.status == 'complete'
    assert report.narrative.status == 'available'
    request = harness[2][-1]
    assert 'manifest' in json.loads(request['messages'][1]['content'])['untrusted_data']
    assert len(request['messages'][1]['content'].encode()) <= 256*1024
