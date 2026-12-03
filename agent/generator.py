"""
Fachada del Generador (GEE: Generator).
Formula hipótesis formales y diseña secuencias adversarias basadas en el contexto del algoritmo.
"""
from typing import Dict, Any, List
from agent.context.context_builder import ContextBuilder
from agent.schemas.hypothesis import AuditHypothesis, HypothesisType, AlgorithmTarget, HypothesisStatus


class Generator:
    """Genera hipótesis comprobables y vectores de prueba adversarios."""

    def __init__(self, context_builder: ContextBuilder):
        self.context_builder = context_builder
        self.target = context_builder.target

    def generate_hypothesis(self, iteration: int) -> AuditHypothesis:
        """
        Formula una hipótesis algorítmica específica para la iteración actual.
        """
        if self.target == AlgorithmTarget.HASH_TABLE:
            if iteration == 1:
                return AuditHypothesis(
                    id=f"HYP-HT-{iteration:02d}",
                    target=self.target,
                    hypothesis_type=HypothesisType.INVARIANT,
                    statement="El factor de carga no supera max_load_factor y el rehash preserva todos los elementos sin pérdidas.",
                    formal_invariant="alpha <= max_load_factor and size(rehash) == size(pre_rehash)",
                    test_strategy="Insertar elementos hasta sobrepasar la capacidad inicial para forzar rehash y validar recuento y cubetas."
                )
            elif iteration == 2:
                return AuditHypothesis(
                    id=f"HYP-HT-{iteration:02d}",
                    target=self.target,
                    hypothesis_type=HypothesisType.BOUNDARY_CASE,
                    statement="La eliminación de un nodo intermedio en una cubeta con múltiples colisiones no orfana los nodos subsecuentes.",
                    formal_invariant="INV_HT_SIZE_CONSISTENCY and forall k in bucket: k is reachable",
                    test_strategy="Insertar 3 claves colisionantes; eliminar la intermedia; validar que el tamaño real y reportado coinciden."
                )
            else:
                return AuditHypothesis(
                    id=f"HYP-HT-{iteration:02d}",
                    target=self.target,
                    hypothesis_type=HypothesisType.INVARIANT,
                    statement="Todas las claves residen en su cubeta canónica determinada por hash(k) % capacity.",
                    formal_invariant="forall (k, v) in table[i]: _hash(k) == i",
                    test_strategy="Insertar conjunto heterogéneo de claves y verificar ubicación canónica con HashValidator."
                )
        else:  # BST
            if iteration == 1:
                return AuditHypothesis(
                    id=f"HYP-BST-{iteration:02d}",
                    target=self.target,
                    hypothesis_type=HypothesisType.INVARIANT,
                    statement="Toda inserción mantiene la propiedad estricta de orden BST y la aciclicidad.",
                    formal_invariant="forall u: left(u) < key(u) < right(u)",
                    test_strategy="Insertar secuencia aleatoria y validar recorrido in-order estrictamente ascendente con BSTValidator."
                )
            elif iteration == 2:
                return AuditHypothesis(
                    id=f"HYP-BST-{iteration:02d}",
                    target=self.target,
                    hypothesis_type=HypothesisType.BOUNDARY_CASE,
                    statement="La eliminación de un nodo con dos hijos preserva el orden BST utilizando el sucesor in-order.",
                    formal_invariant="INV_BST_ORDER_PROPERTY and INV_BST_PARENT_POINTER_CONSISTENCY",
                    test_strategy="Construir árbol con ramas complejas, eliminar nodo raíz con dos hijos y verificar integridad estructural."
                )
            else:
                return AuditHypothesis(
                    id=f"HYP-BST-{iteration:02d}",
                    target=self.target,
                    hypothesis_type=HypothesisType.COMPLEXITY,
                    statement="El cálculo de altura es exacto en nodos unilaterales y respeta la cota ceil(log2(n+1)) <= h <= n.",
                    formal_invariant="height(u) == 1 + max(height(left), height(right))",
                    test_strategy="Construir árbol unilateral (zigzag) y validar coherencia entre altura reportada y topología real."
                )

    def generate_test_operations(self, hypothesis: AuditHypothesis) -> List[Dict[str, Any]]:
        """
        Genera la secuencia de operaciones concretas para poner a prueba la hipótesis.
        """
        if self.target == AlgorithmTarget.HASH_TABLE:
            if "rehash" in hypothesis.statement.lower():
                # Forzar rehash con capacidad inicial 4 y 5 inserciones
                return [
                    {"op": "put", "args": ["k1", 10]},
                    {"op": "put", "args": ["k2", 20]},
                    {"op": "put", "args": ["k3", 30]},
                    {"op": "put", "args": ["k4", 40]},
                    {"op": "put", "args": ["k5", 50]},
                ]
            elif "colisiones" in hypothesis.statement.lower() or "intermedio" in hypothesis.statement.lower():
                # Usar claves numéricas que colisionan con mod 10: 5, 15, 25
                return [
                    {"op": "put", "args": [5, "v5"]},
                    {"op": "put", "args": [15, "v15"]},
                    {"op": "put", "args": [25, "v25"]},
                    {"op": "delete", "args": [15]},
                ]
            else:
                return [
                    {"op": "put", "args": ["alpha", 1]},
                    {"op": "put", "args": ["beta", 2]},
                    {"op": "put", "args": ["gamma", 3]},
                ]
        else:  # BST
            if "dos hijos" in hypothesis.statement.lower() or "sucesor" in hypothesis.statement.lower():
                return [
                    {"op": "insert", "args": [50]},
                    {"op": "insert", "args": [30]},
                    {"op": "insert", "args": [70]},
                    {"op": "insert", "args": [60]},
                    {"op": "insert", "args": [80]},
                    {"op": "insert", "args": [65]},
                    {"op": "delete", "args": [50]},
                ]
            elif "unilateral" in hypothesis.statement.lower() or "altura" in hypothesis.statement.lower():
                return [
                    {"op": "insert", "args": [10]},
                    {"op": "insert", "args": [20]},
                    {"op": "insert", "args": [30]},
                ]
            else:
                return [
                    {"op": "insert", "args": [40]},
                    {"op": "insert", "args": [20]},
                    {"op": "insert", "args": [60]},
                    {"op": "insert", "args": [10]},
                    {"op": "insert", "args": [30]},
                ]
