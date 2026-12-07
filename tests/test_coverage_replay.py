import pytest
from tests.test_coverage_campaign import setup, Clock


@pytest.mark.asyncio
async def test_first_violation_replays_once_from_clean_state():
    from agent.coverage.campaign import ActiveBudget, CoverageCampaign
    from mutants.hash_table_m1_hash import MutatedHashTableHashFailure
    plan, a = setup(lambda: MutatedHashTableHashFailure(8))
    saved = []
    async def save(record): saved.append(record)
    result = await CoverageCampaign(plan, a, budget=ActiveBudget(clock=Clock()), record_case=save).run()
    assert result.outcome == 'violation_found'
    assert result.reproductions[0].status == 'reproduced'
    violations = [r for r in saved if r.status == 'violation']
    assert len(violations) == 2
    assert violations[0].definition.operations == violations[1].definition.operations
    assert violations[1].definition.case_id.endswith('.replay')
    assert sum(f.unique_sequences for f in result.families) == 0


@pytest.mark.asyncio
@pytest.mark.parametrize('replay', ['mismatch','budget'])
async def test_mismatching_or_skipped_replay_preserves_original(replay, monkeypatch):
    from agent.coverage import campaign
    from agent.coverage.execution import execute_case
    from mutants.hash_table_m1_hash import MutatedHashTableHashFailure
    plan, a = setup(lambda: MutatedHashTableHashFailure(8))
    clock = Clock()
    original = a.apply_target
    def apply(obj, op):
        value = original(obj, op)
        if replay == 'budget' and op.op == 'put' and obj._hash(op.args[0]) != (hash(op.args[0]) & 0x7fffffff) % obj.capacity: clock.value += 31
        return value
    a.apply_target = apply
    def execution(case, adapter):
        if case.case_id.endswith('.replay'):
            from algorithms.hash_table import ChainingHashTable
            from agent.coverage.adapters import resolve_adapter
            adapter = resolve_adapter(plan.target, lambda: ChainingHashTable(8))
        return execute_case(case, adapter)
    monkeypatch.setattr(campaign, 'execute_case', execution)
    async def save(record): pass
    result = await campaign.CoverageCampaign(plan, a, budget=campaign.ActiveBudget(clock=clock), record_case=save).run()
    assert result.outcome == 'violation_found'
    if result.reproductions:
        assert result.reproductions[0].status == ('not_attempted' if replay == 'budget' else 'not_reproduced')
    else:
        assert replay == 'budget'
