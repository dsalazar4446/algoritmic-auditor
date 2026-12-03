# Sistema de Auditoría Algorítmica con Certificación Formal y Agentes Inteligentes

**Grupo 2: Algoritmos y Estructuras de Búsqueda**  
**Proyecto:** Agente de Auditoría Algorítmica (Chaining Hash Table & Binary Search Tree)  
**Institución / Equipo:** Equipo 2  
**Fecha:** Diciembre de 2026  
**Declaración Ética:** Nivel B / Semáforo Verde (Asistido con Verificación Determinista Obligatoria)

---

## 1. Descripción del Proyecto

Este repositorio contiene la implementación y el banco de evaluación formal de un **Agente de Auditoría Algorítmica** basado en el patrón **Generador - Ejecutor - Evaluador (GEE)**. El sistema audita la corrección funcional, los invariantes lógicos y las cotas asintóticas de dos estructuras fundamentales:
- **Tabla Hash con Resolución de Colisiones por Encadenamiento (`ChainingHashTable`):** Dispersión modular, factor de carga controlado ($\alpha \le 0.75$), rehash dinámico y cadenas de colisión en listas enlazadas.
- **Árbol de Búsqueda Binaria (`BinarySearchTree`):** Invariante estricto de orden BST, completitud de punteros padre-hijo, aciclicidad, altura balanceada vs. degenerada y eliminación formal en 3 casos (incluyendo sustitución por sucesor in-order).

### Principio Fundamental: Cero Tolerancia a Alucinaciones
El modelo inteligente genera hipótesis falsables y secuencias adversarias de prueba, pero **ningún resultado es aceptado sin un certificado lógico determinista** emitido por validadores independientes (`validators/`).

---

## 2. Ejecución Rápida y Comando Único (Reproducibilidad Total)

Para clonar y reproducir **toda la suite** (configuración de entorno virtual, instalación de dependencias, 33 pruebas de Pytest, ejecución del agente sobre sanos y mutantes, benchmarks y generación de gráficas) en un solo paso:

```bash
# Opción 1: Mediante Makefile
make all

# Opción 2: Mediante script Bash autocontenido
bash run_all.sh
```

### Comandos Individuales (Make):
```bash
make test         # Ejecuta la suite de pruebas Pytest + Hypothesis (33 pruebas)
make audit        # Ejecuta el bucle de auditoría del agente (audit_runner.py)
make experiments  # Ejecuta benchmarks estadísticos y genera gráficas en experiments/plots/
make clean        # Limpia archivos temporales y cachés
```

---

## 3. Pruebas Interactivas del Agente Auditor

El ejecutor maestro (`audit_runner.py`) ofrece opciones CLI avanzadas para inspeccionar el razonamiento del agente:

```bash
# Ejecutar auditoría sobre todos los objetivos (sanos + 6 mutantes)
./venv/bin/python audit_runner.py

# Ver la traza paso a paso del ciclo GEE (Proponer -> Ejecutar -> Verificar -> Refinar)
./venv/bin/python audit_runner.py --verbose

# Auditar únicamente un objetivo específico:
./venv/bin/python audit_runner.py --target bst --verbose    # Solo BST de referencia y mutantes BST
./venv/bin/python audit_runner.py --target hash --verbose   # Solo Tabla Hash de referencia y mutantes Hash
./venv/bin/python audit_runner.py --target m1              # Solo Mutante 1 (Colapso de Hash)
./venv/bin/python audit_runner.py --target m6 --verbose    # Solo Mutante 6 (Error sutil de altura)
```

---

## 4. Arquitectura del Agente en 6 Componentes (`agent/`)

El agente desacopla sus responsabilidades en 6 pilares de ingeniería:

```text
agent/
├── context/       # 1. Especificaciones formales, cotas e invariantes teóricos (algorithm_specs.py)
├── prompts/       # 2. Catálogo de prompts tipados y directivas deontológicas estrictas
├── loop/          # 3. Orquestador del ciclo GEE (audit_loop.py) y criterios formales de parada
├── tools/         # 4. Sandbox aislado con timeout, oráculos diferenciales y certificadores
├── memory/        # 5. Memoria de trabajo (Short-Term), historial de hipótesis y almacén de evidencias
└── schemas/       # 6. Modelos de datos inmutables y tipados con Pydantic
```

---

## 5. Banco de Mutantes y Matriz de Confusión

Se diseñó un banco de **6 mutantes algorítmicos** para evaluar la sensibilidad del agente:
- **M1 (Hash):** Colapso de función hash (retorna 0 constante).
- **M2 (Hash):** Pérdida de elementos durante el rehash dinámico.
- **M3 (Hash):** Ruptura de lista enlazada al eliminar nodos intermedios.
- **M4 (BST):** Inversión de propiedad de orden BST en inserciones sucesivas.
- **M5 (BST):** Selección incorrecta del sucesor en eliminación de nodos con dos hijos.
- **M6 (BST - Sutil):** Cálculo defectuoso de altura en nodos unilaterales (frontera).

### Resultados Consolidados de Detección:
- **Tasa de Detección de Mutantes a Nivel Sistema:** **100.0%** (6 de 6 mutantes eliminados con contraejemplos matemáticos).
- **Precisión de Validación Determinista:** **100.0%** (0 falsos positivos en implementaciones de referencia).
- **Verdaderos Negativos (VN):** 2 (ChainingHashTable y BinarySearchTree aprobados con convergencia de certificados).

