"""
Validador Determinista para Tabla Hash con Encadenamiento.
Genera certificados matemáticos verificables sobre el estado interno de la tabla.
"""

import time
from typing import Any, List, Set, Optional
from pydantic import BaseModel, Field
from algorithms.hash_table import ChainingHashTable


class HashCertificate(BaseModel):
    """Certificado formal determinista del estado de una Tabla Hash."""
    is_valid: bool
    algorithm: str = "ChainingHashTable"
    size_reported: int
    size_actual: int
    capacity: int
    load_factor: float
    max_chain_length: int
    empty_buckets: int
    violations: List[str] = Field(default_factory=list)
    timestamp: float = Field(default_factory=time.time)

    def summary(self) -> str:
        status = "CERTIFICADO_VALIDO" if self.is_valid else "CERTIFICADO_INVALIDO"
        return f"[{status}] Size: {self.size_actual}/{self.size_reported}, LF: {self.load_factor:.3f}, Violations: {len(self.violations)}"


class HashValidator:
    """
    Validador independiente que inspecciona la estructura interna de una ChainingHashTable.
    Verifica:
    1. Consistencia del conteo n == sum(len(buckets)).
    2. Validez de índices de cubeta: h(k) % capacity == bucket_index.
    3. Aciclicidad de las listas enlazadas (algoritmo de detección de ciclos).
    4. Unicidad de claves (no duplicados).
    5. Cota del factor de carga: load_factor <= max_load_factor + epsilon.
    """

    @classmethod
    def validate(cls, ht: ChainingHashTable, max_allowed_lf: Optional[float] = None) -> HashCertificate:
        violations: List[str] = []
        actual_size = 0
        seen_keys: Set[Any] = set()
        max_chain = 0
        empty_buckets = 0

        cap = ht.capacity
        if cap <= 0:
            violations.append(f"Capacidad inválida: {cap} <= 0")

        # Inspección directa de la tabla de cubetas
        for i, head in enumerate(ht._table):
            chain_len = 0
            curr = head
            visited_nodes: Set[int] = set()

            while curr is not None:
                # 1. Detección de ciclos en la lista enlazada
                node_id = id(curr)
                if node_id in visited_nodes:
                    violations.append(f"Ciclo infinito detectado en la cubeta {i} (nodo repetido: {curr.key})")
                    break
                visited_nodes.add(node_id)

                # 2. Clave en cubeta correcta (evaluado con función canónica independiente)
                canonical_bucket = (hash(curr.key) & 0x7FFFFFFF) % cap
                if canonical_bucket != i:
                    violations.append(
                        f"Clave '{curr.key}' en cubeta incorrecta: esperada {canonical_bucket}, encontrada {i}"
                    )

                # 3. Unicidad de clave
                if curr.key in seen_keys:
                    violations.append(f"Clave duplicada encontrada en la tabla: '{curr.key}'")
                seen_keys.add(curr.key)

                chain_len += 1
                curr = curr.next

            if chain_len == 0:
                empty_buckets += 1
            if chain_len > max_chain:
                max_chain = chain_len
            actual_size += chain_len

        # 4. Consistencia de tamaño reportado vs real
        if actual_size != ht.size:
            violations.append(
                f"Inconsistencia de tamaño: reportado={ht.size}, conteo_real={actual_size}"
            )

        # 5. Cota de factor de carga
        limit_lf = max_allowed_lf if max_allowed_lf is not None else ht._max_load_factor
        current_lf = actual_size / cap if cap > 0 else float("inf")
        # Permitimos un margen de 1 inserción si está al límite
        if current_lf > (limit_lf + (1.0 / cap)):
            violations.append(
                f"Violación de factor de carga: actual={current_lf:.3f} > límite_máximo={limit_lf:.3f}"
            )

        is_valid = (len(violations) == 0)
        return HashCertificate(
            is_valid=is_valid,
            size_reported=ht.size,
            size_actual=actual_size,
            capacity=cap,
            load_factor=current_lf,
            max_chain_length=max_chain,
            empty_buckets=empty_buckets,
            violations=violations
        )
