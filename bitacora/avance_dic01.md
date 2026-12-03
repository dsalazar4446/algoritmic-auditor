# Bitácora de Avance - Hito Producto 1 (1 de Diciembre de 2026)

**Equipo 2: Algoritmos de Búsqueda**  
**Integrantes:** Equipo 2  
**Repositorio:** `equipo2_bitacora2`  
**Entorno Aislado:** Python 3.15 virtualenv (`./venv`), macOS / Linux x86_64/arm64  
**Comando Único de Verificación:** `make all` o `bash run_all.sh`

---

## 1. Resumen Ejecutivo del Hito

En este primer hito se consolidó la base arquitectónica y funcional del **Agente de Auditoría Algorítmica** para estructuras de datos del Grupo 2 (Búsqueda):
1. **Implementaciones de Referencia:** Tabla Hash con encadenamiento (`algorithms/hash_table.py`) y Árbol de Búsqueda Binaria (`algorithms/bst.py`).
2. **Validadores Deterministas con Certificados:** `HashValidator` y `BSTValidator`, incorporando $\ge 4$ pruebas negativas cada uno para garantizar el rechazo de estados inconsistentes.
3. **Banco Inicial de Mutantes:** 6 mutantes sembrados (superando el requisito mínimo de 3): 3 mutantes de Tabla Hash (M1: Colapso de Hash, M2: Pérdida en Rehash, M3: Cadena Rota en Delete) y 3 mutantes de BST (M4: Violación de Propiedad de Orden, M5: Error de Sucesor en Delete, M6: Error Sutil de Altura en Nodos Unilaterales).
4. **Ciclo Completo del Agente Registrado:** Trazas estructuradas en `logs/audit_events.jsonl` registrando eventos de hipótesis, ejecución, validación y dictamen formal.
5. **Medición Preliminar y Benchmarking:** Protocolo experimental con familias uniforme y adversarias (claves ordenadas para BST y colisiones para Hash), midiendo mediana e intervalo intercuartílico (IQR).

---

## 2. Decisiones de Arquitectura y Diseño

### 2.1 Patrón Generador - Ejecutor - Evaluador (GEE)
Se diseñó el agente dividiendo estrictamente las responsabilidades:
- **Generador (`agent/generator.py`):** Formula hipótesis de corrección e invariantes formales a partir de las especificaciones de contexto (`agent/context/algorithm_specs.py`), generando secuencias de operaciones críticas.
- **Ejecutor (`agent/executor.py` y `agent/tools/sandbox_runner.py`):** Ejecuta las operaciones en un entorno controlado con límite de tiempo, capturando excepciones y métricas de CPU.
- **Evaluador (`agent/evaluator.py`):** Invoca los validadores deterministas (`validators/`), contrasta resultados con oráculos diferenciales y emite veredictos formales (`CONFIRMED` o `REFUTED`).

### 2.2 Política de Tolerancia Cero a Alucinaciones
El evaluador no confía en texto probabilístico ni inferencias libres. Un estado se declara correcto únicamente si existe un `VerificationCertificate` emitido por el validador correspondiente sin violaciones registradas.

---

## 3. Banco de Mutantes Sembrados y Validación Negativa

### 3.1 Validadores y Pruebas Negativas ($\ge 4$ por validador)
- **HashValidator (`tests/test_validators_neg.py`):**
  1. *Negativa 1:* Conteo interno inconsistente (`_size` adulterado).
  2. *Negativa 2:* Elemento colocado en bucket erróneo (infracción de la función hash modular).
  3. *Negativa 3:* Claves duplicadas dentro de la misma cubeta.
  4. *Negativa 4:* Lista enlazada con ciclo infinito dentro de un bucket (detección por punteros visitados).
- **BSTValidator (`tests/test_validators_neg.py`):**
  1. *Negativa 1:* Violación directa de clave en hijo izquierdo ($key \ge root$).
  2. *Negativa 2:* Violación de cota heredada de ancestro superior profundo.
  3. *Negativa 3:* Puntero cíclico entre nodos (árbol no acíclico) con guardia para evitar recursión infinita.
  4. *Negativa 4:* Inconsistencia de puntero padre (`child.parent != expected_parent`).

### 3.2 Matriz de Detección de Mutantes
Todos los mutantes (M1 a M6) fueron ejecutados tanto en pruebas unitarias aisladas (`tests/test_mutants_matrix.py`) como a través del ciclo completo del agente (`audit_runner.py`):
- **M1 (Colapso de Hash):** Detectado por concentración de colisiones y violación de dispersión uniforme.
- **M2 (Pérdida en Rehash):** Detectado por inconsistencia entre tamaño reportado y elementos accesibles.
- **M3 (Cadena Rota en Delete):** Detectado por pérdida de elementos posteriores en la lista enlazada tras borrado intermedio.
- **M4 (Violación Propiedad BST):** Detectado por fallo de la cota $min < key < max$ en recorrido in-order.
- **M5 (Error de Sucesor en Delete):** Detectado por reemplazo por hijo incorrecto en nodos con dos hijos.
- **M6 (Frontera de Altura):** Detectado por discrepancia entre altura reportada y cálculo real en árboles degenerados (unilaterales).

---

## 4. Medición Experimental Preliminar

Se implementó el harness en `experiments/run_benchmarks.py` evaluando $N \in [100, 500, 1000, 2000, 4000]$ con 5 repeticiones por configuración:
- **BST:**
  - Caso promedio (Uniforme): Inserción $O(\log n)$, $N=4000$ toma $\approx 3.16$ ms acumulados.
  - Caso patológico (Claves ordenadas): Degeneración en lista enlazada $O(n)$, $N=4000$ toma $\approx 192.7$ ms (crecimiento cuadrático $O(n^2)$ acumulado).
- **Tabla Hash:**
  - Caso promedio (Uniforme): Factor de carga $\alpha \le 0.75$, tiempo por inserción $O(1)$.
  - Caso patológico (Hash constante): Todas las inserciones van al bucket 0, degradando a lista enlazada $O(n)$ por búsqueda/inserción sin rehash efectivo.

---

## 5. Trazabilidad Ética y Semáforo de IA

Se formalizó en `logs/ia_registry.md` la clasificación semafórica:
- **Verde:** Generación de hipótesis de prueba y tipado Pydantic.
- **Ámbar:** Secuenciación de casos de prueba adversarios.
- **Rojo:** Asignación de veredictos sin certificado formal (prohibido y bloqueado por arquitectura).

---

## 6. Próximos Pasos hacia el Hito Final (4 de Diciembre)
1. Consolidación de la matriz completa de confusión (VP, FP, FN, VN) en el reporte técnico.
2. Generación del informe formal en PDF (máximo 12 páginas) conforme a las directrices de la cátedra.
3. Elaboración de las diapositivas de defensa del sistema ante el comité evaluador.
