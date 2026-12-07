import pytest
from algorithms.hash_table import ChainingHashTable
from algorithms.bst import BinarySearchTree
from agent.schemas.formal_spec import AlgorithmTarget
from agent.schemas.run_types import AuditRunOptions

EXPECTED = {
    'hash.empty': ['absent_get', 'absent_delete', 'drain_reinsert'],
    'hash.update': ['new_key', 'overwrite', 'repeated_update'],
    'hash.collision': ['pair', 'chain'],
    'hash.collision_delete': ['head', 'middle', 'tail'],
    'hash.rehash': ['before_threshold', 'at_threshold', 'after_threshold'],
    'hash.mixed': ['alternating', 'key_types'],
    'bst.empty': ['absent_search', 'absent_delete', 'drain_reinsert'],
    'bst.order': ['ascending', 'descending', 'alternating', 'permuted'],
    'bst.duplicates': ['duplicate_update', 'present_absent_search'],
    'bst.delete_simple': ['leaf', 'internal_left_child', 'internal_right_child', 'root_left_child', 'root_right_child'],
    'bst.delete_two': ['root_immediate', 'root_deep', 'internal_immediate', 'internal_deep'],
    'bst.structure': ['unilateral_left', 'unilateral_right', 'zigzag', 'branched'],
}


def setup(target, factory=None):
    from agent.coverage.adapters import resolve_adapter
    from agent.coverage.catalog import build_plan
    factory = factory or (lambda: ChainingHashTable(8)) if target == AlgorithmTarget.HASH_TABLE else factory or BinarySearchTree
    adapter = resolve_adapter(target, factory)
    return build_plan(target, adapter, AuditRunOptions(seed=42)), adapter


@pytest.mark.parametrize('target', [AlgorithmTarget.HASH_TABLE, AlgorithmTarget.BST])
def test_catalog_six_families_required_ids(target):
    from agent.coverage.catalog import directed_cases
    plan, adapter = setup(target)
    prefix = 'hash.' if target == AlgorithmTarget.HASH_TABLE else 'bst.'
    assert len(plan.families) == 6
    expected = {f: [f + '.' + s for s in suffixes] for f, suffixes in EXPECTED.items() if f.startswith(prefix)}
    assert {f.family_id: f.directed_case_ids for f in plan.families} == expected
    cases = directed_cases(plan, adapter)
    assert {c.case_id for c in cases} == {c for ids in expected.values() for c in ids}
    assert all(f.unique_quota == 100 and f.candidate_limit == 200 for f in plan.families)
    assert adapter.new_oracle() == {}
    if prefix == 'bst.': assert plan.capabilities['avl_balance'] is False


@pytest.mark.parametrize('target', [AlgorithmTarget.HASH_TABLE, AlgorithmTarget.BST])
def test_each_candidate_has_10_to_50_legal_ops_and_family_witness(target):
    from agent.coverage.catalog import candidate
    from agent.coverage.adapters import observe_witness
    plan, adapter = setup(target)
    fingerprints = set()
    for family in plan.families:
        for index in range(100):
            case = candidate(plan, adapter, family.family_id, index)
            assert 10 <= len(case.operations) <= 50
            instance, oracle = adapter.new_target(), adapter.new_oracle()
            observed = False
            for n, op in enumerate(case.operations):
                if n == case.witness['before_index']:
                    observed = observe_witness(adapter, instance, case.witness)
                values = []
                for apply, obj in ((adapter.apply_target, instance), (adapter.apply_oracle, oracle)):
                    try: values.append(('return', apply(obj, op)))
                    except KeyError: values.append(('error', 'KeyError'))
                assert values[0] == values[1]
                assert adapter.validate(instance)['is_valid']
            assert observed, (case.case_id, case.witness)
            assert case.fingerprint not in fingerprints
            fingerprints.add(case.fingerprint)


