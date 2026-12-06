"""Exact built-in implementation registry and independent observable oracles."""
from dataclasses import dataclass
from typing import Callable, Any
from algorithms.hash_table import ChainingHashTable
from algorithms.bst import BinarySearchTree
from mutants.hash_table_m1_hash import MutatedHashTableHashFailure
from mutants.hash_table_m2_rehash import MutatedHashTableRehashLoss
from mutants.hash_table_m3_delete import MutatedHashTableBrokenChain
from mutants.bst_m1_property import MutatedBSTOrderViolation
from mutants.bst_m2_successor import MutatedBSTSuccessorBug
from mutants.bst_m3_subtle_edge import MutatedBSTSubtleHeight
from agent.schemas.coverage import Operation
from agent.schemas.formal_spec import AlgorithmTarget
from agent.tools.validator_tool import ValidatorTool


class UnsupportedCoverage(ValueError):
    """A required capability/precondition cannot honestly be exercised."""


_REGISTRY = {
    ChainingHashTable: (AlgorithmTarget.HASH_TABLE, 'hash.canonical'),
    MutatedHashTableHashFailure: (AlgorithmTarget.HASH_TABLE, 'M1'),
    MutatedHashTableRehashLoss: (AlgorithmTarget.HASH_TABLE, 'M2'),
    MutatedHashTableBrokenChain: (AlgorithmTarget.HASH_TABLE, 'M3'),
    BinarySearchTree: (AlgorithmTarget.BST, 'bst.canonical'),
    MutatedBSTOrderViolation: (AlgorithmTarget.BST, 'M4'),
    MutatedBSTSuccessorBug: (AlgorithmTarget.BST, 'M5'),
    MutatedBSTSubtleHeight: (AlgorithmTarget.BST, 'M6'),
}


@dataclass
class ImplementationAdapter:
    target: AlgorithmTarget
    implementation_id: str
    config: dict
    capabilities: dict
    implementation_class: type

    def new_target(self) -> object:
        return self.implementation_class(**self.config)

    def new_oracle(self) -> dict:
        return {}

    def _validate_operation(self, operation):
        expected = {'put': 2, 'get': 1, 'delete': 1} if self.target == AlgorithmTarget.HASH_TABLE else {'insert': (1, 2), 'search': 1, 'delete': 1}
        counts = expected.get(operation.op, ())
        if isinstance(counts, int): counts = (counts,)
        if len(operation.args) not in counts:
            raise UnsupportedCoverage('unsupported_operation')

    def apply_target(self, target: object, operation: Operation) -> Any:
        self._validate_operation(operation)
        return getattr(target, operation.op)(*operation.args)

    def apply_oracle(self, oracle: dict, operation: Operation) -> Any:
        self._validate_operation(operation)
        key = operation.args[0]
        if operation.op == 'put':
            oracle[key] = operation.args[1]
            return None
        if operation.op == 'get': return oracle[key]
        if operation.op == 'insert':
            fresh = key not in oracle
            value = operation.args[1] if len(operation.args) == 2 else None
            oracle[key] = key if value is None else value
            return fresh
        if operation.op == 'search': return oracle.get(key)
        if self.target == AlgorithmTarget.HASH_TABLE: return oracle.pop(key)
        if key not in oracle: return False
        del oracle[key]
        return True

    def snapshot(self, target: object) -> dict:
        # Walk the real structure safely, without inorder()/items() hanging on cycles.
        seen = set()
        items, structure = [], []
        if self.target == AlgorithmTarget.HASH_TABLE:
            buckets = []
            for head in target._table:
                chain = []
                while head is not None and id(head) not in seen:
                    seen.add(id(head))
                    chain.append([head.key, head.value])
                    items.append([head.key, head.value])
                    head = head.next
                if head is not None: chain.append(['<cycle>', None])
                buckets.append(chain)
            return {'items': items, 'size': target.size, 'capacity': target.capacity, 'rehash_count': target.rehash_count, 'buckets': buckets}
        queue = [(target.root, None, 'root')]
        while queue:
            node, parent, side = queue.pop(0)
            if node is None: continue
            if id(node) in seen:
                structure.append({'cycle': True})
                continue
            seen.add(id(node))
            items.append([node.key, node.value])
            structure.append({'key': node.key, 'parent': node.parent.key if node.parent else None,
                              'expected_parent': parent, 'side': side,
                              'left': node.left.key if node.left else None, 'right': node.right.key if node.right else None})
            queue.extend([(node.left, node.key, 'left'), (node.right, node.key, 'right')])
        return {'items': items, 'size': target.size, 'height': target.height(), 'structure': structure}

    def validate(self, target: object) -> dict:
        return ValidatorTool().run(target, self.target.value)


def resolve_adapter(target: AlgorithmTarget, instance_factory: Callable[[], Any], *, implementation_id: str | None = None) -> ImplementationAdapter:
    instance = instance_factory()
    registered = _REGISTRY.get(type(instance))
    if registered is None or registered[0] != target or (implementation_id is not None and implementation_id != registered[1]):
        raise UnsupportedCoverage('unsupported_implementation')
    config = {'initial_capacity': instance.capacity, 'max_load_factor': instance._max_load_factor} if target == AlgorithmTarget.HASH_TABLE else {}
    return ImplementationAdapter(target, registered[1], config, {'content_oracle': True, 'parent_pointers': target == AlgorithmTarget.BST, 'height': target == AlgorithmTarget.BST, 'avl_balance': False}, type(instance))


def observe_witness(adapter: ImplementationAdapter, target: object, witness: dict) -> bool:
    """Check a named catalog precondition at its recorded operation boundary."""
    kind = witness['kind']
    if kind == 'empty': return target.size == 0
    if kind == 'present':
        return all(target.contains(key) for key in witness['keys'])
    if kind == 'hash_threshold':
        return target.size == witness['size'] and target.capacity == witness['capacity']
    if kind == 'collision':
        keys = witness['keys']
        if len({target._hash(k) for k in keys}) != 1: return False
        chain = adapter.snapshot(target)['buckets'][target._hash(keys[0])]
        return [pair[0] for pair in chain] == keys
    if kind == 'bst_delete':
        node = target._search_node(witness['key'])
        if node is None: return False
        if (node is target.root) != witness['root']: return False
        if [node.left is not None, node.right is not None] != witness['children']: return False
        if 'successor_immediate' in witness:
            return (target._find_min(node.right).parent is node) == witness['successor_immediate']
        return True
    if kind == 'bst_shape':
        actual = adapter.snapshot(target)
        expected = witness['edges']
        return actual['size'] == len(expected) and {n['key']: [n['left'], n['right']] for n in actual['structure'] if 'key' in n} == {k: children for k, children in expected}
    raise UnsupportedCoverage('unknown_witness')
