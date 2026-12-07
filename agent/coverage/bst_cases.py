"""BST shape witnesses, independent of the implementation being audited."""
from agent.schemas.coverage import Operation
from agent.coverage.adapters import UnsupportedCoverage

FAMILIES = {
    'bst.empty': ['absent_search', 'absent_delete', 'drain_reinsert'],
    'bst.order': ['ascending', 'descending', 'alternating', 'permuted'],
    'bst.duplicates': ['duplicate_update', 'present_absent_search'],
    'bst.delete_simple': ['leaf', 'internal_left_child', 'internal_right_child', 'root_left_child', 'root_right_child'],
    'bst.delete_two': ['root_immediate', 'root_deep', 'internal_immediate', 'internal_deep'],
    'bst.structure': ['unilateral_left', 'unilateral_right', 'zigzag', 'branched'],
}


def shape_edges(keys):
    edges = {}
    root = None
    for key in keys:
        if root is None: root = key
        node = root
        while node in edges:
            side = int(key > node)
            child = edges[node][side]
            if child is None:
                edges[node][side] = key
                break
            node = child
        edges[key] = [None, None]
    return [[key, children] for key, children in edges.items()]


def template(adapter, family, suffix, offset, value):
    ops = []
    def add(op, *args): ops.append(Operation(op=op, args=list(args)))
    def insert(key): add('insert', key + offset, value + key)
    witness = {'kind': 'empty', 'before_index': 0}
    if family == 'bst.empty':
        if suffix == 'absent_search': add('search', offset)
        elif suffix == 'absent_delete': add('delete', offset)
        else:
            insert(0)
            add('delete', offset)
            witness['before_index'] = len(ops)
            insert(0)
            add('search', offset)
    elif family == 'bst.duplicates':
        insert(0)
        if suffix == 'duplicate_update': add('insert', offset, value + 100)
        witness = {'kind': 'present', 'before_index': len(ops), 'keys': [offset]}
        add('search', offset)
        add('search', offset - 1)
    elif family in ('bst.order', 'bst.structure'):
        orders = {
            'ascending': [1, 2, 3, 4, 5], 'descending': [5, 4, 3, 2, 1],
            'alternating': [3, 2, 4, 1, 5], 'permuted': [4, 1, 5, 3, 2],
            'unilateral_left': [5, 4, 3, 2, 1], 'unilateral_right': [1, 2, 3, 4, 5],
            'zigzag': [8, 2, 7, 3, 6], 'branched': [4, 2, 6, 1, 3, 5, 7],
        }
        keys = orders[suffix]
        for key in keys: insert(key)
        witness = {'kind': 'bst_shape', 'before_index': len(ops), 'edges': shape_edges([k + offset for k in keys])}
        add('search', offset + keys[-1])
    elif family in ('bst.delete_simple', 'bst.delete_two'):
        cases = {
            'leaf': ([4, 2, 6], 2, False, [False, False]),
            'internal_left_child': ([4, 2, 1, 6], 2, False, [True, False]),
            'internal_right_child': ([4, 2, 3, 6], 2, False, [False, True]),
            'root_left_child': ([4, 2], 4, True, [True, False]),
            'root_right_child': ([4, 6], 4, True, [False, True]),
            'root_immediate': ([4, 2, 6, 7], 4, True, [True, True]),
            'root_deep': ([4, 2, 8, 6, 7], 4, True, [True, True]),
            'internal_immediate': ([10, 4, 2, 6, 7], 4, False, [True, True]),
            'internal_deep': ([10, 4, 2, 8, 6, 7], 4, False, [True, True]),
        }
        keys, victim, root, children = cases[suffix]
        for key in keys: insert(key)
        witness = {'kind': 'bst_delete', 'before_index': len(ops), 'key': victim + offset, 'root': root, 'children': children}
        if family == 'bst.delete_two': witness['successor_immediate'] = suffix.endswith('immediate')
        add('delete', victim + offset)
        for key in keys: add('search', key + offset)
    else:
        raise UnsupportedCoverage('unknown_family')
    return ops, witness
