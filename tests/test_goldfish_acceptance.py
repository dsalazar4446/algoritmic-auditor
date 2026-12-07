"""Acceptance through real coordination, providers and registry; synthetic HTTP only."""
import asyncio
import pytest
from tests.test_elephant_orchestrator import harness
from tests.test_coverage_campaign import Clock
from agent.agents.elephant import ElephantOrchestrator
from agent.coverage.campaign import ActiveBudget
from agent.schemas.run_types import AuditRunOptions
from agent.schemas.audit_run import AuditRunSnapshot
from agent.schemas.formal_spec import AlgorithmTarget
from algorithms.hash_table import ChainingHashTable
from algorithms.bst import BinarySearchTree


def make(harness, target, factory, language='en', hybrid=True, profile='standard', mutant_id=None):
    registry, config, *_ = harness
    return ElephantOrchestrator(target, factory, options=AuditRunOptions(seed=42,
        output_language=language, coverage_profile=profile), llm_config=config,
        registry=registry, session_id='acceptance', run_id='acceptance',
        enable_hybrid=hybrid, is_mutant=bool(mutant_id), mutant_id=mutant_id)


@pytest.mark.asyncio
@pytest.mark.parametrize('target,factory,language,hybrid', [
    (AlgorithmTarget.HASH_TABLE, lambda: ChainingHashTable(8), 'es', False),
    (AlgorithmTarget.BST, BinarySearchTree, 'en', True),
])
async def test_acceptance_standard_hash_bst_full_coverage_synthetic_clock(harness, monkeypatch, target, factory, language, hybrid):
    original_init = ActiveBudget.__init__
    monkeypatch.setattr(ActiveBudget, '__init__', lambda self, limit_seconds=30, clock=None: original_init(self, limit_seconds, Clock()))
    report = await make(harness, target, factory, language, hybrid).run()
    assert report.coverage_result.status == 'complete'
    assert report.coverage_result.outcome == 'no_violation_observed'
    assert sum(f.unique_sequences for f in report.coverage_result.families) == 600
    assert not report.base_report.findings
    assert len([w for w in report.workers if w.task_kind.startswith('generation')]) <= 2
    assert report.output_language == language
    snapshot = harness[0].get('acceptance')
    decoded = AuditRunSnapshot.model_validate_json(snapshot.model_dump_json())
    # Compare the public JSON contract (in-memory tuples normalize to arrays).
    assert decoded.model_dump(mode='json') == snapshot.model_dump(mode='json')
    assert decoded.report.model_dump(mode='json')['cases'] == report.model_dump(mode='json')['cases']
    assert all(w.status != 'running' for w in snapshot.workers)
    if hybrid:
        assert report.narrative.status == 'available'
        assert 'manifest' in harness[2][-1]['messages'][1]['content']


@pytest.mark.asyncio
@pytest.mark.parametrize('mutant_id', ['M1', 'M2', 'M3', 'M4', 'M5', 'M6'])
async def test_acceptance_mutants_preserve_evidence_and_single_replay(harness, mutant_id):
    from audit_runner_enhanced import get_instance_factory
    target = AlgorithmTarget.HASH_TABLE if mutant_id in ('M1', 'M2', 'M3') else AlgorithmTarget.BST
    factory = get_instance_factory(target, True, mutant_id)
    report = await make(harness, target, factory, hybrid=False, mutant_id=mutant_id).run()
    assert report.coverage_result.outcome == 'violation_found'
    assert report.base_report.findings
    assert len(report.reproductions) <= 1
    assert any(c.status == 'violation' and not c.definition.case_id.endswith('.replay') for c in report.cases)
    assert all(f.finding_id and f.mutant_id == mutant_id for f in report.base_report.findings)
    assert all(c.step_ids for c in report.cases)


@pytest.mark.asyncio
async def test_acceptance_optional_failure_and_early_cancel(harness):
    from mutants.hash_table_m1_hash import MutatedHashTableHashFailure
    harness[4].add('audit_report')
    report = await make(harness, AlgorithmTarget.HASH_TABLE, lambda: MutatedHashTableHashFailure(8), mutant_id='M1').run()
    assert report.narrative.status == 'unavailable'
    assert report.base_report.findings and report.cases
    from agent.runs.registry import RunRegistry
    from agent.events.bus import EventBus
    harness = (RunRegistry(EventBus()), *harness[1:])
    harness[4].clear(); harness[4].add('generation_wait'); harness[5].clear()
    task = asyncio.create_task(make(harness, AlgorithmTarget.HASH_TABLE, lambda: ChainingHashTable(8)).run())
    await harness[5].wait(); task.cancel()
    with pytest.raises(asyncio.CancelledError): await task
    snapshot = harness[0].get('acceptance')
    assert snapshot.status == 'cancelled' and snapshot.report is None
    assert all(w.status != 'running' for w in snapshot.workers)


@pytest.mark.asyncio
@pytest.mark.parametrize('hybrid', [False, True])
async def test_acceptance_legacy_scope_is_explicit(harness, hybrid):
    report = await make(harness, AlgorithmTarget.HASH_TABLE, lambda: ChainingHashTable(8), hybrid=hybrid, profile='legacy').run()
    assert report.coverage_result.status == 'not_started'
    assert report.coverage_result.outcome == 'inconclusive'
    assert report.coverage_plan is None
    if hybrid: assert report.narrative.status == 'available'
