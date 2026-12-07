"""Cross-process reproducibility is a behavior, not Python's hash identity."""
import hashlib
import json
import os
import subprocess
import sys


def test_seed_derivation_and_counter_known_vector():
    from agent.coverage.seeds import derive_seed, CounterRandom, fingerprint
    payload = ['goldfish-seed-v1', 42, 'BST', 'hash-bst-v1', 'bst.order', 7]
    expected = int.from_bytes(hashlib.sha256(json.dumps(payload, separators=(',', ':')).encode()).digest()[:8], 'big')
    assert derive_seed(42, 'BST', 'hash-bst-v1', 'bst.order', 7) == expected
    rng = CounterRandom(expected)
    block = hashlib.sha256(expected.to_bytes(8, 'big') + bytes(8)).digest()
    assert [rng.word() for _ in range(4)] == [int.from_bytes(block[i:i+8], 'big') for i in range(0, 32, 8)]
    assert fingerprint({'keys': [1]}) != fingerprint({'keys': ['1']})
    assert fingerprint({'keys': [1]}) != fingerprint({'keys': [1.0]})
    assert fingerprint({'b': 1, 'a': 2}) == fingerprint({'a': 2, 'b': 1})


def test_seed_reproducible_across_hash_randomization():
    script = '''
from agent.coverage.adapters import resolve_adapter
from agent.coverage.catalog import build_plan, candidate
from agent.schemas.formal_spec import AlgorithmTarget
from agent.schemas.run_types import AuditRunOptions
from algorithms.hash_table import ChainingHashTable
import json
adapter = resolve_adapter(AlgorithmTarget.HASH_TABLE, lambda: ChainingHashTable(8))
plan = build_plan(AlgorithmTarget.HASH_TABLE, adapter, AuditRunOptions(seed=42))
print(json.dumps([candidate(plan, adapter, f.family_id, 7).model_dump(mode='json') for f in plan.families], sort_keys=True))
'''
    outputs = [subprocess.check_output([sys.executable, '-c', script], env={**os.environ, 'PYTHONHASHSEED': str(seed)}, text=True) for seed in (1, 82)]
    assert outputs[0] == outputs[1]
