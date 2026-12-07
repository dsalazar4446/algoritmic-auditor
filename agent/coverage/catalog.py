"""Server-owned fixed denominator; models cannot edit this catalog."""
import secrets
from agent.coverage import hash_cases, bst_cases
from agent.coverage.adapters import UnsupportedCoverage
from agent.coverage.seeds import CounterRandom, derive_seed, fingerprint
from agent.schemas.coverage import CoveragePlan, FamilyPlan, CaseDefinition, Operation
from agent.schemas.formal_spec import AlgorithmTarget


def build_plan(target, adapter, options) -> CoveragePlan:
    if target != adapter.target: raise UnsupportedCoverage('target_mismatch')
    families = hash_cases.FAMILIES if target == AlgorithmTarget.HASH_TABLE else bst_cases.FAMILIES
    return CoveragePlan(profile=options.coverage_profile, target=target, implementation_id=adapter.implementation_id,
        config=adapter.config, capabilities=adapter.capabilities, seed=options.seed if options.seed is not None else secrets.randbits(64),
        families=[FamilyPlan(family_id=family, directed_case_ids=[family + '.' + suffix for suffix in suffixes],
            checker_ids=['observable_return', 'content', 'size', 'invariants'],
            not_applicable={'avl_balance': 'No AVL balance contract'} if target == AlgorithmTarget.BST else {}) for family, suffixes in families.items()])


def _build(plan, adapter, family, suffix, index=0, seed=None):
    module = hash_cases if plan.target == AlgorithmTarget.HASH_TABLE else bst_cases
    rng = CounterRandom(seed) if seed is not None else None
    offset = rng.word() % 1_000_000 if rng else 0
    value = rng.word() % 1_000_000_000 if rng else 100
    ops, witness = module.template(adapter, family, suffix, offset, value)
    if rng:
        length = max(len(ops), 10 + rng.word() % 41)
        if length > plan.max_operations: raise UnsupportedCoverage('required_witness_exceeds_sequence_limit')
        lookup = 'get' if plan.target == AlgorithmTarget.HASH_TABLE else 'search'
        # Non-mutating legal observations cannot destroy the family's required witness.
        while len(ops) < length:
            key = offset + rng.word() % 32
            ops.append(Operation(op=lookup, args=[key]))
    data = {'config': plan.config, 'initial_state': [], 'operations': [op.model_dump(mode='json') for op in ops]}
    case_id = f'{family}.seeded.{index}' if rng else f'{family}.{suffix}'
    return CaseDefinition(case_id=case_id, family_id=family, kind='seeded' if rng else 'directed', index=index,
        seed=seed, config=plan.config, operations=ops, preconditions={'variant': suffix}, witness=witness, fingerprint=fingerprint(data))


def directed_cases(plan, adapter) -> list[CaseDefinition]:
    return [_build(plan, adapter, family.family_id, case_id[len(family.family_id)+1:]) for family in plan.families for case_id in family.directed_case_ids]


def candidate(plan, adapter, family_id: str, index: int) -> CaseDefinition:
    family = next((f for f in plan.families if f.family_id == family_id), None)
    if family is None or index < 0 or index >= family.candidate_limit: raise UnsupportedCoverage('invalid_candidate')
    seed = derive_seed(plan.seed, plan.target.value, plan.catalog_version, family_id, index)
    suffix = family.directed_case_ids[index % len(family.directed_case_ids)][len(family_id)+1:]
    return _build(plan, adapter, family_id, suffix, index, seed)
