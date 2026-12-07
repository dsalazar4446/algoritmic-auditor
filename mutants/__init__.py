"""
Banco de Mutantes con Errores Sembrados (Grupo 2: Búsqueda)
Implementaciones alteradas para evaluar la capacidad de detección del auditor.
"""

from .hash_table_m1_hash import MutatedHashTableHashFailure
from .hash_table_m2_rehash import MutatedHashTableRehashLoss
from .hash_table_m3_delete import MutatedHashTableBrokenChain
from .bst_m1_property import MutatedBSTOrderViolation
from .bst_m2_successor import MutatedBSTSuccessorBug
from .bst_m3_subtle_edge import MutatedBSTSubtleHeight

__all__ = [
    "MutatedHashTableHashFailure",
    "MutatedHashTableRehashLoss",
    "MutatedHashTableBrokenChain",
    "MutatedBSTOrderViolation",
    "MutatedBSTSuccessorBug",
    "MutatedBSTSubtleHeight",
]
