# Registro Ético y Semáforo de Uso de IA

**Proyecto:** Agente de Auditoría Algorítmica (Grupo 2: Búsqueda)  
**Institución:** Universidad / Equipo 2  
**Fecha:** 30 de Noviembre de 2026  
**Nivel de Asistencia Declarado:** Categoría B / Semáforo Verde (Asistido con Verificación Determinista Obligatoria)

---

## 1. Semáforo Ético de Asistencia de IA

El desarrollo de este sistema de auditoría algorítmica opera bajo una política estricta de control ético y supervisión humana. Las operaciones se clasifican en tres bandas semafóricas:

| Nivel | Estado | Alcance y Definición | Justificación Deontológica |
| :--- | :---: | :--- | :--- |
| **VERDE** | **Autorizado** | Formulación de hipótesis estructuradas, diseño de casos límite y ejecución en sandbox con emisión de certificados matemáticos deterministas. | La IA actúa como generador de hipótesis falsables, pero la validación recae en certificadores lógicos formales (`validators/`). |
| **ÁMBAR** | **Supervisado** | Sugerencia heurística de orden de evaluación de mutantes o priorización de secuencias adversarias. | Requiere confirmación y registro en los esquemas Pydantic y en la memoria de trabajo antes de su ejecución. |
| **ROJO** | **Prohibido** | Aceptar como veredicto una respuesta en lenguaje natural o salida probabilística sin certificado determinista. Alterar métricas empíricas. | Cero tolerancia a alucinaciones. Todo resultado no respaldado por un validador formal es automáticamente rechazado. |

---

## 2. Matriz de Trazabilidad de Decisiones Humanas vs. Asistencia de IA

| Componente | Rol de la IA | Rol del Equipo Humano (Supervisión) | Garantía de Corrección |
| :--- | :--- | :--- | :--- |
| **Especificación Formal (`agent/context/`)** | Estructuración sintáctica de invariantes matemáticos. | Definición de las cotas asintóticas ($O(1), O(\log n), O(n)$), propiedades de orden BST y condiciones de colisión. | Formalización matemática en `algorithm_specs.py`. |
| **Validadores Deterministas (`validators/`)** | Asistencia en la generación de pruebas negativas. | Arquitectura de los algoritmos de certificación (`HashValidator`, `BSTValidator`) y cálculo determinista de altura y factor de carga. | Certificados inmutables con violaciones explícitas y marcas de tiempo. |
| **Banco de Mutantes (`mutants/`)** | Generación de variantes de código con errores sutiles. | Diseño de las 6 fallas sembradas (colapso de hash, pérdida en rehash, cadena rota, violación de orden, error de sucesor, frontera de altura). | Pruebas de regresión unitarias (`test_mutants_matrix.py`). |
| **Bucle del Agente (`agent/loop/`)** | Ejecución del ciclo Proponer $\to$ Ejecutar $\to$ Verificar $\to$ Refinar. | Establecimiento de criterios formales de parada (mínimo 2 iteraciones, límite de tiempo, detección de contraejemplo). | `StoppingCriteria` y `WorkingMemory`. |
| **Experimentación (`experiments/`)** | Automatización de scripts de benchmarking y graficación. | Selección de familias de datos (uniforme, ordenada, colisiones masivas) y análisis de dispersión intercuartílica (IQR). | Datos crudos reproducibles en CSV/JSON y gráficos de alta resolución. |

---

## 3. Declaración de Integridad Académica
Los miembros del Equipo 2 certifican que:
1. Toda afirmación sobre la complejidad asintótica o la corrección de los algoritmos analizados está respaldada por demostraciones teóricas y experimentos reproducibles en subprocesos aislados.
2. Ningún resultado experimental ha sido fabricado o ajustado manualmente; los datos de `experiments/data/` son generados directamente por `run_benchmarks.py`.
3. El agente de auditoría opera exclusivamente bajo el principio de **cero alucinaciones**, garantizado por el rechazo de cualquier afirmación que carezca de un certificado emitido por `HashValidator` o `BSTValidator`.
