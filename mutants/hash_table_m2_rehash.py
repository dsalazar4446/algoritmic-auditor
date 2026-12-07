"""
Mutante 2: Pérdida Silenciosa de Elementos Durante Rehash.
Error sembrado: Durante el redimensionamiento (_resize), omite migrar los nodos
que no son la cabeza de cada cubeta (solo migra current y descarta current.next).
"""

from algorithms.hash_table import ChainingHashTable, HashNode


class MutatedHashTableRehashLoss(ChainingHashTable):
    MUTATION_ID = "MUT-HASH-02"
    MUTATION_DESCRIPTION = "Rehash migra solo el nodo cabeza de cada cubeta, perdiendo colisiones."

    def _resize(self, new_capacity: int) -> None:
        old_table = self._table
        old_size = self._size
        self._capacity = new_capacity
        self._table = [None] * new_capacity
        self._rehash_count += 1

        # Error sembrado: Migra únicamente el primer nodo de cada cubeta,
        # pero deja el contador _size con el total previo, perdiendo nodos y corrompiendo el tamaño
        for head in old_table:
            if head is not None:
                idx = (hash(head.key) & 0x7FFFFFFF) % self._capacity
                self._table[idx] = HashNode(head.key, head.value, self._table[idx])
        self._size = old_size
