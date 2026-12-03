from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Any

from algorithms.bst import BinarySearchTree as AVLTree
from algorithms.hash_table import ChainingHashTable as ChainedHashTable
from mutants.mut_avl_wrong_threshold import MutantAVLWrongThreshold
from mutants.mut_hash_delete_no_dec import MutantHashDeleteNoDec
from mutants.mut_hash_no_rehash_redist import MutantHashNoRehashRedist


@dataclass(frozen=True)
class MutantSpec:
    mutant_id: str
    company_profile: str
    algorithm: str  # "hash" | "avl"
    defect_type: str
    description: str
    factory: Callable[[], Any]


TUESDAY_MUTANTS: list[MutantSpec] = [
    MutantSpec(
        mutant_id="M1",
        company_profile="Fintech_SessionCache",
        algorithm="hash",
        defect_type="sutil_rehash",
        description="Aumenta M al superar alpha > 0.75 pero no redistribuye claves existentes.",
        factory=lambda: ChainedHashTable(initial_capacity=7, max_load_factor=0.75).__class__
        if False
        else MutantHashNoRehashRedist(initial_capacity=7, max_load_factor=0.75),
    ),
    MutantSpec(
        mutant_id="M2",
        company_profile="Bank_SessionTokens",
        algorithm="hash",
        defect_type="estado_contador",
        description="Elimina la clave de la cubeta pero omite self.n -= 1 en delete().",
        factory=lambda: MutantHashDeleteNoDec(initial_capacity=11, max_load_factor=0.75),
    ),
    MutantSpec(
        mutant_id="M3",
        company_profile="Ecommerce_PriceCatalog",
        algorithm="avl",
        defect_type="frontera_balance",
        description="Relaja condición de rebalanceo AVL de |FB| > 1 a |FB| > 2.",
        factory=lambda: MutantAVLWrongThreshold(),
    ),
]


def healthy_factory(algorithm: str) -> Any:
    if algorithm == "hash":
        return ChainedHashTable(initial_capacity=7, max_load_factor=0.75)
    if algorithm == "avl":
        return AVLTree()
    raise ValueError(f"Algoritmo no soportado: {algorithm}")
