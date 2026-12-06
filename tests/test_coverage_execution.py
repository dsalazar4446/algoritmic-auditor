import pytest
from agent.schemas.coverage import CaseDefinition, Operation
from agent.schemas.formal_spec import AlgorithmTarget
from agent.schemas.hypothesis import AuditHypothesis, HypothesisType
from algorithms.hash_table import ChainingHashTable
from algorithms.bst import BinarySearchTree


def case(*operations):
    return CaseDefinition(case_id='case-1', family_id='hash.update', kind='directed', operations=[Operation(op=op, args=list(args)) for op, args in operations], fingerprint='synthetic', witness={'kind':'empty', 'before_index':0})


def adapter(target=AlgorithmTarget.HASH_TABLE):
    from agent.coverage.adapters import resolve_adapter
    return resolve_adapter(target, (lambda: ChainingHashTable(8)) if target == AlgorithmTarget.HASH_TABLE else BinarySearchTree)


def test_target_and_oracle_start_clean_and_apply_each_operation_once():
    from agent.executor import Executor
    a = adapter()
    calls = []
    original_target, original_oracle = a.apply_target, a.apply_oracle
    def target(obj, op):
        calls.append(('target', op.op, obj.size))
        return original_target(obj, op)
    def oracle(obj, op):
        calls.append(('oracle', op.op, len(obj)))
        return original_oracle(obj, op)
    a.apply_target, a.apply_oracle = target, oracle
    c = case(('put', [1, 2]), ('delete', [1]), ('get', [1]))
    for _ in range(2):
        result = Executor().execute_case(c, a)
        assert result.status == 'passed'
        assert result.witness_observed
        assert len(result.observations) == 3
        assert result.observations[-1].target_exception == 'KeyError'
    assert calls == [('target', 'put', 0), ('oracle', 'put', 0), ('target', 'delete', 1), ('oracle', 'delete', 1), ('target', 'get', 0), ('oracle', 'get', 0)] * 2


@pytest.mark.parametrize('target,operations', [
    (AlgorithmTarget.HASH_TABLE, [('get', [1]), ('delete', [1]), ('put', [1, 2]), ('put', [1, 3]), ('get', [1]), ('delete', [1])]),
    (AlgorithmTarget.BST, [('search', [1]), ('delete', [1]), ('insert', [1]), ('insert', [1, None]), ('search', [1]), ('delete', [1])]),
])
def test_hash_and_bst_contract_returns_are_not_false_violations(target, operations):
    from agent.coverage.execution import execute_case
    result = execute_case(case(*operations), adapter(target))
    assert result.status == 'passed'
    assert all(c.passed for c in result.checks)
    assert any(c.operation_index is None for c in result.checks)  # final validation


def test_intermediate_corruption_detected_before_later_repair():
    from agent.coverage.execution import execute_case
    a = adapter()
    apply = a.apply_target
    def corrupt(obj, op):
        value = apply(obj, op)
        if op.op == 'put': obj._size = 7
        elif op.op == 'get': obj._size = 1
        return value
    a.apply_target = corrupt
    result = execute_case(case(('put', [1, 2]), ('get', [1])), a)
    assert result.status == 'violation'
    assert result.first_failed_index == 0
    assert len(result.observations) == 1
    assert any(not c.passed and c.checker_id == 'size' for c in result.checks)
    assert result.observations[0].state['size'] == 7


@pytest.mark.parametrize('location', ['oracle', 'validator', 'target'])
def test_oracle_or_validator_exception_is_error_not_violation(location):
    from agent.coverage.execution import execute_case
    from agent.evaluator import Evaluator
    a = adapter()
    def broken(*args): raise RuntimeError('PRIVATE evidence must not be disclosed')
    setattr(a, {'oracle':'apply_oracle','validator':'validate','target':'apply_target'}[location], broken)
    result = execute_case(case(('put', [1, 2])), a)
    assert result.status == 'error'
    assert result.reason_code == location + '_error'
    assert 'PRIVATE' not in result.model_dump_json()
    assert not any(not c.passed for c in result.checks)
    evaluator = evaluator_instance()
    assert evaluator.evaluate_case(result, hypothesis()) == []


def hypothesis():
    return AuditHypothesis(id='host-hypothesis', target=AlgorithmTarget.HASH_TABLE, hypothesis_type=HypothesisType.INVARIANT, statement='content', formal_invariant='content == oracle', test_strategy='directed')


def evaluator_instance():
    from agent.evaluator import Evaluator
    from agent.memory.working_memory import WorkingMemory
    from agent.memory.hypothesis_tracker import HypothesisTracker
    from agent.memory.audit_evidence_store import AuditEvidenceStore
    return Evaluator(WorkingMemory(target_algorithm='HASH_TABLE'), HypothesisTracker(), AuditEvidenceStore())


def test_finding_identity_and_certificate_references_are_host_owned():
    from agent.coverage.execution import execute_case
    from agent.schemas.verification import Verdict
    a = adapter()
    apply = a.apply_target
    def wrong_return(obj, op):
        apply(obj, op)
        return 'wrong'
    a.apply_target = wrong_return
    result = execute_case(case(('put', [1, 2])), a)
    certs = evaluator_instance().evaluate_case(result, hypothesis(), is_mutant=True, mutant_id='M1')
    assert any(c.verdict == Verdict.REFUTED for c in certs)
    assert all(c.case_id == 'case-1' and c.operation_index == 0 for c in certs)
    assert all(c.certificate_id for c in certs)
    assert {c.certificate_id for c in certs} == {c.certificate_id for c in result.checks}
    assert any(c.checker_id == 'observable_return' and c.verdict == Verdict.REFUTED for c in certs)
