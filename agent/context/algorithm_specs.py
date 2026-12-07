"""
Especificaciones formales, invariantes matemáticos y cotas de complejidad
para los algoritmos del Grupo 2 (Búsqueda): Tabla Hash y BST.
"""
from typing import Dict, Any, List


class AlgorithmSpecs:
    """Especificaciones canónicas y contratos formales para auditoría algorítmica."""

    @staticmethod
    def get_hash_table_specs() -> Dict[str, Any]:
        return {
            "name": "ChainingHashTable",
            "category": "Hash-Based Search",
            "formal_invariants": [
                {
                    "name": "INV_HT_SIZE_CONSISTENCY",
                    "formal": "size == sum(len(bucket) for bucket in table)",
                    "description": "El tamaño reportado por la estructura debe ser estrictamente idéntico al recuento real de nodos en todas las cubetas."
                },
                {
                    "name": "INV_HT_CANONICAL_BUCKET",
                    "formal": "forall (k, v) in table[i]: (hash(k) & 0x7FFFFFFF) % capacity == i",
                    "description": "Todo elemento almacenado debe residir en la cubeta determinada por su función de dispersión y la capacidad actual."
                },
                {
                    "name": "INV_HT_LOAD_FACTOR_BOUND",
                    "formal": "alpha = size / capacity <= max_load_factor",
                    "description": "El factor de carga no puede superar el límite superior configurado tras una inserción completa."
                },
                {
                    "name": "INV_HT_KEY_UNIQUENESS",
                    "formal": "forall k1, k2 in table: (k1 == k2) iff (node_id(k1) == node_id(k2))",
                    "description": "No pueden existir claves duplicadas en ninguna cubeta."
                },
                {
                    "name": "INV_HT_ACYCLIC_BUCKETS",
                    "formal": "forall i in [0..capacity-1]: table[i] is a finite, acyclic singly linked list",
                    "description": "Las listas de encadenamiento no deben poseer ciclos espurios."
                }
            ],
            "complexity_bounds": {
                "search": {"best": "O(1)", "average": "O(1)", "worst": "O(n)"},
                "insert": {"best": "O(1)", "average": "O(1)", "worst": "O(n)"},
                "delete": {"best": "O(1)", "average": "O(1)", "worst": "O(n)"},
                "space": "O(n + m)"
            },
            "critical_edge_cases": [
                "Inserción masiva de claves que colisionan en la misma cubeta (ataque DoS hash).",
                "Duplicación de capacidad (rehash) con omisión o duplicación de enlaces.",
                "Eliminación de nodo intermedio o final que desenlaza incorrectamente la lista.",
                "Actualización de valor para clave existente sin alterar el recuento total."
            ]
        }

    @staticmethod
    def get_bst_specs() -> Dict[str, Any]:
        return {
            "name": "BinarySearchTree",
            "category": "Tree-Based Search",
            "formal_invariants": [
                {
                    "name": "INV_BST_ORDER_PROPERTY",
                    "formal": "forall u in T: (forall v in left(u): key(v) < key(u)) and (forall w in right(u): key(w) > key(u))",
                    "description": "Propiedad de orden estricto de BST para todos los nodos en subárboles izquierdo y derecho."
                },
                {
                    "name": "INV_BST_ACYCLIC_STRUCTURE",
                    "formal": "edges(T) == nodes(T) - 1 and T is connected and contains no cycles",
                    "description": "La estructura debe ser un árbol válido sin ciclos ni punteros cruzados."
                },
                {
                    "name": "INV_BST_PARENT_POINTER_CONSISTENCY",
                    "formal": "forall u in T: (u.left != null implies u.left.parent == u) and (u.right != null implies u.right.parent == u)",
                    "description": "Los punteros al nodo padre deben ser bidireccionalmente coherentes."
                },
                {
                    "name": "INV_BST_HEIGHT_BOUND",
                    "formal": "ceil(log2(n + 1)) <= height(T) <= n",
                    "description": "La altura del árbol no puede ser inferior a la cota óptima logarítmica ni superior al número total de nodos."
                },
                {
                    "name": "INV_BST_DELETION_CORRECTNESS",
                    "formal": "delete(k) preserves INV_BST_ORDER_PROPERTY and removes exactly one instance of key k",
                    "description": "La eliminación en los tres casos (hoja, un hijo, dos hijos con sucesor in-order) mantiene invariante de orden."
                }
            ],
            "complexity_bounds": {
                "search": {"best": "O(1)", "average": "O(log n)", "worst": "O(n)"},
                "insert": {"best": "O(1)", "average": "O(log n)", "worst": "O(n)"},
                "delete": {"best": "O(1)", "average": "O(log n)", "worst": "O(n)"},
                "space": "O(n)"
            },
            "critical_edge_cases": [
                "Inserción en orden estrictamente ascendente (degeneración en lista lineal O(n)).",
                "Eliminación de la raíz cuando posee dos hijos con subárboles profundos.",
                "Búsqueda del sucesor in-order cuando el hijo derecho no tiene rama izquierda.",
                "Cálculo de altura en nodos unilaterales (con un solo hijo)."
            ]
        }
