from algorithms.hash_table import ChainingHashTable

class MutantHashNoRehashRedist(ChainingHashTable):
    """M1 (Fintech - Caché de sesiones): incrementa capacidad pero no redistribuye claves."""

    def _resize(self, new_capacity: int) -> None:
        # Bug sembrado: aumenta capacidad pero NO redistribuye claves (dejan de ser accesibles)
        old_table = self._table
        self._capacity = new_capacity
        self._table = [None] * new_capacity  # Nueva tabla vacía
        self._rehash_count += 1
        # NO se vuelven a insertar las claves de old_table -> se pierden accesibilidad
        # (las claves siguen en old_table pero _table ya no apunta a ellas)
