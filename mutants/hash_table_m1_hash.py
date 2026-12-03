"""
Mutante 1: Error en Función de Dispersión / Módulo de Cubeta.
Error sembrado: La función hash calcula el índice usando una constante fija errónea
en lugar de la capacidad real de la tabla, provocando colapso de índices o claves en cubetas ilegales.
"""

from typing import Any, Optional
from algorithms.hash_table import ChainingHashTable


class MutatedHashTableHashFailure(ChainingHashTable):
    MUTATION_ID = "MUT-HASH-01"
    MUTATION_DESCRIPTION = "Función hash calcula índice con módulo fijo erróneo (ignora self._capacity real)."

    def _hash(self, key: Any, capacity: Optional[int] = None) -> int:
        # Error sembrado: Módulo fijo 3 arbitrario independientemente de capacity
        return (hash(key) & 0x7FFFFFFF) % 3