---

## 6. Suite de Pruebas y Validación Formal

La suite en `tests/` consta de **33 pruebas formales** pasando al 100%:
- `test_algorithms.py`: Pruebas funcionales de referencia (inserción, búsqueda, borrado, rehash).
- `test_validators_pos.py`: Pruebas positivas de certificación en estructuras sanas.
- `test_validators_neg.py`: $\ge 4$ pruebas negativas por validador (rechazo garantizado de estados corruptos, ciclos y violaciones de orden).
- `test_hypothesis.py`: Pruebas basadas en propiedades (Property-Based Testing con Hypothesis).
- `test_differential.py`: Pruebas diferenciales contra implementaciones nativas (`dict`, `bisect`).
- `test_mutants_matrix.py`: Verificación unitaria de neutralización de cada mutante.

---

## 7. Estudio Experimental y Gráficas de Rendimiento

Los benchmarks en `experiments/` evalúan tamaños $N \in [100, 500, 1000, 2000, 4000]$ en 3 familias:
1. **Uniforme Aleatoria:** Desempeño promedio ($O(1)$ para Hash, $O(\log n)$ para BST).
2. **Adversaria BST (Ordenada):** Crecimiento cuadrático $O(n^2)$ acumulado ($h = n$) demostrando la degeneración a lista enlazada.
3. **Adversaria Hash (Colisión Masiva):** Degradación a $O(n)$ por saturación de cubeta.

Las figuras generadas con mediana y rango intercuartílico (IQR) se guardan en `experiments/plots/`:
- `comparativa_insercion.png`
- `comparativa_busqueda.png`
- `metricas_estructurales.png`

---

## 8. Estructura Completa del Repositorio

```text
.
├── Makefile                     # Automatización: make all, make test, make audit, make experiments
├── run_all.sh                   # Script de ejecución única desde clon limpio
├── requirements.txt             # Dependencias fijadas (pytest, hypothesis, pydantic, matplotlib)
├── pytest.ini                   # Configuración del motor de pruebas
├── audit_runner.py              # CLI maestro del agente auditor con flags --target y --verbose
│
├── agent/                       # Arquitectura en 6 pilares del agente auditor
│   ├── context/                 # Especificaciones formales y contexto algorítmico
│   ├── prompts/                 # Catálogo tipado de prompts
│   ├── loop/                    # Orquestador del bucle GEE y criterios de parada
│   ├── tools/                   # Sandbox runner, oráculos diferenciales y validadores
│   ├── memory/                  # Memoria de trabajo, hipótesis y evidencias
│   └── schemas/                 # Esquemas Pydantic
│
├── algorithms/                  # Implementaciones de referencia
│   ├── hash_table.py            # ChainingHashTable con rehash dinámico
│   └── bst.py                   # BinarySearchTree con 3 casos de borrado y altura iterativa
│
├── mutants/                     # Banco de 6 mutantes algorítmicos
│   ├── hash_table_m1_hash.py    # M1: Colapso de hash
│   ├── hash_table_m2_rehash.py  # M2: Pérdida en rehash
│   ├── hash_table_m3_delete.py  # M3: Cadena rota en delete
│   ├── bst_m1_property.py       # M4: Violación de orden BST
│   ├── bst_m2_successor.py      # M5: Error de sucesor
│   └── bst_m3_subtle_edge.py    # M6: Error sutil de altura
│
├── validators/                  # Validadores lógicos deterministas
│   ├── hash_validator.py        # Validador de cubetas, dispersión y factores de carga
│   └── bst_validator.py         # Validador de invariante BST, aciclicidad y alturas
│
├── tests/                       # Suite de 33 pruebas deterministas
│   ├── test_algorithms.py
│   ├── test_validators_pos.py
│   ├── test_validators_neg.py
│   ├── test_hypothesis.py
│   ├── test_differential.py
│   └── test_mutants_matrix.py
│
├── experiments/                 # Benchmarks reproducibles
│   ├── run_benchmarks.py        # Generador de cargas y mediciones
│   ├── plot_results.py          # Graficación estadística con mediana e IQR
│   ├── data/                    # Datos crudos (JSON/CSV)
│   └── plots/                   # Figuras PNG de alta resolución
│
├── logs/                        # Trazabilidad
│   ├── audit_events.jsonl       # Registro de eventos estructurados de auditoría
│   └── ia_registry.md           # Semáforo ético y registro de decisiones de IA
│
├── bitacora/                    # Bitácoras de avance y consolidadas
│   ├── avance_dic01.md          # Bitácora Producto 1
│   └── bitacora_final.md        # Bitácora consolidada final
│
└── report/                      # Expediente técnico final
    ├── informe.md               # Informe técnico estructurado
    └── slides/                  # Diapositivas de la defensa
```

---

## 9. Registro Ético y Semáforo de IA

El desarrollo de este sistema opera bajo una estricta política deontológica (`logs/ia_registry.md`):
- **Verde (Autorizado):** Generación de hipótesis sintácticas, diseño de pruebas y esquemas Pydantic.
- **Ámbar (Supervisado):** Secuenciación heurística de casos adversarios confirmada en memoria.
- **Rojo (Prohibido):** Asignación de veredictos sin certificado determinista. Cero alucinaciones permitidas.
