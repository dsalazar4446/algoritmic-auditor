# Especificación Técnica: Agente de Auditoría Algorítmica (Grupo 2: Búsqueda)

## 1. Resumen Ejecutivo
Desarrollo de un agente inteligente capaz de auditar la corrección, invariantes, casos límite y complejidad de algoritmos de búsqueda:
- **Núcleo de auditoría profunda:** Tabla Hash con resolución de colisiones por encadenamiento (*Chaining Hash Table*) y Árbol de Búsqueda Binaria (*Binary Search Tree - BST*).
- **Algoritmo de contraste / comparación:** Árbol AVL / B+ (heredados de Bitácora 2 Parte 1).

## 2. Requisitos Funcionales

### RF-01: Arquitectura del Agente (GEE)
El agente debe estructurarse en 6 pilares dentro de `agent/`:
- `agent/context/`: Especificaciones formales del algoritmo, invariantes y cotas matemáticas.
- `agent/prompts/`: Catálogo de prompts estructurados y versionados.
- `agent/loop/`: Orquestador del ciclo `proponer -> ejecutar -> verificar -> corregir` con al menos 2 iteraciones y criterios formales de parada.
- `agent/tools/`: Herramientas de ejecución aislada (sandbox con timeout) y runners de validación.
- `agent/memory/`: Memoria de trabajo (estado actual) y registro de hipótesis/contraejemplos.
- `agent/schemas/`: Esquemas de datos Pydantic para I/O garantizado.

### RF-02: Implementación de Algoritmos Canónicos (`algorithms/`)
- `hash_table.py`: Tabla Hash con resolución de colisiones mediante listas enlazadas, factor de carga $\alpha$ dinámico y rehash.
- `bst.py`: Árbol de búsqueda binaria con inserción, búsqueda, eliminación (3 casos) y cálculo de altura.

### RF-03: Validadores y Certificados Deterministas (`validators/`)
- `hash_validator.py`: Validador determinista que verifica:
  1. Consistencia entre conteo real de elementos y `size`.
  2. Distribución uniforme del hash y ausencia de bucles espurios.
  3. Factor de carga menor o igual al umbral estipulado ($\alpha \le \alpha_{max}$).
- `bst_validator.py`: Validador determinista que verifica:
  1. Invariante BST estricto: $\forall k_L \in Subtree_{izq}, k_L < k_{nodo} < \forall k_R \in Subtree_{der}$.
  2. Aciclicidad y conectividad del árbol.
  3. Consistencia de punteros padre-hijo.
- Pruebas negativas: Al menos 4 pruebas negativas obligatorias por validador en `tests/test_validators_neg.py` que demuestren que salidas alteradas son rechazadas.

### RF-04: Banco de Mutantes (`mutants/`)
Creación de un banco de al menos 6 mutantes con errores sembrados:
- M1 (`hash_table_m1_hash.py`): Función hash que colapsa colisiones o módulo incorrecto.
- M2 (`hash_table_m2_rehash.py`): Rehash omite elementos durante la duplicación de capacidad.
- M3 (`hash_table_m3_delete.py`): Borrado en lista enlazada deja enlaces rotos / pierde nodos sucesores.
- M4 (`bst_m1_property.py`): Inserción errónea que admite claves violando la propiedad de orden.
- M5 (`bst_m2_successor.py`): Borrado de nodo con dos hijos localiza un sucesor incorrecto o no reasigna punteros.
- M6 (`bst_m3_subtle_edge.py`): Error sutil de límite/frontera en altura o caso de clave nula/duplicada.

### RF-05: Suite de Pruebas y Matriz de Detección (`tests/`)
- Pruebas basadas en propiedades con `Hypothesis` (`tests/test_hypothesis.py`).
- Pruebas diferenciales contra estructuras de referencia de Python (`dict`, `bisect`).
- Matriz de detección de mutantes que clasifique: Verdaderos Positivos (VP), Falsos Positivos (FP), Falsos Negativos (FN).

### RF-06: Estudio Experimental (`experiments/`)
- Evaluación con familias de datos: aleatorias uniformes, ordenadas y patológicas/adversarias.
- Tamaños crecientes $n$, múltiples repeticiones, medición de mediana y rango intercuartílico (IQR).
- Gráficas de rendimiento comparativo.

### RF-07: Trazabilidad y Trazas JSONL (`logs/`)
- Emisión de `audit_events.jsonl` con timestamps, semillas, commits, comandos y certificados.
- Registro ético de uso de IA en `logs/ia_registry.md`.

## 3. Requisitos No Funcionales
- **RNF-01 (Reproducibilidad):** `make all` o `bash run_all.sh` debe ejecutar todo el pipeline desde un clon limpio.
- **RNF-02 (Aislamiento):** Las ejecuciones del agente se realizan sin acceso a red y con control de timeout/memoria.
- **RNF-03 (Determinismo):** Validadores basados en reglas matemáticas y certificados lógicos, no en inferencias probabilísticas.
