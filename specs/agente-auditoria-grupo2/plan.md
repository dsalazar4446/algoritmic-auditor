# Implementation Plan: Agente de Auditoría Algorítmica (Grupo 2: Búsqueda)

## Metadata
- **Feature**: Agente de Auditoría Algorítmica - Grupo 2 (Búsqueda)
- **Version**: 1.0.0
- **Date**: 2026-11-30
- **Status**: Approved
- **Spec Reference**: `specs/agente-auditoria-grupo2/spec.md`
- **Target Release**: Producto 1 (2026-12-01) y Producto 2/3 (2026-12-04)

---

## 1. Contexto & Objetivos
El proyecto integrador de la Maestría en Tecnologías de la Información (UNEG) exige desarrollar un sistema de auditoría algorítmica sobre el **Grupo 2: Búsqueda** (Tabla Hash con Encadenamiento y Árbol de Búsqueda Binaria - BST).

### Principio Rector
> "La IA puede proponer y acelerar la búsqueda; la evidencia verificable y el juicio académico del maestrante determinan qué se acepta."

### Objetivos Clave
1. Implementar los algoritmos de referencia canónicos (Tabla Hash y BST).
2. Construir un agente inteligente estructurado en **6 componentes de ingeniería**: Contexto, Prompts, Bucle Causal, Herramientas Aisladas, Memoria de Trabajo y Esquemas de Datos (Pydantic).
3. Desarrollar validadores deterministas independientes con certificados matemáticos y al menos 4 pruebas negativas por validador.
4. Diseñar un banco de $\ge 6$ mutantes y generar una matriz de detección (VP, FP, FN).
5. Ejecutar experimentación rigurosa con familias aleatorias, ordenadas y adversarias (mediana + dispersión).
6. Garantizar reproducibilidad completa mediante comando único (`make all` o `bash run_all.sh`).

---

## 2. Arquitectura & Decisiones Técnicas

### 2.1 Patrón Generador-Ejecutor-Evaluador (GEE) con Bucle Causal
```
   [Contexto + Especificaciones]
                 │
                 ▼
          ┌─────────────┐
          │  GENERADOR  │ ◄─────── (Refinamiento / Feedback)
          └──────┬──────┘                    ▲
                 │ (Hipótesis + Esquema)     │
                 ▼                           │
          ┌─────────────┐                    │
          │  EJECUTOR   │                    │
          │  (Sandbox)  │                    │
          └──────┬──────┘                    │
                 │ (Salida de Ejecución)     │
                 ▼                           │
          ┌─────────────┐                    │
          │  EVALUADOR  │ ── [No Concluyente]┘
          │ (Validador) │
          └──────┬──────┘
                 │ (Certificado / Veredicto)
                 ▼
       [Memoria + Log JSONL]
```

### 2.2 Desglose de los 6 Pilares de `agent/`
1. **Contexto (`agent/context/`):**
   - `algorithm_specs.py`: Reglas teóricas (ej. $\alpha = n/m \le 0.75$, propiedad BST $L < root < R$).
   - `context_builder.py`: Inyecta el estado actual y restricciones operativas al modelo.
2. **Prompts (`agent/prompts/`):**
   - `system_prompts.py`: Directrices éticas, rol de auditor adversario y restricciones de formato.
   - `hypothesis_prompts.py`: Plantillas para formulación de invariantes y casos de frontera.
   - `mutation_prompts.py`: Generación de contraejemplos dirigidos a mutaciones.
3. **Lógica del Bucle (`agent/loop/`):**
   - `audit_loop.py`: Coordinador del ciclo `Proponer -> Ejecutar -> Verificar -> Corregir` ($\ge 2$ iteraciones).
   - `stopping_criteria.py`: Parada por refutación confirmada, convergencia de certificados o presupuesto agotado.
4. **Tools (`agent/tools/`):**
   - `sandbox_runner.py`: Ejecución en subproceso con `timeout` y aislamiento de entorno.
   - `validator_tool.py`: Enlace con `validators/` para emisión de certificados deterministas.
   - `differential_tool.py`: Comparador de comportamiento contra referencias estándar (`dict`, `bisect`).
