"""
Pruebas Negativas de los Validadores Deterministas.
Comprueba que los validadores rechazan rigurosamente estados corruptos o inválidos.
Cumple el requisito del PDF: al menos 4 pruebas negativas por validador.
"""

from algorithms.hash_table import ChainingHashTable, HashNode
from algorithms.bst import BinarySearchTree, BSTNode
from validators.hash_validator import HashValidator
from validators.bst_validator import BSTValidator


# =====================================================================
# Pruebas Negativas: Validador de Tabla Hash (4 casos obligatorios)
# =====================================================================

class TestHashValidatorNegative:
    def test_neg_1_size_inconsistency(self):
        """Negativa 1: Inconsistencia entre size reportado y conteo real de nodos."""
        ht = ChainingHashTable(initial_capacity=7)
        ht.put("k1", 1)
        ht.put("k2", 2)
        # Corrupción: se altera el contador interno sin alterar las listas
        ht._size = 100

        cert = HashValidator.validate(ht)
        assert cert.is_valid is False
        assert any("Inconsistencia de tamaño" in v for v in cert.violations)

    def test_neg_2_wrong_bucket_placement(self):
        """Negativa 2: Un nodo se encuentra en una cubeta que no corresponde a su hash."""
        ht = ChainingHashTable(initial_capacity=7)
        ht.put("correct_key", 42)

        # Mover manualmente el nodo a otra cubeta para simular dispersión corrupta
        node = ht._table[ht._hash("correct_key")]
        assert node is not None
        ht._table[ht._hash("correct_key")] = None
        wrong_idx = (ht._hash("correct_key") + 1) % ht.capacity
        ht._table[wrong_idx] = node

        cert = HashValidator.validate(ht)
        assert cert.is_valid is False
        assert any("en cubeta incorrecta" in v for v in cert.violations)

    def test_neg_3_duplicate_keys(self):
        """Negativa 3: Existen claves duplicadas en la misma cubeta (violación de unicidad)."""
        ht = ChainingHashTable(initial_capacity=7)
        idx = 0
        # Insertar dos nodos con la misma clave en la misma cubeta
        node2 = HashNode("dup_key", 200, next_node=None)
        node1 = HashNode("dup_key", 100, next_node=node2)
        ht._table[idx] = node1
        ht._size = 2

        cert = HashValidator.validate(ht)
        assert cert.is_valid is False
        assert any("Clave duplicada" in v for v in cert.violations)

    def test_neg_4_cyclic_chain_detection(self):
        """Negativa 4: Detección de ciclo infinito en la lista enlazada de una cubeta."""
        ht = ChainingHashTable(initial_capacity=7)
        node_a = HashNode("a", 1)
        node_b = HashNode("b", 2)
        node_a.next = node_b
        node_b.next = node_a  # Ciclo: a -> b -> a
        ht._table[0] = node_a
        ht._size = 2

        cert = HashValidator.validate(ht)
        assert cert.is_valid is False
        assert any("Ciclo infinito detectado" in v for v in cert.violations)


# =====================================================================
# Pruebas Negativas: Validador de BST (4 casos obligatorios)
# =====================================================================

class TestBSTValidatorNegative:
    def test_neg_1_left_child_greater_than_root(self):
        """Negativa 1: Violación directa de la propiedad BST en hijo izquierdo (key >= root)."""
        bst = BinarySearchTree()
        bst.root = BSTNode(50)
        # Hijo izquierdo tiene 60 (mayor que 50, inválido)
        bst.root.left = BSTNode(60, parent=bst.root)
        bst._size = 2

        cert = BSTValidator.validate(bst)
        assert cert.is_valid is False
        assert any("Violación de propiedad BST" in v for v in cert.violations)

    def test_neg_2_deep_ancestor_bound_violation(self):
        """Negativa 2: Violación de cota heredada de un ancestro superior."""
        # Estructura: Root 50 -> Right 70 -> Left 45 (invalida 50 porque 45 < 50)
        bst = BinarySearchTree()
        bst.root = BSTNode(50)
        bst.root.right = BSTNode(70, parent=bst.root)
        bst.root.right.left = BSTNode(45, parent=bst.root.right)
        bst._size = 3

        cert = BSTValidator.validate(bst)
        assert cert.is_valid is False
        assert any("Violación de propiedad BST" in v for v in cert.violations)

    def test_neg_3_cycle_detection(self):
        """Negativa 3: Puntero cíclico en el árbol (no es un grafo acíclico)."""
        bst = BinarySearchTree()
        bst.root = BSTNode(50)
        child = BSTNode(30, parent=bst.root)
        bst.root.left = child
        # Crear ciclo: child.right apunta de vuelta a root
        child.right = bst.root
        bst._size = 2

        cert = BSTValidator.validate(bst)
        assert cert.is_valid is False
        assert any("Ciclo detectado en BST" in v for v in cert.violations)

    def test_neg_4_parent_pointer_inconsistency(self):
        """Negativa 4: Inconsistencia entre puntero child y parent."""
        bst = BinarySearchTree()
        bst.root = BSTNode(50)
        child = BSTNode(30, parent=None)  # Parent no apunta a bst.root
        bst.root.left = child
        bst._size = 2

        cert = BSTValidator.validate(bst)
        assert cert.is_valid is False
        assert any("Inconsistencia de puntero parent" in v for v in cert.violations)
