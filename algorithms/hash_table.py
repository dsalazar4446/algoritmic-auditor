"""
Implementación Canónica: Tabla Hash con Resolución de Colisiones por Encadenamiento.
Soporta factor de carga dinámico con rehash automático e inspección para validadores.
"""

from typing import Any, List, Optional, Tuple


class HashNode:
    """Nodo para lista enlazada en cada cubeta (bucket)."""
    def __init__(self, key: Any, value: Any, next_node: Optional["HashNode"] = None):
        self.key = key
        self.value = value
        self.next = next_node

    def __repr__(self) -> str:
        return f"HashNode({self.key}: {self.value})"


class ChainingHashTable:
    """
    Tabla Hash con resolución de colisiones mediante encadenamiento separado.
    Mantiene invariantes de factor de carga y unicidad de claves.
    """
    DEFAULT_CAPACITY = 11
    MAX_LOAD_FACTOR = 0.75
    MIN_LOAD_FACTOR = 0.15

    def __init__(self, initial_capacity: int = DEFAULT_CAPACITY, max_load_factor: float = MAX_LOAD_FACTOR):
        if initial_capacity <= 0:
            raise ValueError("La capacidad inicial debe ser un entero positivo.")
        self._capacity = initial_capacity
        self._max_load_factor = max_load_factor
        self._table: List[Optional[HashNode]] = [None] * self._capacity
        self._size = 0
        self._rehash_count = 0

    def _hash(self, key: Any, capacity: Optional[int] = None) -> int:
        """Función hash con protección contra valores negativos."""
        cap = capacity if capacity is not None else self._capacity
        return (hash(key) & 0x7FFFFFFF) % cap

    @property
    def size(self) -> int:
        return self._size

    @property
    def capacity(self) -> int:
        return self._capacity

    @property
    def load_factor(self) -> float:
        return self._size / self._capacity

    @property
    def rehash_count(self) -> int:
        return self._rehash_count

    def put(self, key: Any, value: Any) -> None:
        """Inserta o actualiza un par clave-valor."""
        if self.load_factor >= self._max_load_factor:
            self._resize(self._capacity * 2 + 1)

        index = self._hash(key)
        current = self._table[index]

        # Verificar si la clave ya existe para actualizarla
        while current is not None:
            if current.key == key:
                current.value = value
                return
            current = current.next

        # Insertar al inicio de la lista de la cubeta
        new_node = HashNode(key, value, next_node=self._table[index])
        self._table[index] = new_node
        self._size += 1

    def get(self, key: Any) -> Any:
        """Obtiene el valor asociado a la clave. Lanza KeyError si no existe."""
        index = self._hash(key)
        current = self._table[index]
        while current is not None:
            if current.key == key:
                return current.value
            current = current.next
        raise KeyError(f"Clave no encontrada: {key}")

    def contains(self, key: Any) -> bool:
        """Comprueba si una clave existe en la tabla."""
        index = self._hash(key)
        current = self._table[index]
        while current is not None:
            if current.key == key:
                return True
            current = current.next
        return False

    def delete(self, key: Any) -> Any:
        """Elimina una clave y retorna su valor. Lanza KeyError si no existe."""
        index = self._hash(key)
        current = self._table[index]
        prev: Optional[HashNode] = None

        while current is not None:
            if current.key == key:
                val = current.value
                if prev is None:
                    self._table[index] = current.next
                else:
                    prev.next = current.next
                self._size -= 1
                return val
            prev = current
            current = current.next

        raise KeyError(f"Clave no encontrada para eliminación: {key}")

    def _resize(self, new_capacity: int) -> None:
        """Redimensiona la tabla y redistribuye todas las entradas."""
        old_table = self._table
        self._capacity = new_capacity
        self._table = [None] * new_capacity
        self._size = 0
        self._rehash_count += 1

        for head in old_table:
            current = head
            while current is not None:
                self.put(current.key, current.value)
                current = current.next

    def keys(self) -> List[Any]:
        """Retorna lista de todas las claves en la tabla."""
        result = []
        for head in self._table:
            current = head
            while current is not None:
                result.append(current.key)
                current = current.next
        return result

    def items(self) -> List[Tuple[Any, Any]]:
        """Retorna lista de tuplas (clave, valor)."""
        result = []
        for head in self._table:
            current = head
            while current is not None:
                result.append((current.key, current.value))
                current = current.next
        return result

    def bucket_sizes(self) -> List[int]:
        """Retorna longitud de cada cubeta para análisis de colisiones y dispersión."""
        sizes = []
        for head in self._table:
            count = 0
            curr = head
            while curr is not None:
                count += 1
                curr = curr.next
            sizes.append(count)
        return sizes

    def inspect_buckets(self) -> List[List[Tuple[Any, Any]]]:
        """Exporta estructura interna para validación formal y certificados."""
        buckets = []
        for head in self._table:
            chain = []
            curr = head
            while curr is not None:
                chain.append((curr.key, curr.value))
                curr = curr.next
            buckets.append(chain)
        return buckets