5. **Memoria (`agent/memory/`):**
   - `working_memory.py`: Buffer de trabajo de la iteración actual.
   - `hypothesis_tracker.py`: Seguimiento del ciclo de vida de hipótesis (formulada, refutada, certificada).
   - `audit_evidence_store.py`: Registro de contraejemplos mínimos reproducibles.
6. **Esquemas (`agent/schemas/`):**
   - `hypothesis.py`: Modelos Pydantic para hipótesis algorítmicas estructuradas.
   - `execution.py`: Modelos de ejecución, entradas y salidas capturadas.
   - `verification.py`: Certificados, veredictos de validador y diagnóstico de fallos.
   - `audit_report.py`: Estructura del informe consolidado de auditoría.

---

## 3. Fases de Implementación & Tareas Atómicas

### Fase 1: Andamiaje y Entorno (Prioridad Inmediata - Producto 1)
- [ ] **T1.1**: Configurar `requirements.txt` con versiones fijadas (`pydantic>=2.0`, `pytest>=8.0`, `hypothesis>=6.0`, `matplotlib>=3.8`, `tabulate>=0.9`).
- [ ] **T1.2**: Implementar `Makefile` y `run_all.sh` con targets: `all`, `test`, `audit`, `benchmarks`, `clean`.
- [ ] **T1.3**: Crear `README.md` formal con objetivos, instrucciones de instalación, comando único y declaración de nivel de IA (Nivel B).
- [ ] **T1.4**: Inicializar estructura de paquetes en `agent/` (los 6 submódulos con `__init__.py`).

### Fase 2: Implementación de Algoritmos Canónicos (`algorithms/`)
- [ ] **T2.1**: Implementar `algorithms/hash_table.py`:
  - Resolución de colisiones por encadenamiento con nodos `HashNode`.
  - Factor de carga dinámico $\alpha = n / m$ con rehash automático al superar $0.75$.
  - Métodos: `put(key, val)`, `get(key)`, `delete(key)`, `contains(key)`, `load_factor()`.
- [ ] **T2.2**: Implementar `algorithms/bst.py`:
  - Clase `BSTNode` y `BinarySearchTree`.
  - Inserción recursiva/iterativa garantizando orden estricto.
  - Búsqueda y eliminación en los 3 casos canónicos (nodo hoja, 1 hijo, 2 hijos con sucesor in-order).
  - Métodos utilitarios: `height()`, `inorder()`, `is_empty()`.
- [ ] **T2.3**: Pruebas unitarias básicas en `tests/test_algorithms.py`.

### Fase 3: Validadores Deterministas & Pruebas Negativas (`validators/`)
- [ ] **T3.1**: Implementar `validators/hash_validator.py`:
  - Verificación de conteo real recorriendo todas las listas enlazadas vs. `size` interno.
  - Verificación de que ninguna clave colapsa en un índice inválido ($0 \le h < capacity$).
  - Emisión de certificado `HashCertificate` con firma determinista.
- [ ] **T3.2**: Implementar `validators/bst_validator.py`:
  - Verificación de la propiedad BST con cotas $(-\infty, +\infty)$ en $O(n)$.
  - Verificación de aciclicidad (conjunto de visitados) y consistencia de altura.
  - Emisión de certificado `BSTCertificate`.
- [ ] **T3.3**: Diseñar suite de **pruebas negativas obligatorias** (`tests/test_validators_neg.py`):
  - $\ge 4$ pruebas negativas para `HashValidator` (factor de carga alterado, conteo falso, enlace roto, clave perdida).
  - $\ge 4$ pruebas negativas para `BSTValidator` (hijo izquierdo mayor que raíz, ciclo en puntero, sucesor incorrecto, clave duplicada ilegal).

### Fase 4: Banco de Mutantes & Matriz de Detección (`mutants/`)
- [ ] **T4.1**: Sembrar Mutantes de Tabla Hash:
  - `mutants/hash_table_m1_hash.py`: Hash constante / módulo fijo que genera colapso artificial.
  - `mutants/hash_table_m2_rehash.py`: Rehash duplica capacidad pero pierde elementos en la migración.
  - `mutants/hash_table_m3_delete.py`: Borrado de nodo intermedio rompe el puntero `next` de la lista.
