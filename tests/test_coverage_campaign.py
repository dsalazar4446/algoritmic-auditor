import asyncio
import pytest
from agent.coverage.adapters import resolve_adapter
from agent.coverage.catalog import build_plan
from agent.schemas.run_types import AuditRunOptions
from agent.schemas.formal_spec import AlgorithmTarget
from algorithms.hash_table import ChainingHashTable


class Clock:
    value = 0.0
    def __call__(self): return self.value


def setup(factory=lambda: ChainingHashTable(8)):
    a = resolve_adapter(AlgorithmTarget.HASH_TABLE, factory)
    return build_plan(AlgorithmTarget.HASH_TABLE, a, AuditRunOptions(seed=42)), a


@pytest.mark.asyncio
async def test_completes_all_directed_and_600_unique_not_two_certificates():
    from agent.coverage.campaign import ActiveBudget, CoverageCampaign
    plan, a = setup()
    records = []
    async def save(record): records.append(record)
    result = await CoverageCampaign(plan, a, budget=ActiveBudget(clock=Clock()), record_case=save).run()
    assert result.status == 'complete' and result.outcome == 'no_violation_observed'
    assert sum(f.unique_sequences for f in result.families) == 600
    assert sum(f.directed_completed for f in result.families) == 16
    assert len(records) == 616
    assert len({r.definition.fingerprint for r in records}) == len(records)


@pytest.mark.asyncio
async def test_duplicates_do_not_fill_quotas_and_stop_at_200_candidates(monkeypatch):
    from agent.coverage import campaign
    from agent.coverage.catalog import candidate
    plan, a = setup()
    fixed = {f.family_id: candidate(plan, a, f.family_id, 0) for f in plan.families}
    monkeypatch.setattr(campaign, 'candidate', lambda p, a, f, i: fixed[f].model_copy(deep=True))
    async def save(record): pass
    result = await campaign.CoverageCampaign(plan, a, budget=campaign.ActiveBudget(clock=Clock()), record_case=save).run()
    assert result.status == 'partial' and result.outcome == 'inconclusive'
    assert all(f.candidates == 200 and f.unique_sequences == 1 and f.duplicates == 199 for f in result.families)


@pytest.mark.asyncio
async def test_same_execution_not_counted_in_two_families(monkeypatch):
    from agent.coverage import campaign
    from agent.coverage.catalog import candidate
    plan, a = setup()
    fixed = candidate(plan, a, 'hash.update', 0)
    monkeypatch.setattr(campaign, 'candidate', lambda p, a, f, i: fixed.model_copy(update={'family_id':f}, deep=True))
    async def save(record): pass
    result = await campaign.CoverageCampaign(plan, a, budget=campaign.ActiveBudget(clock=Clock()), record_case=save).run()
    assert sum(f.unique_sequences for f in result.families) == 1


@pytest.mark.asyncio
async def test_budget_excludes_llm_wait_and_counts_generation_and_replay():
    from agent.coverage.campaign import ActiveBudget, CoverageCampaign
    clock = Clock()
    budget = ActiveBudget(30, clock)
    with budget.segment(): clock.value += 3
    clock.value += 100
    assert budget.elapsed == 3
    plan, a = setup()
    async def save(record): pass
    async def refine(result): clock.value += 500
    result = await CoverageCampaign(plan, a, budget=budget, record_case=save).run(refine)
    assert result.status == 'complete' and result.active_seconds == 3


@pytest.mark.asyncio
async def test_budget_checked_before_min_iterations():
    from agent.coverage.campaign import ActiveBudget, CoverageCampaign
    plan, a = setup()
    records = []
    clock = Clock()
    original = a.new_target
    def slow():
        clock.value += 31
        return original()
    a.new_target = slow
    async def save(record): records.append(record)
    result = await CoverageCampaign(plan, a, budget=ActiveBudget(clock=clock), record_case=save).run()
    assert result.status == 'partial' and result.reason_code == 'budget_exhausted'
    assert len(records) == 0 and result.overrun_seconds >= 1  # catalog generation already consumed budget


@pytest.mark.asyncio
async def test_unknown_capability_and_recoverable_case_error_leave_partial(monkeypatch):
    from agent.coverage import campaign
    from agent.schemas.coverage import CaseExecutionRecord
    plan, a = setup()
    def recoverable(c, a): return CaseExecutionRecord(definition=c, status='error', reason_code='controlled_error', recoverable=True)
    monkeypatch.setattr(campaign, 'execute_case', recoverable)
    async def save(record): pass
    result = await campaign.CoverageCampaign(plan, a, budget=campaign.ActiveBudget(clock=Clock()), record_case=save).run()
    assert result.status == 'partial' and result.outcome == 'inconclusive'
    assert sum(f.unique_sequences for f in result.families) == 0
    from mutants.hash_table_m3_delete import MutatedHashTableBrokenChain
    plan, a = setup(lambda: MutatedHashTableBrokenChain(10, 10))
    monkeypatch.undo()
    # A missing required capability is never reclassified N/A.
    a.capabilities['content_oracle'] = False
    result = await campaign.CoverageCampaign(plan, a, budget=campaign.ActiveBudget(clock=Clock()), record_case=save).run()
    assert result.status == 'partial' and result.outcome == 'inconclusive'


@pytest.mark.asyncio
async def test_unclassified_infrastructure_error_stops(monkeypatch):
    from agent.coverage import campaign
    plan, a = setup()
    def broken(*args): raise RuntimeError('private')
    monkeypatch.setattr(campaign, 'execute_case', broken)
    saved = []
    async def save(record): saved.append(record)
    result = await campaign.CoverageCampaign(plan, a, budget=campaign.ActiveBudget(clock=Clock()), record_case=save).run()
    assert result.status == 'partial' and result.reason_code == 'infrastructure_error'
    assert len(saved) == 1 and saved[0].status == 'error'


@pytest.mark.asyncio
async def test_standard_loop_integrates_campaign_without_legacy_execution():
    from agent.loop.audit_loop import AuditLoop
    loop = AuditLoop(AlgorithmTarget.HASH_TABLE, lambda: ChainingHashTable(8), enable_hybrid=False, coverage_profile='standard')
    report = await loop.run_async()
    assert loop.coverage_result.status == 'complete'
    assert report.iterations_count == 616
    assert not report.findings
    assert loop._executor_agent is None


def test_legacy_direct_loop_keeps_old_stop_policy():
    from agent.loop.audit_loop import AuditLoop
    loop = AuditLoop(AlgorithmTarget.HASH_TABLE, lambda: ChainingHashTable(8), enable_hybrid=False)
    assert loop.coverage_profile == 'legacy'
    stop, _, _ = loop.stopping_criteria.evaluate(2, 0, [{'is_valid':True}] * 2)
    assert stop
