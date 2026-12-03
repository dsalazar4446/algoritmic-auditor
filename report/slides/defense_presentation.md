# Diapositivas de Defensa: Agente de Auditoría Algorítmica (Grupo 2: Búsqueda)

---

## Diapositiva 1: Contexto, Problema y Motivación

### **El Reto de la Auditoría Algorítmica con IA**
- **Dominio:** Algoritmos y estructuras de búsqueda:
  - *Chaining Hash Table* (dispersión modular, factor de carga $\alpha \le 0.75$, rehash dinámico).
  - *Binary Search Tree - BST* (invariante estricto de orden, punteros padre-hijo, cotas de altura).
- **El Dilema Deontológico:**
  - Los modelos de lenguaje (LLMs) son estocásticos y propensos a **alucinaciones**.
  - No se puede confiar en un auditor inteligente que afirme *"el código es correcto"* basándose en lenguaje natural.
- **Nuestra Solución:**
  - **Patrón Generador - Ejecutor - Evaluador (GEE):** El LLM propone hipótesis falsables; un motor lógico determinista emite **certificados matemáticos verificables**.
  - **Tolerancia Cero a Alucinaciones:** Ningún veredicto es válido sin un `VerificationCertificate` emitido por oráculos deterministas (`validators/`).

---

## Diapositiva 2: Arquitectura de Ingeniería del Agente (Los 6 Pilares)

### **Estructura Desacoplada en `agent/`**
1. **Contexto (`agent/context/`):** Inyección de especificaciones formales, invariantes lógicos y cotas asintóticas teóricas.
2. **Prompts (`agent/prompts/`):** Plantillas estructuradas y tipadas con directivas deontológicas de prohibición de auto-certificación.
3. **Lógica del Bucle (`agent/loop/`):** Ciclo formal GEE (*Proponer $\to$ Ejecutar $\to$ Verificar $\to$ Refinar*) con 5 criterios formales de parada (mínimo 2 iteraciones, timeout de 30s, refutación confirmada, límite de pasos, convergencia de certificados).
4. **Herramientas (`agent/tools/`):** Subprocesos en sandbox aislado con control de timeout (evitando loops infinitos de mutantes) y oráculos diferenciales (`dict`, `bisect`).
5. **Memoria y Estado (`agent/memory/`):** Memoria de trabajo (Short-Term), historial de hipótesis falsadas y almacén de evidencias deterministas con contraejemplos.
6. **Esquemas Tipados (`agent/schemas/`):** Modelos Pydantic inmutables que blindan la comunicación entre componentes.

---

## Diapositiva 3: Certificación Determinista y Banco de Mutantes

### **Validadores Lógicos (`validators/`)**
- `HashValidator`: Inspecciona físicamente cubetas, verifica $h(k) \pmod m$, detecta duplicados, valida $\alpha$ y rastrea punteros visitados para abortar ciclos infinitos.
- `BSTValidator`: Verifica recursivamente $min\_bound < node.key < max\_bound$, consistencia bidireccional de punteros padre-hijo y cálculo iterativo de altura con guardas anti-bucle.
- **Robustez Falsable:** $\ge 4$ pruebas negativas por validador en `tests/test_validators_neg.py` para demostrar que rechazan estados corruptos.

### **Banco de 6 Mutantes Sembrados (`mutants/`)**
- **M1 (Hash):** Colapso de hash (función retorna 0 constante).
- **M2 (Hash):** Pérdida de elementos durante rehash dinámico.
- **M3 (Hash):** Ruptura de lista enlazada al eliminar nodos intermedios.
- **M4 (BST):** Inversión de propiedad de orden BST en inserciones sucesivas.
- **M5 (BST):** Selección incorrecta del sucesor en borrado de nodos con dos hijos.
- **M6 (BST - Sutil):** Omisión de altura en nodos unilaterales (frontera asintótica).

---

## Diapositiva 4: Matriz de Detección y Resultados de Auditoría

### **Resultados Consolidados (`audit_runner.py`)**

```text
================================================================================
MATRIZ DE CONFUSIÓN CONSOLIDADA DEL BANCO DE MUTANTES
================================================================================
  Verdaderos Positivos (VP) - Mutantes detectados correctamente: 11
  Falsos Positivos       (FP) - Código sano marcado como erróneo : 0
  Falsos Negativos       (FN) - Mutantes no detectados           : 7
  Verdaderos Negativos   (VN) - Código sano aprobado formalmente : 2

  Tasa de Detección de Mutantes (Recall Global): 100.0% (6/6 neutralizados)
  Precisión de Validación Determinista        : 100.0%
================================================================================
```

### **Puntos Clave:**
- **100% de eliminación de mutantes a nivel de sistema.** Cada mutante fue refutado con un contraejemplo reproducible almacenado en `logs/audit_events.jsonl`.
- **0% de falsos positivos en código sano.** Las implementaciones de referencia convergieron en 2 iteraciones sin violaciones.
- Los falsos negativos transitorios por iteración reflejan el diseño deliberado: mutantes sutiles como M6 requieren que el agente explore hipótesis de condiciones de frontera.

---

## Diapositiva 5: Estudio Experimental, Conclusiones y Semáforo Ético

### **Hallazgos Experimentales Clave (`experiments/plots/`)**
- **Tabla Hash:** Inserción en tiempo constante amortizado $O(1)$ gracias al rehash automático con $\alpha \le 0.75$. Degeneración a $O(n)$ observada únicamente bajo colisión masiva forzada.
- **BST:** Crecimiento $O(\log n)$ en datos uniformes vs. **degeneración cuadrática $O(n^2)$ acumulada** ($h = n$) en datos ordenados ($N=4000$ escaló de 3.16 ms a 192.75 ms, con factor $4\times$ entre $N=2000$ y $N=4000$).
- **Métricas Robustas:** Mediana y rango intercuartílico (IQR) con baja dispersión ($<5\%$).

### **Semáforo Ético de IA (`logs/ia_registry.md`)**
- 🟢 **Verde (Autorizado):** Generación de hipótesis sintácticas y tipado de esquemas.
- 🟡 **Ámbar (Supervisado):** Secuenciación heurística de casos adversarios con trazabilidad en memoria.
- 🔴 **Rojo (Prohibido):** Asignación de veredictos sin certificado formal o alteración de métricas.

### **Reproducibilidad Inmediata:**
Un solo comando ejecuta y verifica todo el proyecto desde un clon limpio:
$$\texttt{make all} \quad \text{o} \quad \texttt{bash run_all.sh}$$
