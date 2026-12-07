"""Hash catalog templates. Integer colliders are checked against the actual hash."""
import math
from agent.coverage.adapters import UnsupportedCoverage
from agent.schemas.coverage import Operation

FAMILIES = {
    'hash.empty': ['absent_get', 'absent_delete', 'drain_reinsert'],
    'hash.update': ['new_key', 'overwrite', 'repeated_update'],
    'hash.collision': ['pair', 'chain'],
    'hash.collision_delete': ['head', 'middle', 'tail'],
    'hash.rehash': ['before_threshold', 'at_threshold', 'after_threshold'],
    'hash.mixed': ['alternating', 'key_types'],
}


def colliders(adapter, start, count=3):
    target = adapter.new_target()
    groups = {}
    for key in range(start, start + 4096):
        bucket = target._hash(key)
        group = groups.setdefault(bucket, [])
        group.append(key)
        if len(group) == count: return group
    raise UnsupportedCoverage('collision_search_exhausted')


def template(adapter, family, suffix, offset, value):
    ops = []
    def add(op, *args): ops.append(Operation(op=op, args=list(args)))
    def put(key, val=value): add('put', key, val)
    witness = {'kind': 'empty', 'before_index': 0}
    key = offset
    if family == 'hash.empty':
        if suffix == 'absent_get': add('get', key)
        elif suffix == 'absent_delete': add('delete', key)
        else:
            put(key)
            add('delete', key)
            witness['before_index'] = len(ops)
            put(key, value + 1)
            add('get', key)
    elif family == 'hash.update':
        put(key)
        if suffix != 'new_key': put(key, value + 1)
        if suffix == 'repeated_update': put(key, value + 2)
        witness = {'kind': 'present', 'before_index': len(ops), 'keys': [key]}
        add('get', key)
    elif family in ('hash.collision', 'hash.collision_delete'):
        count = 2 if suffix == 'pair' else 3
        if math.ceil(adapter.config['initial_capacity'] * adapter.config['max_load_factor']) < count:
            raise UnsupportedCoverage('collision_rehash_precondition')
        keys = colliders(adapter, offset, count)
        for n, k in enumerate(keys): put(k, value + n)
        chain = list(reversed(keys))
        witness = {'kind': 'collision', 'before_index': len(ops), 'keys': chain}
        if family == 'hash.collision_delete':
            position = {'head': 0, 'middle': 1, 'tail': 2}[suffix]
            add('delete', chain[position])
            for k in chain:
                if k != chain[position]: add('get', k)
        else:
            for k in chain: add('get', k)
    elif family == 'hash.rehash':
        capacity = adapter.config['initial_capacity']
        threshold = math.ceil(capacity * adapter.config['max_load_factor'])
        count = threshold + {'before_threshold': -1, 'at_threshold': 0, 'after_threshold': 1}[suffix]
        # At least a colliding pair before resize, exposing lost-chain mutations.
        keys = colliders(adapter, offset, min(3, max(1, count)))
        n = offset
        while len(keys) < count:
            if n not in keys: keys.append(n)
            n += 1
        for n, k in enumerate(keys[:count]): put(k, value + n)
        witness = {'kind': 'hash_threshold', 'before_index': len(ops), 'size': count,
                   'capacity': capacity * 2 + 1 if count > threshold else capacity}
        add('get', keys[0] if count else key)
        if suffix == 'after_threshold':
            for k in keys: add('get', k)
    elif family == 'hash.mixed':
        keys = [key, 'key-' + str(key), key + 0.5] if suffix == 'key_types' else [key, key + 1]
        for n, k in enumerate(keys): put(k, value + n)
        for k in keys:
            put(k, value + 10)
            add('get', k)
        witness = {'kind': 'present', 'before_index': len(ops), 'keys': keys}
        for k in keys: add('delete', k)
        add('get', keys[0])
    else:
        raise UnsupportedCoverage('unknown_family')
    return ops, witness
