"""
Validador Determinista para Árbol de Búsqueda Binaria (Binary Search Tree - BST).
Genera certificados matemáticos verificables sobre la estructura y propiedades de orden del árbol.
"""

import sys
import time
from typing import Any, List, Set, Optional, Tuple
from pydantic import BaseModel, Field
from algorithms.bst import BinarySearchTree, BSTNode

# Elevar límite de recursión para soportar árboles degenerados adversarios
sys.setrecursionlimit(max(sys.getrecursionlimit(), 20000))



class BSTCertificate(BaseModel):
    """Certificado formal determinista del estado de un BST."""
    is_valid: bool
    algorithm: str = "BinarySearchTree"
    size_reported: int
    size_actual: int
    height_reported: int
    height_actual: int
    min_key: Optional[Any] = None
    max_key: Optional[Any] = None
    violations: List[str] = Field(default_factory=list)
    timestamp: float = Field(default_factory=time.time)

    def summary(self) -> str:
        status = "CERTIFICADO_VALIDO" if self.is_valid else "CERTIFICADO_INVALIDO"
        return f"[{status}] Size: {self.size_actual}/{self.size_reported}, H: {self.height_actual}/{self.height_reported}, Violations: {len(self.violations)}"


class BSTValidator:
    """
    Validador independiente que inspecciona el árbol BST.
    Verifica:
    1. Invariante estricta BST: min_bound < node.key < max_bound en O(n).
    2. Aciclicidad (no punteros circulares o referencias cruzadas).
    3. Consistencia bidireccional de punteros (node.left.parent == node).
    4. Conteo exacto de nodos vs bst.size.
    5. Altura calculada vs bst.height().
    """

    @classmethod
    def validate(cls, bst: BinarySearchTree) -> BSTCertificate:
        violations: List[str] = []
        visited_nodes: Set[int] = set()

        if bst.root is None:
            is_valid = (bst.size == 0)
            if not is_valid:
                violations.append(f"Raíz es None pero size reportado es {bst.size}")
            return BSTCertificate(
                is_valid=is_valid,
                size_reported=bst.size,
                size_actual=0,
                height_reported=0,
                height_actual=0,
                min_key=None,
                max_key=None,
                violations=violations
            )

        # Validación recursiva con cotas
        actual_size, actual_height, min_k, max_k = cls._validate_subtree(
            node=bst.root,
            min_bound=None,
            max_bound=None,
            expected_parent=None,
            visited=visited_nodes,
            violations=violations
        )

        # Consistencia de tamaño
        if actual_size != bst.size:
            violations.append(
                f"Inconsistencia de tamaño BST: reportado={bst.size}, nodos_reales={actual_size}"
            )

        # Consistencia de altura segura
        has_cycle = any("Ciclo" in v for v in violations)
        if has_cycle:
            height_rep = -1
        else:
            try:
                height_rep = bst.height()
            except RecursionError:
                height_rep = -1
                violations.append("Error de recursión al calcular altura del árbol (posible ciclo)")

        if height_rep != -1 and actual_height != height_rep:
            violations.append(
                f"Inconsistencia de altura BST: reportada={height_rep}, calculada={actual_height}"
            )

        is_valid = (len(violations) == 0)
        return BSTCertificate(
            is_valid=is_valid,
            size_reported=bst.size,
            size_actual=actual_size,
            height_reported=height_rep,
            height_actual=actual_height,
            min_key=min_k,
            max_key=max_k,
            violations=violations
        )

    @classmethod
    def _validate_subtree(
        cls,
        node: Optional[BSTNode],
        min_bound: Optional[Any],
        max_bound: Optional[Any],
        expected_parent: Optional[BSTNode],
        visited: Set[int],
        violations: List[str]
    ) -> Tuple[int, int, Optional[Any], Optional[Any]]:
        if node is None:
            return 0, 0, None, None

        # 1. Detección de ciclos
        node_id = id(node)
        if node_id in visited:
            violations.append(f"Ciclo detectado en BST involucrando al nodo con clave '{node.key}'")
            return 1, 1, node.key, node.key
        visited.add(node_id)

        # 2. Consistencia de puntero padre
        if node.parent != expected_parent:
            exp_p = expected_parent.key if expected_parent else "None"
            act_p = node.parent.key if node.parent else "None"
            violations.append(
                f"Inconsistencia de puntero parent en nodo '{node.key}': esperado='{exp_p}', real='{act_p}'"
            )

        # 3. Violación de cota inferior (propiedad BST)
        if min_bound is not None and node.key <= min_bound:
            violations.append(
                f"Violación de propiedad BST: clave '{node.key}' <= cota inferior '{min_bound}'"
            )

        # 4. Violación de cota superior (propiedad BST)
        if max_bound is not None and node.key >= max_bound:
            violations.append(
                f"Violación de propiedad BST: clave '{node.key}' >= cota superior '{max_bound}'"
            )

        # Recurrir en subárbol izquierdo (claves deben ser < node.key)
        left_size, left_height, left_min, left_max = cls._validate_subtree(
            node=node.left,
            min_bound=min_bound,
            max_bound=node.key,
            expected_parent=node,
            visited=visited,
            violations=violations
        )

        # Recurrir en subárbol derecho (claves deben ser > node.key)
        right_size, right_height, right_min, right_max = cls._validate_subtree(
            node=node.right,
            min_bound=node.key,
            max_bound=max_bound,
            expected_parent=node,
            visited=visited,
            violations=violations
        )

        total_size = 1 + left_size + right_size
        total_height = 1 + max(left_height, right_height)
        overall_min = left_min if left_min is not None else node.key
        overall_max = right_max if right_max is not None else node.key

        return total_size, total_height, overall_min, overall_max
