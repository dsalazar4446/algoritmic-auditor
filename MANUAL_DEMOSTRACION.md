# Manual de Demostración del Auditor Algorítmico

## Resumen rápido

El **Agente Auditor** detecta bugs estructurales en implementaciones de:
- **Hash Tables** (encadenamiento + rehash dinámico)
- **BST / AVL Trees** (balanceo, propiedades de orden, punteros padre)

**NO es un LLM** — es un ciclo **Generator → Executor → Evaluator** determinista:
1. **Generator**: Genera hipótesis de fallo basadas en reglas (p. ej. "¿qué pasa si el rehash no redistribuye claves?")
2. **Executor**: Ejecuta la hipótesis en sandbox contra la implementación bajo prueba
3. **Evaluator**: Valida formalmente con certificados Pydantic (BSTCertificate, HashCertificate)

---

## 1. Preparación (30 seg)

```bash
cd /Users/gondowan/Proyectos/equipo2_bitacora2
make test          # Verifica que todo pasa (34 tests)
make gui           # Lanza interfaz web en http://localhost:8000
```

---

## 2. Demo por GUI (recomendado para audiencias no técnicas)

1. Abre **http://localhost:8000**
2. Panel **Control**:
   - Selecciona algoritmo: **AVL Tree** o **Hash Table**
   - Perfil de compañía: p. ej. `Ecommerce_PriceCatalog` (AVL) o `Fintech_SessionCache` (Hash)
   - Click **"Iniciar Auditoría"**
3. Panel **Resultados** (derecha):
   - Verás **matriz de detección** con clasificación VP/TN/FP/FN
   - Cada fila = un mutante o motor sano
   - `VP` = mutante detectado correctamente (True Positive)
   - `TN` = motor sano aprobado correctamente (True Negative)
   - Score de mutación al final (ej. `1.0000` = 100% detección)

**Puntos clave para narrar:**
- "El agente NO ejecuta tests unitarios preescritos. GENERA hipótesis de fallo y las prueba."
- "Los mutantes son versiones con bugs sembrados intencionalmente (umbral AVL relajado, rehash sin redistribuir, delete sin decrementar contador)."
- "El validador formal emite certificados matemáticos, no 'opiniones'."

---

## 3. Demo por CLI (para audiencias técnicas)

### 3.1 Ejecutar matriz completa de martes

```bash
python -m pytest tests/test_mutants_tuesday.py -v -s
```
Genera `logs/detection_matrix.json` con reporte completo.

### 3.2 Ejecutar un mutante específico

```python
from agent.loop.audit_loop import AuditLoop
from agent.schemas.hypothesis import AlgorithmTarget
from mutants.catalog import TUESDAY_MUTANTS
from agent.logger import AuditLogger

# M3: AVL con umbral relajado (|FB| > 2 en vez de > 1)
mutant = TUESDAY_MUTANTS[2].factory()  # M3
logger = AuditLogger()

loop = AuditLoop(
    target=AlgorithmTarget.BST,
    instance_factory=lambda: mutant,
    is_mutant=True,
    mutant_id="M3",
    min_iterations=2,
    max_iterations=3,
    logger=logger,
    verbose=True
)

report = loop.run()
print(f"Resumen: {report.summary}")
print(f"Hallazgos: {len(report.findings)}")
for f in report.findings:
    print(f"  - {f.expected_behavior}")
    print(f"    Contraejemplo: {f.counterexample}")
```

### 3.3 Ver certificado formal crudo

```python
from validators.bst_validator import BSTValidator
from algorithms.reference_structures import AVLTree

# Árbol sano
tree = AVLTree()
for k in [10, 5, 15, 3, 7, 12, 17]:
    tree.insert(k)

cert = BSTValidator.validate(tree)
print(cert.summary())
print(f"Válido: {cert.is_valid}")
print(f"Violaciones: {cert.violations}")

# Mutante M3
from mutants.mut_avl_wrong_threshold import MutantAVLWrongThreshold
mutant = MutantAVLWrongThreshold()
for k in [10, 5, 15, 3, 7, 12, 17]:
    mutant.insert(k)

cert = BSTValidator.validate(mutant)
print(cert.summary())
print(f"Violaciones: {cert.violations}")
```

---

## 4. Demostrar "ingesta de algoritmo arbitrario"

El agente puede auditar **cualquier implementación** que exponga la interfaz esperada:

```python
# Tu implementación personalizada
class MiHashTable:
    def __init__(self, initial_capacity=8, max_load_factor=0.75):
        self._table = [None] * initial_capacity
        self._size = 0
        self._capacity = initial_capacity
        self._max_load_factor = max_load_factor
    
    def put(self, key, value): ...
    def get(self, key): ...
    def delete(self, key): ...
    # + inspect_state() opcional

# Auditarla
from agent.loop.audit_loop import AuditLoop
from agent.schemas.hypothesis import AlgorithmTarget

loop = AuditLoop(
    target=AlgorithmTarget.HASH_TABLE,
    instance_factory=lambda: MiHashTable(),
    is_mutant=False,
    min_iterations=3,
    max_iterations=5,
)
report = loop.run()
print(report.summary)
```

**Interfaz requerida:**
| Algoritmo | Métodos mínimos |
|-----------|-----------------|
| Hash Table | `put(k,v)`, `get(k)`, `delete(k)`, `inspect_state()` |
| BST/AVL | `insert(k)`, `search(k)`, `delete(k)`, `inspect_state()` |

---

## 5. Scripts listos para demo

| Script | Qué hace |
|--------|----------|
| `make test` | Suite completa (34 tests) |
| `make gui` | Web UI en :8000 |
| `python -m pytest tests/test_mutants_tuesday.py -v` | Matriz martes con JSON |
| `python -m pytest tests/test_mutants_matrix.py -v` | 6 mutantes matriz extendida |
| `python -m pytest tests/test_validators_pos.py -v` | Validadores en motores sanos |
| `python -m pytest tests/test_validators_neg.py -v` | Validadores detectan bugs inyectados |

---

## 6. Preguntas frecuentes de la demo

**P: ¿Esto usa IA/LLM?**  
R: No. Es **generación programática determinista** de hipótesis + validación formal con certificados Pydantic. El LLM solo sirve para *explicar* resultados si se quiere.

**P: ¿Cómo agrego mi propio algoritmo?**  
R: Implementa la interfaz (tabla arriba) y pásala a `AuditLoop(instance_factory=lambda: MiAlgoritmo())`.

**P: ¿Qué son los "mutantes"?**  
R: Versiones con **bugs sembrados intencionalmente** para verificar que el auditor los detecta (mutation testing clásico).

**P: ¿El validador es "IA"?**  
R: No. Es código determinista que recorre la estructura y verifica invariantes matemáticas (orden BST, balance AVL, integridad hash, contadores, punteros padre).

**P: ¿Puedo ver el certificado crudo?**  
R: Sí, `BSTValidator.validate(tree)` o `HashValidator.validate(table)` retornan objetos Pydantic serializables.

---

## 7. Checklist pre-demo

- [ ] `make test` → 34 passed
- [ ] `make gui` → http://localhost:8000 carga
- [ ] Probar un audit en GUI → matriz aparece en panel derecho
- [ ] Tener `logs/detection_matrix.json` como backup
- [ ] Saber explicar: Generator/Executor/Evaluator + determinista + certificados formales

---

## 8. Un-liner para la audiencia

> "Este auditor **no adivina**: genera hipótesis de fallo por reglas, las ejecuta en sandbox y emite **certificados matemáticos verificables** (Pydantic) que dicen exactamente qué invariante rompió el código — sin falsos positivos, sin alucinaciones."