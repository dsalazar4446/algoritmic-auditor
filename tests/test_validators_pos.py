"""
Pruebas Positivas de los Validadores Deterministas.
Comprueba que los validadores certifican correctamente estados sanos de Tabla Hash y BST.
"""

from algorithms.hash_table import ChainingHashTable
from algorithms.bst import BinarySearchTree
from validators.hash_validator import HashValidator
from validators.bst_validator import BSTValidator


class TestValidatorsPositive:
    def test_hash_validator_on_healthy_table(self):
        ht = ChainingHashTable(initial_capacity=11)
        for i in range(15):
            ht.put(f"key_{i}", i * 10)

        cert = HashValidator.validate(ht)
        assert cert.is_valid is True
        assert len(cert.violations) == 0
        assert cert.size_reported == 15
        assert cert.size_actual == 15
        assert cert.load_factor <= 0.75

    def test_hash_validator_after_deletions(self):
        ht = ChainingHashTable(initial_capacity=7)
        for i in range(10):
            ht.put(i, i)
        ht.delete(3)
        ht.delete(7)

        cert = HashValidator.validate(ht)
        assert cert.is_valid is True
        assert cert.size_reported == 8
        assert cert.size_actual == 8

    def test_bst_validator_on_healthy_tree(self):
        bst = BinarySearchTree()
        keys = [50, 25, 75, 10, 30, 60, 90, 5, 15]
        for k in keys:
            bst.insert(k)

        cert = BSTValidator.validate(bst)
        assert cert.is_valid is True
        assert len(cert.violations) == 0
        assert cert.size_reported == len(keys)
        assert cert.size_actual == len(keys)
        assert cert.min_key == 5
        assert cert.max_key == 90

    def test_bst_validator_after_deletions(self):
        bst = BinarySearchTree()
        for k in [40, 20, 60, 10, 30, 50, 70]:
            bst.insert(k)
        bst.delete(20)  # Caso con 2 hijos (10 y 30)
        bst.delete(40)  # Caso raíz con 2 hijos

        cert = BSTValidator.validate(bst)
        assert cert.is_valid is True
        assert cert.size_reported == 5
        assert cert.size_actual == 5