def test_hash_collision_and_rehash_preconditions_are_observed():
    from agent.coverage.catalog import directed_cases
    from agent.coverage.adapters import observe_witness
    plan, adapter = setup(AlgorithmTarget.HASH_TABLE)
    for case in directed_cases(plan, adapter):
        instance = adapter.new_target()
        observed = False
        for n, op in enumerate(case.operations):
            if n == case.witness['before_index']:
                observed = observe_witness(adapter, instance, case.witness)
                if case.family_id == 'hash.collision_delete':
                    keys = case.witness['keys']
                    chain = instance.inspect_buckets()[instance._hash(keys[0])]
                    assert [key for key, _ in chain] == keys
                if case.family_id == 'hash.rehash':
                    suffix = case.case_id.rsplit('.', 1)[1]
                    assert (instance.size, instance.capacity) == {'before_threshold': (5, 8), 'at_threshold': (6, 8), 'after_threshold': (7, 17)}[suffix]
            try: adapter.apply_target(instance, op)
            except KeyError: pass
        assert observed


def test_bst_shapes_are_real_before_deletion():
    from agent.coverage.catalog import directed_cases
    from agent.coverage.adapters import observe_witness
    plan, adapter = setup(AlgorithmTarget.BST)
    for case in directed_cases(plan, adapter):
        instance = adapter.new_target()
        for n, op in enumerate(case.operations):
            if n == case.witness['before_index']:
                assert observe_witness(adapter, instance, case.witness)
                if case.family_id == 'bst.delete_two':
                    node = instance._search_node(op.args[0])
                    assert node.left and node.right
                    successor = instance._find_min(node.right)
                    assert (successor.parent is node) == case.case_id.endswith('immediate')
                    assert (node is instance.root) == ('.root_' in case.case_id)
            adapter.apply_target(instance, op)


def test_unknown_factory_is_unsupported_not_guessed():
    from agent.coverage.adapters import resolve_adapter, UnsupportedCoverage
    class Impostor(BinarySearchTree): pass
    with pytest.raises(UnsupportedCoverage): resolve_adapter(AlgorithmTarget.BST, Impostor)
    with pytest.raises(UnsupportedCoverage): resolve_adapter(AlgorithmTarget.HASH_TABLE, BinarySearchTree)
    with pytest.raises(UnsupportedCoverage): resolve_adapter(AlgorithmTarget.BST, BinarySearchTree, implementation_id='M6')


def test_impossible_required_witness_is_unsupported():
    from agent.coverage.catalog import candidate, directed_cases
    from agent.coverage.adapters import UnsupportedCoverage
    from mutants.hash_table_m3_delete import MutatedHashTableBrokenChain
    plan, adapter = setup(AlgorithmTarget.HASH_TABLE, lambda: MutatedHashTableBrokenChain(10, 10.0))
    assert adapter.config == {'initial_capacity': 10, 'max_load_factor': 10.0}
    assert any(len(c.operations) > 50 for c in directed_cases(plan, adapter) if c.family_id == 'hash.rehash')
    with pytest.raises(UnsupportedCoverage): candidate(plan, adapter, 'hash.rehash', 0)


@pytest.mark.parametrize('target,mutant', [(AlgorithmTarget.HASH_TABLE, 'M1'), (AlgorithmTarget.HASH_TABLE, 'M2'), (AlgorithmTarget.HASH_TABLE, 'M3'), (AlgorithmTarget.BST, 'M4'), (AlgorithmTarget.BST, 'M5'), (AlgorithmTarget.BST, 'M6')])
def test_integrated_mutants_have_exact_trusted_identity(target, mutant):
    from audit_runner_enhanced import get_instance_factory
    plan, adapter = setup(target, get_instance_factory(target, True, mutant))
    assert adapter.implementation_id == mutant
    assert type(adapter.new_target()) is type(get_instance_factory(target, True, mutant)())


def test_oracle_bst_default_value_and_update_contract():
    from agent.schemas.coverage import Operation
    _, adapter = setup(AlgorithmTarget.BST)
    oracle = adapter.new_oracle()
    assert adapter.apply_oracle(oracle, Operation(op='insert', args=[4])) is True
    assert adapter.apply_oracle(oracle, Operation(op='search', args=[4])) == 4
    assert adapter.apply_oracle(oracle, Operation(op='insert', args=[4, None])) is False
    assert oracle == {4: 4}
    assert adapter.apply_oracle(oracle, Operation(op='delete', args=[4])) is True
    assert adapter.apply_oracle(oracle, Operation(op='delete', args=[4])) is False
