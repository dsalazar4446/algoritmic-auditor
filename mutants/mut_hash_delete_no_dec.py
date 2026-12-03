from __future__ import annotations

from typing import Any

from algorithms.hash_table import ChainingHashTable

class MutantHashDeleteNoDec(ChainingHashTable):
    """M2 (Banco - Tokens/Sesiones): borra clave de la cubeta pero olvida decrementar self._size."""

    def delete(self, key: Any) -> Any:
        index = self._hash(key)
        current = self._table[index]
        prev = None

        while current is not None:
            if current.key == key:
                val = current.value
                if prev is None:
                    self._table[index] = current.next
                else:
                    prev.next = current.next
                # Bug sembrado: falta self._size -= 1
                return val
            prev = current
            current = current.next

        raise KeyError(f"Clave no encontrada para eliminación: {key}")