- [ ] **T4.2**: Sembrar Mutantes de BST:
  - `mutants/bst_m1_property.py`: Inserción asigna al hijo incorrecto cuando $key == parent.key$ o en inversión de signo.
  - `mutants/bst_m2_successor.py`: Borrado con 2 hijos toma el predecesor en lugar del sucesor o no desenlaza al sucesor.
  - `mutants/bst_m3_subtle_edge.py` (Error sutil): Error de condición de frontera en altura o búsqueda de clave vacía/nula.
- [ ] **T4.3**: Implementar `tests/test_mutants_matrix.py` para ejecutar validadores sobre el banco y computar la **Matriz de Confusión** (VP, FP, FN).

### Fase 5: Implementación de los 6 Pilares del Agente (`agent/`)
- [ ] **T5.1**: `agent/schemas/`: Modelos Pydantic (`HypothesisSchema`, `ExecutionResult`, `VerificationVerdict`, `AuditSummary`).
- [ ] **T5.2**: `agent/context/`: Especificaciones de Hash y BST (`algorithm_specs.py`) y constructor de contexto (`context_builder.py`).
- [ ] **T5.3**: `agent/prompts/`: Definición de plantillas estructuradas de prompts (`system_prompts.py`, `hypothesis_prompts.py`, `mutation_prompts.py`).
- [ ] **T5.4**: `agent/tools/`: Implementar `sandbox_runner.py` con subproceso y timeout, y `validator_tool.py`.
- [ ] **T5.5**: `agent/memory/`: Implementar memoria de trabajo (`working_memory.py`) e historial de hipótesis (`hypothesis_tracker.py`).
- [ ] **T5.6**: `agent/loop/`: Implementar el bucle causal `audit_loop.py` garantizando al menos 2 ciclos iterativos y criterios de parada en `stopping_criteria.py`.
- [ ] **T5.7**: Fachadas `generator.py`, `executor.py`, `evaluator.py` y registrador JSONL `logger.py`.

### Fase 6: Pruebas Basadas en Propiedades y Pruebas Diferenciales (`tests/`)
- [ ] **T6.1**: Implementar `tests/test_hypothesis.py`:
  - Propiedad de idempotencia en inserción de clave existente.
  - Propiedad de orden in-order estrictamente monótono creciente en BST.
  - Conservación de elementos: todo elemento insertado y no borrado debe ser recuperable.
- [ ] **T6.2**: Implementar `tests/test_differential.py`:
  - Pruebas diferenciales cruzando `HashTable` contra `dict` de Python.
  - Pruebas diferenciales cruzando `BST` contra ordenamiento canónico `sorted()`.

### Fase 7: Estudio Experimental y Generación de Gráficas (`experiments/`)
- [ ] **T7.1**: Implementar generadores de familias de datos en `experiments/run_benchmarks.py`:
  - Familia aleatoria uniforme ($n \in [10^2, 10^5]$).
  - Familia ordenada (peor caso para BST no balanceado $\to O(n)$).
  - Familia patológica/adversaria (claves con hash idéntico $\to O(n)$ en Hash Table).
- [ ] **T7.2**: Recolectar métricas con semillas fijas, repeticiones ($k \ge 30$), cálculo de mediana y dispersión (IQR).
- [ ] **T7.3**: Implementar `experiments/plot_results.py` para generar gráficas de inserción, búsqueda y borrado en `assets/`.

### Fase 8: Bitácora, Expediente Técnico y Entregables Finales
- [ ] **T8.1**: Consolidar `bitacora/avance_dic01.md` (Producto 1) y `bitacora/bitacora_final.md` (Producto 2).
- [ ] **T8.2**: Documentar caso real de afirmación falsa/no verificable producida por la IA y su rechazo por el validador (Requisito 6).
- [ ] **T8.3**: Redactar informe final (máx 12 páginas) en `report/informe.pdf` cubriendo: introducción, marco algorítmico, arquitectura del agente, validadores, mutantes, experimentos y juicio humano.
- [ ] **T8.4**: Preparar diapositivas de la defensa (máx 5 diapositivas) y video de respaldo de ejecución.

