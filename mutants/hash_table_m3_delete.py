"""
Mutante 3: Eliminación Rompe la Cadena de la Lista Enlazada.
Error sembrado: Al eliminar un nodo intermedio, en lugar de conectar prev.next = current.next,
asigna prev.next = None, desvinculando y perdiendo el resto de la lista.
"""

from typing import Any, Optional
from algorithms.hash_table import ChainingHashTable, HashNode


class MutatedHashTableBrokenChain(ChainingHashTable):
    MUTATION_ID = "MUT-HASH-03"
    MUTATION_DESCRIPTION = "Eliminación asigna prev.next = None, perdiendo nodos subsiguientes."

    def delete(self, key: Any) -> Any:
        index = self._hash(key)
        current = self._table[index]
        prev: Optional[HashNode] = None

        while current is not None:
            if current.key == key:
                val = current.value
                if prev is None:
                    self._table[index] = current.next
                else:
                    # Error sembrado: rompe la cadena en lugar de puentear
                    prev.next = None
                self._size -= 1
                return val
            prev = current
            current = current.next

        raise KeyError(f"Clave no encontrada: {key}")
