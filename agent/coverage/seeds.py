"""Portable v1 exploration stream and typed sequence identity."""
import hashlib
import json


def derive_seed(master: int, target: str, catalog: str, family: str, index: int) -> int:
    data = json.dumps(['goldfish-seed-v1', master, target, catalog, family, index], separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    return int.from_bytes(hashlib.sha256(data).digest()[:8], 'big')


class CounterRandom:
    def __init__(self, seed: int):
        self.seed = seed
        self.counter = 0
        self.words = []

    def word(self) -> int:
        if not self.words:
            block = hashlib.sha256(self.seed.to_bytes(8, 'big') + self.counter.to_bytes(8, 'big')).digest()
            self.counter += 1
            self.words = [int.from_bytes(block[i:i+8], 'big') for i in range(0, 32, 8)]
        return self.words.pop(0)

    def choice(self, values):
        return values[self.word() % len(values)]


def fingerprint(value) -> str:
    # Tag scalars AND keys; JSON's coercion of dict keys must not alias 1/'1'/1.0.
    def typed(obj):
        if isinstance(obj, dict):
            entries = [(typed(k), typed(v)) for k, v in obj.items()]
            entries.sort(key=lambda pair: json.dumps(pair[0], ensure_ascii=False, separators=(',', ':')))
            return ['dict', entries]
        if isinstance(obj, (list, tuple)):
            return ['list', [typed(v) for v in obj]]
        return [type(obj).__name__, obj]
    data = json.dumps(typed(value), ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')
    return hashlib.sha256(data).hexdigest()
