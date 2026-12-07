from __future__ import annotations

from typing import Any

from algorithms.reference_structures import (
    AVLNode,
    AVLTree,
    _balance_factor,
    _rotate_left,
    _rotate_right,
    _update_height,
)


class MutantAVLWrongThreshold(AVLTree):
    """M3 (E-commerce - Catálogo): solo rebalancea cuando |FB| > 2 en vez de |FB| > 1."""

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

        # Bug sembrado: umbral relajado a > 2 en lugar de > 1
        if bf > 2 and node.left is not None and key < node.left.key:
            return _rotate_right(node)
        if bf < -2 and node.right is not None and key > node.right.key:
            return _rotate_left(node)
        if bf > 2 and node.left is not None and key > node.left.key:
            node.left = _rotate_left(node.left)
            return _rotate_right(node)
        if bf < -2 and node.right is not None and key < node.right.key:
            node.right = _rotate_right(node.right)
            return _rotate_left(node)
        return node