---

## 4. Estrategia de Testing & Validación

| Nivel de Prueba | Ubicación | Herramienta | Objetivo |
| :--- | :--- | :--- | :--- |
| **Unitarias** | `tests/test_algorithms.py` | `pytest` | Validar funcionalidad correcta de Hash Table y BST |
| **Positivas** | `tests/test_validators_pos.py` | `pytest` | Verificar que validadores aprueban código sano |
| **Negativas** | `tests/test_validators_neg.py` | `pytest` | Rechazar al menos 4 estados corruptos por validador |
| **Propiedades (PBT)** | `tests/test_hypothesis.py` | `Hypothesis` | Refutar invariantes mediante fuzzer determinista |
| **Diferenciales** | `tests/test_differential.py` | `pytest` | Contrastar salidas contra `dict` y `sorted` |
| **Mutantes** | `tests/test_mutants_matrix.py` | Runner propio | Calcular tasa de detección (VP, FP, FN) |
| **Agente (E2E)** | `tests/test_agent_e2e.py` | `pytest` | Verificar que el bucle de 2 iteraciones produce dictamen |

---

## 5. Riesgos & Mitigaciones

| Riesgo | Probabilidad | Impacto | Mitigación Técnica |
| :--- | :---: | :---: | :--- |
| **Alucinación del Agente en Veredicto** | Alta | Crítico | Principio I: El evaluador solo acepta resultados respaldados por certificados deterministas emitidos por código Python verificado. |
| **Bucle Infinito en Mutante** | Media | Alto | `agent/tools/sandbox_runner.py` ejecuta cada prueba con un timeout de 2.0 segundos mediante `subprocess`. |
| **BST Degenera en Lista Enlazada ($O(n)$)** | Alta | Medio | En el diseño experimental se aísla la familia ordenada y se contrasta explícitamente con la familia aleatoria y contra AVL (Bitácora 2 Parte 1). |
| **Inconsistencias en Reproducibilidad** | Media | Alto | Fijar todas las semillas (`seed=42`) en `random`, `numpy` y `Hypothesis`; automatizar clon limpio en `run_all.sh`. |
| **Falso Positivo en Detección de Mutante** | Baja | Medio | La matriz de detección clasifica explícitamente FP y FN, documentando las limitaciones del validador en la bitácora. |

---

## 6. Criterios de Aceptación (Checklist)

### Producto 1 (Martes 1 de Diciembre)
- [ ] Repositorio accesible con commit `v0.1-parte1`.
- [ ] Comando único funcional (`bash run_all.sh` o `make all`).
- [ ] $\ge 2$ validadores funcionando (`HashValidator` y `BSTValidator`).
- [ ] Cada validador cuenta con $\ge 4$ pruebas negativas verificadas.
- [ ] Al menos 3 mutantes implementados y detectados.
- [ ] Al menos 1 ciclo completo del agente registrado en `logs/audit_events.jsonl`.
- [ ] Medición preliminar documentada con ambiente y semillas.
- [ ] Registro inicial de IA (semáforo verde/ámbar/rojo) y declaración de nivel de IA.
- [ ] Presentación de 5 diapositivas lista para la exposición de 10 min.

### Producto 2 & 3 (Viernes 4 de Diciembre)
- [ ] Repositorio con etiqueta `v1.0-final` reproducible desde clon limpio.
- [ ] Banco de al menos 6 mutantes evaluados con matriz de detección completa (VP, FP, FN).
- [ ] Pruebas completas: `pytest`, `Hypothesis`, diferenciales y validadores.
- [ ] Experimentos con tamaños crecientes, familias aleatorias y adversarias (mediana y dispersión).
- [ ] Caso documentado de afirmación falsa/no verificable de la IA rechazada por el sistema.
- [ ] Bitácora consolidada en `bitacora/bitacora_final.md`.
- [ ] Informe técnico PDF (máx 12 páginas) en `report/informe.pdf`.
- [ ] Video breve de respaldo grabado.
- [ ] Diapositivas para defensa final.
