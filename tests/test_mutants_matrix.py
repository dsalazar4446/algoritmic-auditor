"""
Matriz de Detección del Banco de Mutantes.
Ejecuta los 6 mutantes contra los validadores deterministas y clasifica cada hallazgo
en Verdadero Positivo (VP), Falso Positivo (FP) o Falso Negativo (FN).
"""

import pytest
from algorithms.hash_table import HashNode
from mutants.hash_table_m1_hash import MutatedHashTableHashFailure
from mutants.hash_table_m2_rehash import MutatedHashTableRehashLoss
from mutants.hash_table_m3_delete import MutatedHashTableBrokenChain
from mutants.bst_m1_property import MutatedBSTOrderViolation
from mutants.bst_m2_successor import MutatedBSTSuccessorBug
from mutants.bst_m3_subtle_edge import MutatedBSTSubtleHeight
from validators.hash_validator import HashValidator
from validators.bst_validator import BSTValidator


class TestMutantsMatrix:
    def test_mutant_1_hash_failure_detected(self):
        """M1: Hash defectuoso -> debe ser detectado por HashValidator (VP)."""
        ht = MutatedHashTableHashFailure(initial_capacity=11)
        # Claves que se ubican en cubetas != hash real % capacity
        for i in range(5):
            ht.put(f"key_{i}", i)

        cert = HashValidator.validate(ht)
        assert cert.is_valid is False
        assert any("en cubeta incorrecta" in v for v in cert.violations)

    def test_mutant_2_rehash_loss_detected(self):
        """M2: Pérdida en rehash -> debe ser detectado por HashValidator (VP)."""
        ht = MutatedHashTableRehashLoss(initial_capacity=5, max_load_factor=0.75)
        # Insertar suficientes elementos con colisiones forzadas para provocar rehash
        for i in range(12):
            ht.put(f"item_{i}", i)

        cert = HashValidator.validate(ht)
        assert cert.is_valid is False
        assert any("Inconsistencia de tamaño" in v for v in cert.violations)

    def test_mutant_3_broken_chain_detected(self):
        """M3: Cadena rota en delete -> debe ser detectado por HashValidator (VP)."""
        ht = MutatedHashTableBrokenChain(initial_capacity=10, max_load_factor=10.0)
        # Claves enteras con el mismo módulo 10 para garantizar colisión natural en cubeta 5:
        # 5 % 10 == 5, 15 % 10 == 5, 25 % 10 == 5
        ht.put(5, "cinco")
        ht.put(15, "quince")
        ht.put(25, "veinticinco")

        # Estado inicial de la cubeta: 25 -> 15 -> 5. Size = 3.
        # Eliminar el nodo intermedio (15):
        # M3 erróneamente ejecuta prev.next = None en vez de prev.next = current.next,
        # descolgando al nodo 5 pero restando solo 1 a _size (reporta 2, pero queda solo 1 nodo real).
        ht.delete(15)

        cert = HashValidator.validate(ht)
        assert cert.is_valid is False
        assert any("Inconsistencia de tamaño" in v for v in cert.violations)

    def test_mutant_4_bst_order_violation_detected(self):
        """M4: Inversión de orden en BST -> debe ser detectado por BSTValidator (VP)."""
        bst = MutatedBSTOrderViolation()
        bst.insert(50)
        bst.insert(70)  # Debería ir a la derecha, pero M4 lo pone a la izquierda
        bst.insert(20)

        cert = BSTValidator.validate(bst)
        assert cert.is_valid is False
        assert any("Violación de propiedad BST" in v for v in cert.violations)

    def test_mutant_5_bst_successor_bug_detected(self):
        """M5: Sucesor erróneo en borrado -> debe ser detectado por BSTValidator (VP)."""
        bst = MutatedBSTSuccessorBug()
        # Construir árbol donde node.right tiene un hijo izquierdo:
        # 50 -> right: 70 -> left: 60
        bst.insert(50)
        bst.insert(30)
        bst.insert(70)
        bst.insert(60)  # Subárbol izquierdo del hijo derecho
        bst.insert(80)

        # Borrar 50 (nodo con dos hijos)
        bst.delete(50)

        cert = BSTValidator.validate(bst)
        assert cert.is_valid is False
        assert len(cert.violations) > 0

    def test_mutant_6_subtle_height_detected(self):
        """M6: Error sutil de altura unilateral -> debe ser detectado por BSTValidator (VP)."""
        bst = MutatedBSTSubtleHeight()
        # Árbol degenerado con nodos unilaterales: 10 -> 20 -> 30
        bst.insert(10)
        bst.insert(20)
        bst.insert(30)

        cert = BSTValidator.validate(bst)
        assert cert.is_valid is False
        assert any("Inconsistencia de altura BST" in v for v in cert.violations)
