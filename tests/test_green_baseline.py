# algorithms/reference_structures.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


def _next_prime_at_least(n: int) -> int:
    candidate = max(2, n)
    while True:
        if candidate in (2, 3):
            return candidate
        if candidate % 2 != 0 and candidate % 3 != 0:
            i = 5
            is_p = True
            while i * i <= candidate:
                if candidate % i == 0 or candidate % (i + 2) == 0:
                    is_p = False
                    break
                i += 6
            if is_p:
                return candidate
        candidate += 1


class ChainedHashTable:
    def __init__(self, initial_capacity: int = 7, max_load_factor: float = 0.75) -> None:
        self.M = _next_prime_at_least(initial_capacity)
        self.max_load_factor = max_load_factor
        self.buckets: list[list[Any]] = [[] for _ in range(self.M)]
        self.n = 0

    def _index(self, key: Any) -> int:
        return hash(key) % self.M

    def _rehash(self) -> None:
        old_buckets = self.buckets
        self.M = _next_prime_at_least(self.M * 2 + 1)
        self.buckets = [[] for _ in range(self.M)]
        self.n = 0
        for bucket in old_buckets:
            for key in bucket:
                self.insert(key)

    def insert(self, key: Any) -> None:
        idx = self._index(key)
        if key in self.buckets[idx]:
            return
        self.buckets[idx].append(key)
        self.n += 1
        if (self.n / self.M) > self.max_load_factor:
            self._rehash()

    def search(self, key: Any) -> bool:
        idx = self._index(key)
        return key in self.buckets[idx]

    def delete(self, key: Any) -> bool:
        idx = self._index(key)
        if key in self.buckets[idx]:
            self.buckets[idx].remove(key)
            self.n -= 1
            return True
        return False

    def inspect_state(self) -> dict[str, Any]:
        return {
            "buckets": [list(b) for b in self.buckets],
            "n": self.n,
            "M": self.M,
        }


@dataclass
class AVLNode:
    key: Any
    left: "AVLNode | None" = None
    right: "AVLNode | None" = None
    height: int = 0


def _h(node: AVLNode | None) -> int:
    return node.height if node is not None else -1


def _update_height(node: AVLNode) -> None:
    node.height = 1 + max(_h(node.left), _h(node.right))


def _balance_factor(node: AVLNode) -> int:
    return _h(node.left) - _h(node.right)


def _rotate_right(y: AVLNode) -> AVLNode:
    x = y.left
    assert x is not None
    t2 = x.right
    x.right = y
    y.left = t2
    _update_height(y)
    _update_height(x)
    return x


def _rotate_left(x: AVLNode) -> AVLNode:
    y = x.right
    assert y is not None
    t2 = y.left
    y.left = x
    x.right = t2
    _update_height(x)
    _update_height(y)
    return y


class AVLTree:
    def __init__(self) -> None:
        self.root: AVLNode | None = None

    def _insert(self, node: AVLNode | None, key: Any) -> AVLNode:
        if node is None:
            return AVLNode(key=key, height=0)
        if key < node.key:
            node.left = self._insert(node.left, key)
        elif key > node.key:
            node.right = self._insert(node.right, key)
        else:
            return node

        _update_height(node)
        bf = _balance_factor(node)

        if bf > 1 and key < node.left.key:  # LL
            return _rotate_right(node)
        if bf < -1 and key > node.right.key:  # RR
            return _rotate_left(node)
        if bf > 1 and key > node.left.key:  # LR
            node.left = _rotate_left(node.left)
            return _rotate_right(node)
        if bf < -1 and key < node.right.key:  # RL
            node.right = _rotate_right(node.right)
            return _rotate_left(node)
        return node

    def insert(self, key: Any) -> None:
        self.root = self._insert(self.root, key)

    def search(self, key: Any) -> bool:
        curr = self.root
        while curr is not None:
            if key == curr.key:
                return True
            curr = curr.left if key < curr.key else curr.right
        return False

    def _min_node(self, node: AVLNode) -> AVLNode:
        curr = node
        while curr.left is not None:
            curr = curr.left
        return curr

    def _delete(self, node: AVLNode | None, key: Any) -> AVLNode | None:
        if node is None:
            return None
        if key < node.key:
            node.left = self._delete(node.left, key)
        elif key > node.key:
            node.right = self._delete(node.right, key)
        else:
            if node.left is None:
                return node.right
            if node.right is None:
                return node.left
            successor = self._min_node(node.right)
            node.key = successor.key
            node.right = self._delete(node.right, successor.key)

        _update_height(node)
        bf = _balance_factor(node)

        if bf > 1 and _balance_factor(node.left) >= 0:
            return _rotate_right(node)
        if bf > 1 and _balance_factor(node.left) < 0:
            node.left = _rotate_left(node.left)
            return _rotate_right(node)
        if bf < -1 and _balance_factor(node.right) <= 0:
            return _rotate_left(node)
        if bf < -1 and _balance_factor(node.right) > 0:
            node.right = _rotate_right(node.right)
            return _rotate_left(node)
        return node

    def delete(self, key: Any) -> None:
        self.root = self._delete(self.root, key)

    def inspect_state(self) -> dict[str, Any]:
        return {"root": self.root}