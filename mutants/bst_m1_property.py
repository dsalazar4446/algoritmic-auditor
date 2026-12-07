"""
Mutante 4: Violación de la Propiedad de Orden en Inserción.
Error sembrado: Al insertar una clave mayor, si la condición se cumple,
la inserta erróneamente en el subárbol izquierdo (invierte la comparación).
"""

from typing import Any
from algorithms.bst import BinarySearchTree, BSTNode


class MutatedBSTOrderViolation(BinarySearchTree):
    MUTATION_ID = "MUT-BST-01"
    MUTATION_DESCRIPTION = "Invierte la regla de inserción: envía claves mayores al subárbol izquierdo."

    def insert(self, key: Any, value: Any = None) -> bool:
        if self.root is None:
            self.root = BSTNode(key, value)
            self._size += 1
            return True

        current = self.root
        while True:
            if key == current.key:
                current.value = value if value is not None else key
                return False
            # Error sembrado: Comparación invertida (> en lugar de < va a la izquierda)
            elif key > current.key:
                if current.left is None:
                    current.left = BSTNode(key, value, parent=current)
                    self._size += 1
                    return True
                current = current.left
            else:
                if current.right is None:
                    current.right = BSTNode(key, value, parent=current)
                    self._size += 1
                    return True
                current = current.right
