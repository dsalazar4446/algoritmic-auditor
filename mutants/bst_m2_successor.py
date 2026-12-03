"""
Mutante 5: Búsqueda Defectuosa del Sucesor en Eliminación de Nodo con Dos Hijos.
Error sembrado: Al eliminar un nodo con dos hijos, en lugar de localizar el sucesor
in-order (mínimo del subárbol derecho), toma directamente node.right como sucesor,
rompiendo la propiedad de orden si node.right tiene subárbol izquierdo.
"""

from algorithms.bst import BinarySearchTree, BSTNode


class MutatedBSTSuccessorBug(BinarySearchTree):
    MUTATION_ID = "MUT-BST-02"
    MUTATION_DESCRIPTION = "Eliminación con 2 hijos toma node.right directo en vez del mínimo in-order."

    def _delete_node(self, node: BSTNode) -> None:
        if node.left is None and node.right is None:
            self._replace_child(node.parent, node, None)
        elif node.right is None:
            self._replace_child(node.parent, node, node.left)
            if node.left:
                node.left.parent = node.parent
        elif node.left is None:
            self._replace_child(node.parent, node, node.right)
            if node.right:
                node.right.parent = node.parent
        else:
            # Error sembrado: No busca _find_min(node.right), asume node.right directo
            faulty_successor = node.right
            node.key = faulty_successor.key
            node.value = faulty_successor.value
            self._replace_child(faulty_successor.parent, faulty_successor, faulty_successor.right)
            if faulty_successor.right:
                faulty_successor.right.parent = faulty_successor.parent
