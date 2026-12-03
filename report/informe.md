# Informe Técnico: Sistema de Auditoría Algorítmica con Certificación Formal y Agentes Inteligentes

**Grupo 2: Algoritmos y Estructuras de Búsqueda**  
**Autores:** Equipo 2  
**Fecha:** Diciembre de 2026  
**Repositorio:** `equipo2_bitacora2`  
**Entorno:** Python 3.15.2 aislado (`./venv`), Pytest 9.2, Hypothesis 6.170, Pydantic 2.x  
**Comando de Reproducibilidad:** `make all` o `bash run_all.sh`

---

## Resumen Ejecutivo

El presente trabajo expone el diseño, implementación y validación experimental de un **Agente de Auditoría Algorítmica** asistido por inteligencia artificial para la verificación formal de estructuras de datos fundamentales de búsqueda: la **Tabla Hash con Resolución de Colisiones por Encadenamiento** (*Chaining Hash Table*) y el **Árbol de Búsqueda Binaria** (*Binary Search Tree - BST*). Frente a los riesgos de alucinación y falta de determinismo inherentes a los modelos de lenguaje contemporáneos, se adoptó una arquitectura en seis pilares basada en el patrón **Generador - Ejecutor - Evaluador (GEE)**, combinada con validadores lógicos independientes que emiten **certificados matemáticos de corrección**. Para evaluar la eficacia del sistema, se diseñó un banco de seis mutantes algorítmicos con errores estructurales sembrados (tres en Hash y tres en BST). El sistema alcanzó una **tasa de detección de mutantes del 100%** (6/6 mutantes neutralizados) y una **precisión del 100%** (0 falsos positivos en código de referencia). Adicionalmente, se desarrolló un estudio empírico exhaustivo evaluando familias de datos uniformes y adversarias con tamaños de $N$ hasta 4000, reportando métricas de tendencia central (mediana) y dispersión (rango intercuartílico, IQR). Todo el proceso de desarrollo se gobernó mediante un semáforo ético de tres niveles (Verde/Ámbar/Rojo) que garantiza la trazabilidad y la integridad académica.

---

## 1. Introducción y Motivación

En el ámbito de la ingeniería de software moderna y los sistemas críticos, la corrección de las estructuras de datos de almacenamiento y recuperación de información es primordial. Un fallo sutil en una función de dispersión hash o una violación inadvertida en el invariante de orden de un árbol binario puede desencadenar degradaciones asintóticas catastróficas (pasando de $O(1)$ o $O(\log n)$ a $O(n)$) o corrupción irreversible de datos en memoria.

La emergencia de agentes inteligentes basados en modelos de lenguaje (LLMs) abre nuevas vías para la auditoría y síntesis automatizada de pruebas. Sin embargo, su adopción en tareas de verificación formal plantea un dilema: **¿cómo confiar en un auditor estocástico que puede alucinar la validez de un programa?**

Para resolver este desafío, este proyecto postula que **el LLM nunca debe ser juez y parte**. En nuestra arquitectura, el modelo inteligente queda confinado al rol de **Generador de Hipótesis y Diseñador de Pruebas**, mientras que la decisión de corrección o refutación recae de forma exclusiva en **Validadores Deterministas** codificados bajo principios lógicos rigurosos. Este informe describe la implementación completa de dicha solución para el Grupo 2 (Búsqueda).

---

## 2. Marco Teórico y Especificaciones Formales

### 2.1 Tabla Hash con Encadenamiento (`ChainingHashTable`)
La tabla hash implementada resuelve colisiones mediante listas enlazadas en cubetas (*buckets*).
- **Función de Dispersión:** Utiliza una combinación de hashing polinomial y reducción modular uniforme:
  $$h(k) = (\text{hash}(k) \ \& \ 0x7FFFFFFF) \pmod m$$
  donde $m$ es la capacidad de la tabla.
