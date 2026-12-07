# Bitácora Final Consolidada - Hitos Producto 2 y 3 (4 de Diciembre de 2026)

**Proyecto:** Agente de Auditoría Algorítmica Asistido por IA (Grupo 2: Búsqueda)  
**Equipo:** Equipo 2  
**Repositorio Oficial:** `equipo2_bitacora2`  
**Entorno de Ejecución:** Python 3.15.2 (Virtualenv), macOS / Linux x86_64/arm64  
**Comando Único de Reproducibilidad:** `make all` o `./run_all.sh`

---

## 1. Evolución del Proyecto y Registro de Decisiones de Ingeniería

A lo largo del desarrollo del proyecto, el equipo transitó desde un prototipo preliminar hacia un sistema de grado de producción caracterizado por la integración de 6 componentes de ingeniería de agentes y certificación formal determinista.

### 1.1 Cronología de Iteraciones
1. **Iteración 1 (25-28 Noviembre): Fundamentos y Algoritmos Base**
   - Implementación de `ChainingHashTable` con rehash dinámico (duplicación al superar $\alpha > 0.75$) y listas enlazadas manuales.
   - Implementación de `BinarySearchTree` con soporte para inserción, búsqueda, borrado completo en 3 casos y cálculo de altura iterativo por niveles con guardas contra ciclos.
2. **Iteración 2 (29-30 Noviembre): Certificación Formal y Pruebas Negativas**
   - Construcción de `HashValidator` y `BSTValidator` con generación de `VerificationCertificate`.
   - Adición de $\ge 4$ pruebas negativas por validador en `tests/test_validators_neg.py` para demostrar falsabilidad y robustez frente a estados corruptos.
3. **Iteración 3 (30 Noviembre): Sembrado de Mutantes y Matriz de Detección**
   - Diseño del banco de 6 mutantes: 3 para Tabla Hash (M1 colapso, M2 pérdida en rehash, M3 ruptura de cadena) y 3 para BST (M4 violación de orden, M5 error de sucesor, M6 error sutil de altura).
   - Verificación de la tasa de detección del 100% de los mutantes a nivel del sistema (6/6 eliminados).
4. **Iteración 4 (1-2 Diciembre): Arquitectura del Agente en 6 Componentes**
   - Desacoplamiento de la carpeta `agent/` en 6 submódulos: `context`, `prompts`, `loop`, `tools`, `memory` y `schemas`.
   - Implementación del ciclo GEE (Generador - Ejecutor - Evaluador) con memoria episódica y de trabajo.
5. **Iteración 5 (3-4 Diciembre): Benchmarks Estadísticos y Cierre de Expediente**
   - Generación de datos reproducibles con mediana e IQR para familias uniforme, ordenada y de colisión masiva.
   - Redacción del informe técnico final, bitácora y diapositivas de defensa.

---

## 2. Los 6 Pilares de Ingeniería del Agente (`agent/`)

El agente no es un LLM autónomo no regulado, sino una arquitectura deliberadamente estructurada donde el modelo de lenguaje actúa como formulador de hipótesis y el evaluador lógico actúa como juez estricto:

```text
agent/
├── context/       -> algorithm_specs.py (invariantes teóricos), context_builder.py
├── prompts/       -> system_prompts.py, hypothesis_prompts.py, mutation_prompts.py
├── loop/          -> audit_loop.py (orquestador del ciclo GEE), stopping_criteria.py
├── tools/         -> base_tool.py, sandbox_runner.py, validator_tool.py, differential_tool.py
├── memory/        -> working_memory.py, hypothesis_tracker.py, audit_evidence_store.py
└── schemas/       -> hypothesis.py, execution.py, verification.py, audit_report.py
```

