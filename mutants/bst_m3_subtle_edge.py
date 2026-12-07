"""
Mutante 6 (Error Sutil): Error de Condición de Frontera en Cálculo de Altura.
Error sembrado: En nodos unilaterales (donde solo existe un hijo), calcula la altura
sin sumar la contribución del nivel actual (off-by-one condicional sutil).
"""

from typing import Optional
from algorithms.bst import BinarySearchTree, BSTNode


class MutatedBSTSubtleHeight(BinarySearchTree):
    MUTATION_ID = "MUT-BST-03"
    MUTATION_DESCRIPTION = "Error sutil de frontera: omite el +1 en la altura de nodos con un solo hijo."

    def _node_height(self, node: Optional[BSTNode]) -> int:
        if node is None:
            return 0
        # Error sutil sembrado: Si tiene exactamente un solo hijo, no suma 1 al nivel
        if (node.left is None and node.right is not None) or (node.right is None and node.left is not None):
            return max(self._node_height(node.left), self._node_height(node.right))
        return 1 + max(self._node_height(node.left), self._node_height(node.right))