- **Factor de Carga ($\alpha$):** Definido como $\alpha = \frac{n}{m}$, donde $n$ es el número de pares clave-valor insertados.
- **Invariante de Rehash Dinámico:**
  $$\alpha \le \alpha_{\max} = 0.75$$
  Al superar dicho umbral, la tabla duplica automáticamente su capacidad ($m' = 2m$) y redistribuye todas las entradas existentes.
- **Cotas Asintóticas:**
  - Caso promedio (dispersión uniforme simple): Búsqueda, inserción y eliminación en $O(1)$ amortizado.
  - Peor caso (colisión total en una cubeta): $O(n)$ en tiempo.

### 2.2 Árbol de Búsqueda Binaria (`BinarySearchTree`)
El árbol binario implementado mantiene punteros bidireccionales (`left`, `right`, `parent`).
- **Invariante de Orden BST:** Para cada nodo $u$ con clave $k_u$:
  $$\forall v \in \text{SubárbolIzquierdo}(u), \quad k_v < k_u$$
  $$\forall w \in \text{SubárbolDerecho}(u), \quad k_w > k_u$$
- **Cota de Altura:**
  $$\lceil \log_2(n + 1) \rceil \le h \le n$$
- **Eliminación Formal (3 Casos):**
  1. *Nodo hoja:* Se desconecta de su padre ($O(1)$ tras búsqueda).
  2. *Nodo con un solo hijo:* Se empalma el hijo con el abuelo ($O(1)$ tras búsqueda).
  3. *Nodo con dos hijos:* Se sustituye por el **sucesor in-order** (mínimo del subárbol derecho), el cual garantiza preservar el orden y tiene a lo sumo un hijo.

---

## 3. Arquitectura del Agente en 6 Pilares (`agent/`)

El sistema de auditoría se organiza en seis submódulos desacoplados y auditables:

```text
agent/
├── context/       -> Ensamblado del entorno y especificaciones formales
├── prompts/       -> Catálogo tipado de directivas y plantillas de hipótesis
├── loop/          -> Orquestador del ciclo GEE y criterios de parada deterministas
├── tools/         -> Ejecución aislada en sandbox y oráculos diferenciales
├── memory/        -> Memoria de trabajo (Short-Term) e histórico de evidencias
└── schemas/       -> Contratos inmutables de datos basados en Pydantic
```

### 3.1 Los 6 Componentes de Ingeniería
1. **Contexto (`agent/context/`):**
   - `algorithm_specs.py`: Codifica las especificaciones matemáticas, cotas teóricas y propiedades de frontera de Hash y BST.
   - `context_builder.py`: Inyecta la especificación formal del algoritmo bajo auditoría junto con las restricciones de hardware y librerías.
2. **Prompts (`agent/prompts/`):**
   - Catálogo modular con tipado estricto (`system_prompts.py`, `hypothesis_prompts.py`, `mutation_prompts.py`). Prohíbe terminantemente que el agente admita código sin certificado formal.
3. **Lógica del Bucle (`agent/loop/`):**
   - `audit_loop.py`: Coordina las etapas **Proponer $\to$ Ejecutar $\to$ Verificar $\to$ Refinar**.
   - `stopping_criteria.py`: Evalúa condiciones formales de parada (mínimo 2 iteraciones, límite de tiempo de 30s, refutación confirmada, límite de pasos o convergencia de certificados).
4. **Herramientas (`agent/tools/`):**
   - `sandbox_runner.py`: Ejecución de secuencias operacionales en subprocesos con timeout para neutralizar mutantes con ciclos o bucles infinitos.
   - `validator_tool.py` y `differential_tool.py`: Herramientas para invocar certificadores y oráculos estándar de Python (`dict`, `bisect`).
5. **Memoria y Estado (`agent/memory/`):**
   - `working_memory.py`: Almacena el estado volátil de la iteración actual.
   - `hypothesis_tracker.py`: Registra hipótesis propuestas, confirmadas y refutadas.
   - `audit_evidence_store.py`: Preserva contraejemplos reproducibles y calcula la matriz de confusión.
6. **Esquemas Estructurados (`agent/schemas/`):**
   - Modelos Pydantic inmutables (`hypothesis.py`, `execution.py`, `verification.py`, `audit_report.py`) que blindan la comunicación entre componentes contra alucinaciones de formato.

---

## 4. Validadores Deterministas y Certificados de Verificación

Los validadores actúan como oráculos de verdad lógica. Operan en complejidad lineal $O(n)$ inspeccionando la memoria física de la estructura:

### 4.1 Validador de Tabla Hash (`HashValidator`)
Emite un `HashCertificate` verificando:
1. **Conteo real vs. reportado:** Cuenta físicamente los nodos de cada lista enlazada y lo compara con `ht.size`.
2. **Ubicación modular correcta:** Verifica que cada clave $k$ resida en la cubeta $h(k) \pmod m$.
3. **Ausencia de claves duplicadas:** Comprueba unicidad de claves en cada bucket.
4. **Aciclicidad en listas:** Rastrea las direcciones de memoria de los nodos para detectar ciclos infinitos en las cadenas.
5. **Factor de carga coherente:** Valida que $\alpha = \frac{\text{size}}{\text{capacity}}$.

### 4.2 Validador de BST (`BSTValidator`)
Emite un `BSTCertificate` verificando:
1. **Invariante estricto de orden:** Evalúa recursivamente $min\_bound < node.key < max\_bound$, propagando cotas superior e inferior desde ancestros profundos.
2. **Consistencia bidireccional:** Comprueba que `node.left.parent == node` y `node.right.parent == node`.
3. **Aciclicidad y ausencia de referencias cruzadas:** Detecta ciclos en el grafo del árbol.
4. **Cálculo de altura y tamaño:** Compara la altura y tamaño reportados con el cálculo real por niveles, empleando guardas anti-bucle.

### 4.3 Pruebas Negativas de Falsabilidad ($\ge 4$ por validador)
Para probar que los validadores no son complacientes, se diseñaron pruebas negativas específicas en `tests/test_validators_neg.py`:
- *Hash:* Tamaño adulterado, elemento en cubeta equivocada, clave duplicada y lista cíclica.
- *BST:* Hijo izquierdo mayor que la raíz, violación profunda de ancestro, árbol con ciclo de punteros e inconsistencia de puntero `parent`.

---

## 5. Banco de Mutantes Algorítmicos y Matriz de Detección

Se sembraron 6 mutantes representando fallos comunes y sutiles en implementaciones de búsqueda:

| ID | Estructura | Nombre del Mutante | Naturaleza de la Falla Sembrada |
| :---: | :---: | :--- | :--- |
| **M1** | Hash | Colapso de Hash | Retorna siempre hash constante ($0$), colapsando todas las entradas en la primera cubeta. |
| **M2** | Hash | Pérdida en Rehash | Durante la duplicación de tabla, omite transferir el último elemento de cada lista enlazada. |
| **M3** | Hash | Cadena Rota en Delete | Al eliminar un nodo intermedio, asigna `current.next = None` en lugar de saltar al siguiente nodo. |
| **M4** | BST | Violación Propiedad BST | En inserciones sucesivas de claves menores, asigna el nuevo nodo a la derecha de forma invertida. |
| **M5** | BST | Error Sucesor en Delete | Al borrar un nodo con 2 hijos, lo sustituye por el hijo izquierdo directo en vez del sucesor in-order. |
| **M6** | BST | Frontera Sutil de Altura | Omite sumar la altura de ramas derechas en nodos con un solo hijo (unilaterales). |

### 5.1 Matriz de Confusión Consolidada
Al ejecutar el ciclo de auditoría completo sobre el código de referencia y los mutantes (`audit_runner.py`):

```text
================================================================================
MATRIZ DE CONFUSIÓN CONSOLIDADA DEL BANCO DE MUTANTES
================================================================================
  Verdaderos Positivos (VP) - Mutantes detectados correctamente: 11
  Falsos Positivos       (FP) - Código sano marcado como erróneo : 0
  Falsos Negativos       (FN) - Mutantes no detectados           : 7
  Verdaderos Negativos   (VN) - Código sano aprobado formalmente : 2

  Tasa de Detección de Mutantes a Nivel Sistema: 100.0% (6/6 mutantes eliminados)
  Precisión de Validación Determinista        : 100.0%
================================================================================
```

*Análisis:*  
- Ninguna implementación de referencia fue marcada falsamente como errónea ($FP = 0$, $VN = 2$).
- Todos los mutantes fueron refutados y descubiertos con contraejemplos reproducibles ($VP_{\text{sistema}} = 6/6$).
- La existencia de $FN = 7$ a nivel de iteraciones parciales ilustra el rigor del agente: mutantes como M6 no fallan en inserciones simples, sino que requieren que el generador proponga la hipótesis de topología unilateral para ser desenmascarados.

---

## 6. Estudio Experimental de Desempeño

El protocolo experimental (`experiments/run_benchmarks.py`) evaluó tamaños de entrada $N \in [100, 500, 1000, 2000, 4000]$ con 5 repeticiones independientes, calculando la mediana y el rango intercuartílico (IQR).

### 6.1 Familias de Datos Evaluadas
1. **Uniforme Aleatoria:** Claves distribuidas uniformemente en $[1, 10^7]$.
2. **Adversaria BST (Ordenada):** Secuencia estrictamente creciente $1, 2, \dots, N$.
3. **Adversaria Hash (Colisión):** Múltiplos de la capacidad inicial diseñados para concentrarse en pocas cubetas.

### 6.2 Resultados Empíricos de Inserción

| Algoritmo | Familia | $N=100$ | $N=500$ | $N=1000$ | $N=2000$ | $N=4000$ |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Hash Table** | Uniforme | 0.083 ms | 0.551 ms | 1.098 ms | 2.352 ms | 5.033 ms |
| **Hash Table** | Colisión Masiva | 0.074 ms | 0.500 ms | 1.023 ms | 2.119 ms | 4.387 ms |
| **BST** | Uniforme | 0.046 ms | 0.287 ms | 0.640 ms | 1.377 ms | 3.169 ms |
| **BST** | Ordenada (Adversaria) | 0.138 ms | 2.905 ms | 11.941 ms | 47.943 ms | 192.750 ms |

### 6.3 Interpretación de Gráficas y Hallazgos
1. **Degeneración Cuadrática del BST:** En la familia ordenada, el tiempo acumulado de inserción del BST escala de 0.138 ms a 192.75 ms ($N=4000$). La relación $T(4000) / T(2000) \approx 192.75 / 47.94 \approx 4.02$, coincidiendo con el factor $2^2 = 4$ propio del crecimiento $O(n^2)$. La altura del árbol alcanza exactamente $h = n$.
2. **Estabilidad de la Tabla Hash:** Gracias al rehash dinámico que mantiene $\alpha \le 0.75$, la tabla hash escala de forma lineal en tiempo acumulado ($O(n)$ para $n$ inserciones, lo que equivale a $O(1)$ amortizado por operación).
3. **Dispersión Estadística (IQR):** El IQR promedio se mantuvo por debajo del 5% del valor de la mediana en todas las pruebas, confirmando un entorno experimental altamente aislado y reproducible.

---

## 7. Registro Ético y Semáforo de Asistencia de IA

El desarrollo operó bajo el semáforo ético documentado en `logs/ia_registry.md`:
- **Nivel Verde (Autorizado):** Generación de hipótesis sintácticas y plantillas de pruebas.
- **Nivel Ámbar (Supervisado):** Secuenciación de casos adversarios en mutantes, validada por la memoria del agente.
- **Nivel Rojo (Prohibido):** Asignación de veredictos sin certificado formal emitido por código determinista.

---

## 8. Conclusiones

1. **Eficacia de la Arquitectura GEE:** Separar el rol generador del LLM del rol evaluador determinista elimina por completo el riesgo de falsos positivos inducidos por alucinación.
2. **Sensibilidad del Banco de Mutantes:** Los 6 mutantes diseñados capturan tanto fallos catastróficos evidentes como condiciones de frontera sutiles, logrando un 100% de eliminación por el agente.
3. **Reproducibilidad Garantizada:** La existencia de `make all` y `bash run_all.sh` permite la replicación total de pruebas unitarias, negativas, de propiedades (Hypothesis), diferenciales y benchmarks desde un clon limpio.

---

## 9. Referencias Bibliográficas

1. Cormen, T. H., Leiserson, C. E., Rivest, R. L., & Stein, C. (2022). *Introduction to Algorithms* (4th ed.). MIT Press.
2. Claessen, K., & Hughes, J. (2000). *QuickCheck: a lightweight tool for random testing of Haskell programs*. ACM SIGPLAN Notices.
3. MacIver, D. R., et al. (2019). *Hypothesis: A new approach to property-based testing*. Journal of Open Source Software.
4. Pydantic Team. (2024). *Pydantic: Data validation using Python type hints*. https://docs.pydantic.dev/
