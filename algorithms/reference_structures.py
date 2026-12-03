"""
Estructuras de Referencia Canónicas para Validación Algorítmica.
Este módulo contiene las implementaciones de referencia (correctas) de:
- AVL Tree con balanceo correcto
- Funciones auxiliares de balanceo y rotación
"""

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


@dataclass
class AVLNode:
    key: Any
    left: "AVLNode | None" = None
    right: "AVLNode | None" = None
    parent: "AVLNode | None" = None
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
    # Update parent pointers
    x.parent = y.parent
    y.parent = x
    if t2 is not None:
        t2.parent = y
    _update_height(y)
    _update_height(x)
    return x


def _rotate_left(x: AVLNode) -> AVLNode:
    y = x.right
    assert y is not None
    t2 = y.left
    y.left = x
    x.right = t2
    # Update parent pointers
    y.parent = x.parent
    x.parent = y
    if t2 is not None:
        t2.parent = x
    _update_height(x)
    _update_height(y)
    return y


class AVLTree:
    """Árbol AVL canónico con balanceo correcto (|FB| <= 1)."""

    def __init__(self) -> None:
        self.root: AVLNode | None = None
        self._size: int = 0

    @property
    def size(self) -> int:
        return self._size

    def _insert(self, node: AVLNode | None, key: Any, parent: AVLNode | None = None) -> AVLNode:
        if node is None:
            return AVLNode(key=key, height=0, parent=parent)
        if key < node.key:
            node.left = self._insert(node.left, key, node)
            if node.left is not None:
                node.left.parent = node
        elif key > node.key:
            node.right = self._insert(node.right, key, node)
            if node.right is not None:
                node.right.parent = node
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
            if node.left is not None:
                node.left.parent = node
            return _rotate_right(node)
        if bf < -1 and key < node.right.key:  # RL
            node.right = _rotate_right(node.right)
            if node.right is not None:
                node.right.parent = node
            return _rotate_left(node)
        return node

    def insert(self, key: Any) -> None:
        # Check if key already exists to avoid double counting
        curr = self.root
        found = False
        while curr is not None:
            if key == curr.key:
                found = True
                break
            curr = curr.left if key < curr.key else curr.right

        self.root = self._insert(self.root, key)
        if self.root is not None:
            self.root.parent = None

        if not found:
            self._size += 1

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

    def _delete(self, node: AVLNode | None, key: Any, parent: AVLNode | None = None) -> AVLNode | None:
        if node is None:
            return None
        if key < node.key:
            node.left = self._delete(node.left, key, node)
            if node.left is not None:
                node.left.parent = node
        elif key > node.key:
            node.right = self._delete(node.right, key, node)
            if node.right is not None:
                node.right.parent = node
        else:
            if node.left is None:
                if node.right is not None:
                    node.right.parent = parent
                return node.right
            if node.right is None:
                if node.left is not None:
                    node.left.parent = parent
                return node.left
            successor = self._min_node(node.right)
            node.key = successor.key
            node.right = self._delete(node.right, successor.key, node)
            if node.right is not None:
                node.right.parent = node

        _update_height(node)
        bf = _balance_factor(node)

        if bf > 1 and _balance_factor(node.left) >= 0:
            return _rotate_right(node)
        if bf > 1 and _balance_factor(node.left) < 0:
            node.left = _rotate_left(node.left)
            if node.left is not None:
                node.left.parent = node
            return _rotate_right(node)
        if bf < -1 and _balance_factor(node.right) <= 0:
            return _rotate_left(node)
        if bf < -1 and _balance_factor(node.right) > 0:
            node.right = _rotate_right(node.right)
            if node.right is not None:
                node.right.parent = node
            return _rotate_left(node)
        return node

    def delete(self, key: Any) -> None:
        # Check if key exists before deleting
        curr = self.root
        found = False
        while curr is not None:
            if key == curr.key:
                found = True
                break
            curr = curr.left if key < curr.key else curr.right

        self.root = self._delete(self.root, key)
        if self.root is not None:
            self.root.parent = None

        if found:
            self._size -= 1

    def height(self) -> int:
        """Retorna la altura del árbol (0 para vacío, 1 para raíz solitaria)."""
        return self._node_height(self.root)

    def _node_height(self, node: AVLNode | None) -> int:
        """Cálculo iterativo de altura por niveles con guardia de detección de ciclos."""
        if node is None:
            return 0
        from collections import deque
        queue = deque([node])
        visited: set[int] = set()
        h = 0
        while queue:
            h += 1
            for _ in range(len(queue)):
                curr = queue.popleft()
                curr_id = id(curr)
                if curr_id in visited:
                    return -1
                visited.add(curr_id)
                if curr.left is not None:
                    queue.append(curr.left)
                if curr.right is not None:
                    queue.append(curr.right)
        return h

    def inspect_state(self) -> dict[str, Any]:
        return {"root": self.root}