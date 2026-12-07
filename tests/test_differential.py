"""
Pruebas diferenciales (Differential Testing).
Contrasta paso a paso el comportamiento de ChainingHashTable y BinarySearchTree
contra las implementaciones de referencia nativas de Python (dict, bisect, set).
"""
import random
import bisect
import pytest
from algorithms.hash_table import ChainingHashTable
from algorithms.bst import BinarySearchTree
from validators.hash_validator import HashValidator
from validators.bst_validator import BSTValidator


class TestDifferentialHashTable:
    """Pruebas diferenciales de Tabla Hash contra diccionario estándar de Python."""

    def test_differential_random_workload(self):
        """Secuencia aleatoria de 500 operaciones mixtas (put, get, delete, update)."""
        random.seed(1337)
        ht = ChainingHashTable(initial_capacity=16, max_load_factor=0.75)
        reference_dict = {}

        operations = ["put", "get", "delete", "update", "missing_get"]

        for step in range(500):
            op = random.choice(operations)
            key = f"key_{random.randint(1, 100)}"
            val = random.randint(1000, 9999)

            if op in ["put", "update"]:
                ht.put(key, val)
                reference_dict[key] = val
                assert ht.get(key) == reference_dict[key]

            elif op == "get":
                if key in reference_dict:
                    assert ht.get(key) == reference_dict[key]
                else:
                    with pytest.raises(KeyError):
                        ht.get(key)

            elif op == "delete":
                if key in reference_dict:
                    ht.delete(key)
                    del reference_dict[key]
                    assert ht.size == len(reference_dict)
                    assert ht.contains(key) is False
                else:
                    with pytest.raises(KeyError):
                        ht.delete(key)

            elif op == "missing_get":
                unseen_key = f"missing_{step}_{val}"
                with pytest.raises(KeyError):
                    ht.get(unseen_key)

        # Validación final de estado y certificados
        assert ht.size == len(reference_dict)
        for k, v in reference_dict.items():
            assert ht.get(k) == v

        cert = HashValidator.validate(ht)
        assert cert.is_valid is True
        assert len(cert.violations) == 0


class TestDifferentialBST:
    """Pruebas diferenciales de BST contra listas ordenadas y bisect de Python."""

    def test_differential_bst_vs_bisect(self):
        """Secuencia de 300 operaciones de inserción, búsqueda y eliminación ordenada."""
        random.seed(2026)
        bst = BinarySearchTree()
        sorted_keys = []  # Lista mantenida ordenada con bisect

        for step in range(300):
            action = random.choice(["insert", "search", "delete"])
            key = random.randint(1, 150)

            if action == "insert":
                idx = bisect.bisect_left(sorted_keys, key)
                is_present = idx < len(sorted_keys) and sorted_keys[idx] == key

                if not is_present:
                    bisect.insort(sorted_keys, key)
                bst.insert(key)

            elif action == "search":
                idx = bisect.bisect_left(sorted_keys, key)
                expected_found = (idx < len(sorted_keys) and sorted_keys[idx] == key)
                assert bst.contains(key) == expected_found

            elif action == "delete":
                idx = bisect.bisect_left(sorted_keys, key)
                is_present = idx < len(sorted_keys) and sorted_keys[idx] == key

                if is_present:
                    sorted_keys.pop(idx)
                    bst.delete(key)
                else:
                    # Eliminar clave inexistente no debe alterar el árbol
                    bst.delete(key)

            # Invariante in-order debe ser idéntico a sorted_keys
            assert [k for k, _ in bst.inorder()] == sorted_keys
            assert bst.size == len(sorted_keys)

        cert = BSTValidator.validate(bst)
        assert cert.is_valid is True
        assert len(cert.violations) == 0
