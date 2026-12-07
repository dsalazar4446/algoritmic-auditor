"""
Catálogo de prompts para la generación de hipótesis e invariantes (Few-Shot / Chain-of-Thought).
"""

HYPOTHESIS_GENERATION_PROMPT = """Contexto Algorítmico:
Estructura objetivo: {algorithm_name}
Invariantes formales:
{formal_invariants}

Casos límite críticos:
{critical_edge_cases}

Instrucción:
Formula una hipótesis de prueba estructurada para verificar o falsar uno de los invariantes clave.
Usa razonamiento Chain-of-Thought estructurado:
1. Analiza el invariante seleccionado y qué condición de frontera podría vulnerarlo.
2. Deduce la secuencia mínima de operaciones necesaria para estresar dicha condición.
3. Define el resultado esperado y el oráculo o certificado que validará el veredicto.

Salida requerida:
Instancia conforme al esquema Pydantic AuditHypothesis.
"""

FEW_SHOT_HYPOTHESIS_EXAMPLES = [
    {
        "target": "HASH_TABLE",
        "hypothesis_id": "HYP-HT-COLLISION-DELETE",
        "statement": "La eliminación de un nodo intermedio en una cubeta con 3 o más colisiones preserva la integridad del encadenamiento y no huérfana nodos posteriores.",
        "invariant": "INV_HT_SIZE_CONSISTENCY && INV_HT_ACYCLIC_BUCKETS",
        "strategy": "Insertar claves con colisión forzada en el mismo índice; eliminar el elemento intermedio y validar el recuento real con HashValidator."
    },
    {
        "target": "BST",
        "hypothesis_id": "HYP-BST-SUCCESSOR-TWO-CHILDREN",
        "statement": "La eliminación de la raíz de un BST con dos hijos asigna el sucesor in-order mínimo del subárbol derecho sin violar el orden de BST.",
        "invariant": "INV_BST_ORDER_PROPERTY && INV_BST_PARENT_POINTER_CONSISTENCY",
        "strategy": "Insertar [50, 30, 70, 60, 80, 65]; eliminar 50; validar mediante BSTValidator que 60 es la nueva raíz y el orden estricto se mantiene."
    }
]


class HypothesisPrompts:
    GENERATION = HYPOTHESIS_GENERATION_PROMPT
    FEW_SHOT_EXAMPLES = FEW_SHOT_HYPOTHESIS_EXAMPLES