### 2.1 Criterios Formales de Parada (`StoppingCriteria`)
Para garantizar la terminación y documentar el refinamiento de hipótesis, el bucle evalúa 5 reglas formales en cada iteración:
1. **Mínimo de iteraciones:** Siempre ejecuta al menos 2 iteraciones documentadas.
2. **Límite de tiempo:** Parada de emergencia si el ciclo excede 30 segundos.
3. **Refutación confirmada:** En mutantes, el hallazgo de un contraejemplo verificado permite registrar la violación.
4. **Límite máximo de iteraciones:** Parada al alcanzar el presupuesto configurado (por defecto 3 a 5).
5. **Convergencia de certificados:** En código sano, 2 certificados consecutivos sin violación confirman la corrección del software.

---

## 3. Matriz de Confusión y Eficacia de Detección

### 3.1 Resultados Obtenidos
Al ejecutar el agente auditor sobre el banco de referencia y los 6 mutantes (`python audit_runner.py`), se obtuvieron las siguientes métricas:

| Métrica | Nivel Iteración | Nivel Mutante (Sistema) |
| :--- | :---: | :---: |
| **Verdaderos Positivos (VP)** | 11 | 6 |
| **Falsos Positivos (FP)** | 0 | 0 |
| **Falsos Negativos (FN)** | 7 | 0 |
| **Verdaderos Negativos (VN)** | 2 | 2 |
| **Precisión ($\frac{VP}{VP+FP}$)** | **100.0%** | **100.0%** |
| **Exhaustividad / Recall ($\frac{VP}{VP+FN}$)** | **61.1%** | **100.0%** |

*Nota explicativa sobre las métricas:*  
A nivel de iteraciones individuales, algunos mutantes específicos (como M6, que solo falla en la cota de altura de árboles unilaterales) pasan las pruebas de orden e inserción estándar (iteraciones 1 y 2) y son refutados de manera certera en la iteración 3. Esto refleja fielmente la necesidad de múltiples iteraciones para explorar distintas propiedades algorítmicas. A nivel de dictamen de auditoría global, **el 100% de los mutantes fueron detectados y neutralizados sin ningún falso positivo en código sano**.

---

## 4. Análisis Experimental y Hallazgos de Desempeño

El estudio de desempeño en `experiments/` evaluó $N \in [100, 500, 1000, 2000, 4000]$ con 5 réplicas independientes por condición:

1. **Tabla Hash (`ChainingHashTable`):**
   - En datos uniformes, la inserción promedio se mantuvo en $O(1)$ amortizado, manteniendo el factor de carga bajo control mediante rehash dinámico.
   - En presencia de colisiones adversarias deliberadas, la búsqueda e inserción degradaron a $O(n)$, demostrando la necesidad de funciones de hash criptográficamente robustas o universales en entornos no confiables.
2. **Árbol de Búsqueda Binaria (`BinarySearchTree`):**
   - En entradas aleatorias uniformes, la altura se mantuvo próxima a $O(\log n)$, con tiempos de inserción acumulados de $3.16$ ms para $N=4000$.
   - En la familia patológica ordenada ($1, 2, \dots, n$), el árbol degeneró completamente en una lista enlazada unilineal ($h = n$). El tiempo acumulado de inserción escaló cuadráticamente a $192.75$ ms ($O(n^2)$), validando de forma rigurosa la teoría asintótica clásica.

---

## 5. Trazabilidad Ética y Semáforo de Asistencia de IA

El equipo documentó todas las interacciones con IA en `logs/ia_registry.md`. La supervisión humana se aplicó en:
- Validación de que los validadores no contengan puertas traseras que favorezcan a los mutantes.
- Comprobación manual de que los contraejemplos generados por el evaluador sean matemáticamente reproducibles fuera del entorno del agente.
- Redacción crítica de los informes y defensa técnica.

---

## 6. Verificación de Artefactos de Entrega
- [x] Comando único ejecutable: `make all` y `bash run_all.sh`.
- [x] Suite de pruebas deterministas completa: 33 pruebas aprobadas en Pytest.
- [x] Matriz de detección formal con 6 mutantes.
- [x] Banco de datos y gráficas generadas en `experiments/plots/`.
- [x] Registro JSONL de auditoría en `logs/audit_events.jsonl`.
- [x] Expediente técnico completo e informe de proyecto.
