"""
Implementación Canónica: Árbol de Búsqueda Binaria (Binary Search Tree - BST).
Garantiza invariante estricta k_L < k_root < k_R y provee métodos de inspección formal.
"""

from typing import Any, List, Optional, Tuple


class BSTNode:
    """Nodo del Árbol de Búsqueda Binaria."""
    def __init__(self, key: Any, value: Any = None, parent: Optional["BSTNode"] = None):
        self.key = key
        self.value = value if value is not None else key
        self.left: Optional["BSTNode"] = None
        self.right: Optional["BSTNode"] = None
        self.parent: Optional["BSTNode"] = parent

    def __repr__(self) -> str:
        return f"BSTNode({self.key})"


class BinarySearchTree:
    """
    Árbol de Búsqueda Binaria con soporte completo de operaciones canónicas
    (insertar, buscar, eliminar con 3 casos, recorridos y métricas estructurales).
    """
    def __init__(self):
        self.root: Optional[BSTNode] = None
        self._size: int = 0

    @property
    def size(self) -> int:
        return self._size

    def is_empty(self) -> bool:
        return self.root is None

    def insert(self, key: Any, value: Any = None) -> bool:
        """
        Inserta un nuevo par clave-valor.
        Si la clave ya existe, actualiza el valor y retorna False.
        Si la clave es nueva, la inserta y retorna True.
        """
        if self.root is None:
            self.root = BSTNode(key, value)
            self._size += 1
            return True

        current = self.root
        while True:
            if key == current.key:
                current.value = value if value is not None else key
                return False
            elif key < current.key:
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

    def search(self, key: Any) -> Optional[Any]:
        """Busca una clave en el árbol. Retorna su valor o None si no existe."""
        node = self._search_node(key)
        return node.value if node else None

    def contains(self, key: Any) -> bool:
        """Comprueba si una clave existe en el árbol."""
        return self._search_node(key) is not None

    def _search_node(self, key: Any) -> Optional[BSTNode]:
        current = self.root
        while current is not None:
            if key == current.key:
                return current
            elif key < current.key:
                current = current.left
            else:
                current = current.right
        return None

    def delete(self, key: Any) -> bool:
        """
        Elimina una clave del árbol considerando los 3 casos:
        1. Nodo hoja.
        2. Nodo con un solo hijo.
        3. Nodo con dos hijos (sustitución por sucesor in-order).
        """
        node = self._search_node(key)
        if node is None:
            return False

        self._delete_node(node)
        self._size -= 1
        return True

    def _delete_node(self, node: BSTNode) -> None:
        # Caso 1: Nodo hoja
        if node.left is None and node.right is None:
            self._replace_child(node.parent, node, None)

        # Caso 2a: Solo tiene hijo izquierdo
        elif node.right is None:
            self._replace_child(node.parent, node, node.left)
            if node.left:
                node.left.parent = node.parent

        # Caso 2b: Solo tiene hijo derecho
        elif node.left is None:
            self._replace_child(node.parent, node, node.right)
            if node.right:
                node.right.parent = node.parent

        # Caso 3: Dos hijos -> buscar sucesor in-order (mínimo del subárbol derecho)
        else:
            successor = self._find_min(node.right)
            node.key = successor.key
            node.value = successor.value
            # El sucesor tiene a lo sumo un hijo derecho
            self._replace_child(successor.parent, successor, successor.right)
            if successor.right:
                successor.right.parent = successor.parent

    def _replace_child(self, parent: Optional[BSTNode], old_child: BSTNode, new_child: Optional[BSTNode]) -> None:
        if parent is None:
            self.root = new_child
        elif parent.left == old_child:
            parent.left = new_child
        else:
            parent.right = new_child

    def _find_min(self, node: BSTNode) -> BSTNode:
        current = node
        while current.left is not None:
            current = current.left
        return current

    def _find_max(self, node: BSTNode) -> BSTNode:
        current = node
        while current.right is not None:
            current = current.right
        return current

    def min_key(self) -> Optional[Any]:
        """Retorna la clave mínima almacenada."""
        if self.root is None:
            return None
        return self._find_min(self.root).key

    def max_key(self) -> Optional[Any]:
        """Retorna la clave máxima almacenada."""
        if self.root is None:
            return None
        return self._find_max(self.root).key

    def height(self) -> int:
        """Retorna la altura del árbol (0 para vacío, 1 para raíz solitaria)."""
        return self._node_height(self.root)

    def _node_height(self, node: Optional[BSTNode]) -> int:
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
                    # Ciclo detectado: detener cálculo de altura para evitar loop infinito
                    return -1
                visited.add(curr_id)
                if curr.left is not None:
                    queue.append(curr.left)
                if curr.right is not None:
                    queue.append(curr.right)
        return h

    def inorder(self) -> List[Tuple[Any, Any]]:
        """Recorrido in-order iterativo: retorna lista de tuplas (clave, valor) ordenadas."""
        result: List[Tuple[Any, Any]] = []
        stack: List[BSTNode] = []
        curr = self.root
        while stack or curr:
            while curr:
                stack.append(curr)
                curr = curr.left
            curr = stack.pop()
            result.append((curr.key, curr.value))
            curr = curr.right
        return result

    def keys(self) -> List[Any]:
        """Retorna lista de claves ordenadas ascendentemente."""
        return [k for k, _ in self.inorder()]
