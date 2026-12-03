"""
Pruebas funcionales de los algoritmos de referencia canónicos (Hash Table y BST).
"""

import pytest
from algorithms.hash_table import ChainingHashTable
from algorithms.bst import BinarySearchTree


class TestChainingHashTable:
    def test_basic_put_get(self):
        ht = ChainingHashTable(initial_capacity=5)
        ht.put("alpha", 10)
        ht.put("beta", 20)
        ht.put("gamma", 30)

        assert ht.get("alpha") == 10
        assert ht.get("beta") == 20
        assert ht.get("gamma") == 30
        assert ht.size == 3
        assert ht.contains("alpha") is True
        assert ht.contains("omega") is False

    def test_update_existing_key(self):
        ht = ChainingHashTable(initial_capacity=5)
        ht.put("k1", 100)
        assert ht.size == 1
        ht.put("k1", 999)
        assert ht.size == 1
        assert ht.get("k1") == 999

    def test_delete(self):
        ht = ChainingHashTable(initial_capacity=5)
        ht.put(1, "one")
        ht.put(2, "two")
        ht.put(3, "three")

        assert ht.delete(2) == "two"
        assert ht.size == 2
        assert ht.contains(2) is False

        with pytest.raises(KeyError):
            ht.delete(2)

    def test_dynamic_rehash(self):
        ht = ChainingHashTable(initial_capacity=5, max_load_factor=0.75)
        initial_cap = ht.capacity

        for i in range(20):
            ht.put(f"key_{i}", i)

        assert ht.size == 20
        assert ht.capacity > initial_cap
        assert ht.rehash_count > 0
        assert ht.load_factor <= 0.75

        # Verificar integridad tras rehash
        for i in range(20):
            assert ht.get(f"key_{i}") == i


class TestBinarySearchTree:
    def test_insert_and_search(self):
        bst = BinarySearchTree()
        assert bst.is_empty() is True

        keys = [50, 30, 70, 20, 40, 60, 80]
        for k in keys:
            bst.insert(k, f"val_{k}")

        assert bst.size == 7
        assert bst.is_empty() is False

        for k in keys:
            assert bst.search(k) == f"val_{k}"
            assert bst.contains(k) is True

        assert bst.search(999) is None
        assert bst.contains(999) is False

    def test_inorder_property(self):
        bst = BinarySearchTree()
        import random
        r = random.Random(42)
        vals = list(range(1, 30))
        shuffled = list(vals)
        r.shuffle(shuffled)

        for v in shuffled:
            bst.insert(v)

        assert bst.keys() == vals

    def test_deletion_three_cases(self):
        bst = BinarySearchTree()
        for k in [50, 30, 70, 20, 40, 60, 80]:
            bst.insert(k)

        # Caso 1: Hoja (20)
        assert bst.delete(20) is True
        assert bst.contains(20) is False
        assert bst.size == 6

        # Caso 2: 1 hijo (creamos un nodo con 1 hijo)
        bst.insert(25)
        bst.insert(22)  # 25 tiene hijo izquierdo 22
        assert bst.delete(25) is True
        assert bst.contains(22) is True

        # Caso 3: 2 hijos (raíz 50)
        assert bst.delete(50) is True
        assert bst.contains(50) is False
        # El orden in-order se mantiene
        keys = bst.keys()
        assert keys == sorted(keys)

    def test_min_max_height(self):
        bst = BinarySearchTree()
        for k in [40, 20, 10, 30, 60, 50, 70]:
            bst.insert(k)

        assert bst.min_key() == 10
        assert bst.max_key() == 70
        assert bst.height() == 3
