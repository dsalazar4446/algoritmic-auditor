"""
Pruebas basadas en propiedades (Property-Based Testing) con Hypothesis.
Verifica invariantes matemáticos y propiedades formales sobre entradas generadas estocásticamente.
"""
import math
from hypothesis import given, strategies as st, settings
from algorithms.hash_table import ChainingHashTable
from algorithms.bst import BinarySearchTree
from validators.hash_validator import HashValidator
from validators.bst_validator import BSTValidator


class TestHashTableHypothesis:
    """Propiedades formales verificadas para Tabla Hash con encadenamiento."""

    @settings(max_examples=50)
    @given(st.dictionaries(st.text(min_size=1, max_size=15), st.integers(), min_size=1, max_size=40))
    def test_pbt_hash_table_roundtrip(self, kv_dict):
        """Propiedad: todo valor insertado es recuperable idénticamente."""
        ht = ChainingHashTable(initial_capacity=8, max_load_factor=0.75)
        for k, v in kv_dict.items():
            ht.put(k, v)

        assert ht.size == len(kv_dict)
        for k, v in kv_dict.items():
            assert ht.get(k) == v

        cert = HashValidator.validate(ht)
        assert cert.is_valid is True

    @settings(max_examples=40)
    @given(st.lists(st.integers(min_value=-1000, max_value=1000), unique=True, min_size=5, max_size=35))
    def test_pbt_hash_table_deletion_consistency(self, keys):
        """Propiedad: la eliminación arbitraria decrementa size y no rompe encadenamientos."""
        ht = ChainingHashTable(initial_capacity=10, max_load_factor=0.8)
        for k in keys:
            ht.put(k, f"val_{k}")

        # Eliminar los primeros elementos
        to_delete = keys[: len(keys) // 2]
        remaining = keys[len(keys) // 2 :]

        for k in to_delete:
            ht.delete(k)

        assert ht.size == len(remaining)
        for k in remaining:
            assert ht.get(k) == f"val_{k}"

        cert = HashValidator.validate(ht)
        assert cert.is_valid is True


class TestBSTHypothesis:
    """Propiedades formales verificadas para Árbol de Búsqueda Binaria (BST)."""

    @settings(max_examples=50)
    @given(st.lists(st.integers(min_value=-5000, max_value=5000), unique=True, min_size=1, max_size=40))
    def test_pbt_bst_inorder_is_strictly_sorted(self, keys):
        """Propiedad: el recorrido in-order de cualquier BST es estrictamente creciente."""
        bst = BinarySearchTree()
        for k in keys:
            bst.insert(k)

        inorder_keys = [k for k, _ in bst.inorder()]
        expected = sorted(keys)
        assert inorder_keys == expected
        assert bst.size == len(keys)

        cert = BSTValidator.validate(bst)
        assert cert.is_valid is True

    @settings(max_examples=40)
    @given(st.lists(st.integers(min_value=-1000, max_value=1000), unique=True, min_size=4, max_size=30))
    def test_pbt_bst_deletion_preserves_order_and_invariants(self, keys):
        """Propiedad: la eliminación arbitraria de claves preserva el invariante de orden y aciclicidad."""
        bst = BinarySearchTree()
        for k in keys:
            bst.insert(k)

        # Seleccionar clave para eliminar
        del_target = keys[0]
        bst.delete(del_target)

        remaining_sorted = sorted(set(keys) - {del_target})
        assert [k for k, _ in bst.inorder()] == remaining_sorted
        assert bst.contains(del_target) is False

        cert = BSTValidator.validate(bst)
        assert cert.is_valid is True

    @settings(max_examples=30)
    @given(st.lists(st.integers(min_value=0, max_value=10000), unique=True, min_size=1, max_size=50))
    def test_pbt_bst_height_bounds(self, keys):
        """Propiedad: la altura h respeta ceil(log2(n + 1)) <= h <= n."""
        bst = BinarySearchTree()
        for k in keys:
            bst.insert(k)

        n = bst.size
        h = bst.height()
        lower_bound = math.ceil(math.log2(n + 1))
        upper_bound = n

        assert lower_bound <= h <= upper_bound
