# Elefante, Goldfish efímeros e informe trazable

Fecha: 2026-12-05
Estado: diseño aprobado por la persona usuaria el 2026-12-05 («Aprobar diseño»); implementación pendiente.

## 1. Intención y decisiones

La persona usuaria pide resultados en el idioma seleccionado, detalle ampliable de cada paso en un modal, inclusión de esos detalles en el informe final y una redacción LLM basada en los resultados. También señala que el flujo Elefante/Goldfish parecía cortarse durante pruebas.

Ha elegido explícitamente **Goldfish efímeros** frente a conservar únicamente los wrappers reutilizables actuales, ha solicitado incorporar **cobertura y repeticiones** y ha aprobado el diseño completo el 2026-12-05. Esta aprobación no autoriza ejecutar código propuesto por modelos, hacer llamadas de prueba a modelos externos ni hacer commit/push.

Revisión de alcance del 2026-12-05: se añade la política de cobertura de §7.1–§7.7. Sustituye la propuesta anterior de conservar íntegros los criterios de parada. Se conserva el núcleo de validación; se amplían el catálogo determinista, la planificación y las condiciones para declarar cobertura completada.

Decisiones del diseño aprobado:
- Primera versión en español (`es`, predeterminado) e inglés (`en`).
- Mantener Python, Pydantic, httpx, FastAPI, EventBus y HTML/CSS/JS existentes, sin dependencias nuevas.
- Un solo trabajador LLM activo por auditoría, ejecución secuencial y contexto nuevo por tarea. Auditorías distintas siguen siendo independientes.
- Modal nativo accesible y descarga JSON; no se añade PDF ni otro framework.
- El modo clásico no llama al LLM, tampoco para redactar el informe.
- Perfil de cobertura `standard` propuesto por defecto en el runner coordinado: casos dirigidos y 100 secuencias pseudoaleatorias reproducibles por cada una de seis familias aplicables al target. Los números son un presupuesto inicial de exploración, no un porcentaje de confianza.

## 2. Estado actual comprobado

- `AuditLoop` es el orquestador real; crea perezosamente wrappers Generator/Executor/Evaluator/RootCause y los reutiliza.
- La extracción de especificación puede fallar antes de construir ese bucle. Una generación híbrida obligatoria que falla impide llegar a ejecución y verificación. La causa raíz es opcional y puede omitirse legítimamente.
- No hay actualmente una clase Elefante ni trabajadores Goldfish de una sola tarea. Los eventos de agente generalmente rodean trabajo real, pero el árbol no demuestra por sí solo inferencia remota.
- La cancelación global no cierra de forma explícita todos los estados de agentes. Los consumidores no gestionan sistemáticamente el cierre de sus proveedores.
- La GUI tiene una etiqueta estática «Español», detalle breve y descarga de eventos acumulados en el navegador. El informe servidor no conserva ese recorrido completo.
- Los prompts y varios mensajes deterministas contienen inglés; no hay política de idioma por auditoría ni redactor final.
- No se dispone de una traza concreta que demuestre la causa del corte observado por la persona usuaria. Este diseño corrige vacíos de arquitectura/observabilidad; no declara diagnosticada aquella ejecución.

## 3. Enfoques considerados

### A. Elefante + Goldfish efímeros — elegido

Un coordinador conserva el estado y delega cada tarea LLM a un objeto nuevo, con entrada acotada, salida validada, identidad y ciclo de vida propios. Permite comprobar creación, ejecución, cierre y causa de interrupción. Requiere coordinar runner, consumidores, eventos e informe.

### B. Wrappers actuales + mejores vistas — descartado

Menos cambios y conserva el motor, pero los objetos siguen reutilizándose y no satisfacen la expectativa de trabajadores LLM efímeros. Mejorar únicamente el árbol sería una representación engañosa de esa arquitectura.

No se eligen procesos separados, agentes con herramientas autónomas ni un framework multiagente: no aportan una capacidad solicitada y ampliarían permisos, operación y superficie de riesgo.

## 4. Objetivos, límites y antiobjetivos

### Objetivos
- Demostrar delegación real desde Elefante a cada trabajador de una tarea.
- Registrar resultados, errores, omisiones y cancelaciones sin estados activos ficticios.
- Usar una fuente servidor para detalle en vivo, modal, informe y descarga.
- Redactar una síntesis LLM vinculada a evidencia real y claramente separada del veredicto determinista.
- Localizar textos explicativos del servidor y de la GUI en el idioma fijado al iniciar.
- Preservar evidencia parcial ante fallo o cancelación.
- Medir cobertura de casos ejecutados y propiedades comprobadas, separando llamadas LLM, secuencias distintas, operaciones y reproducciones.
- Cerrar sin éxito global engañoso cuando queden familias pendientes, falle un oráculo o se agote el presupuesto.

### No objetivos
- Ejecutar hipótesis, pruebas, arreglos o archivos arbitrarios generados/subidos.
- Convertir SandboxRunner en aislamiento de sistema operativo.
- Cambiar las implementaciones de algoritmos, la lógica de los validadores o el significado de la detección de mutantes. Sí entran ahora el catálogo de casos, los oráculos diferenciales compatibles y una política de parada basada en cobertura; no se altera un validador para que una prueba pase.
- Introducir conversaciones persistentes, RAG, herramientas del modelo, procesos o servicios nuevos.
- Modificar claves, combos, conexiones, dependencias o la configuración externa de OmniRoute.
- Persistir auditorías tras reiniciar el servidor, traducir código original o rediseñar toda la aplicación.
- Hacer llamadas nuevas a modelos externos como parte de las pruebas automatizadas.

### Antiobjetivos
No mostrar agentes inventados; no llamar «certificado» a una sugerencia; no convertir un fallo híbrido obligatorio en éxito clásico silencioso; no perder los resultados deterministas si falla la redacción; no prometer que JSON garantiza veracidad o traducción perfecta.

## 5. Arquitectura y responsabilidades

```text
GUI / CLI -> entrada compatible del runner -> ElephantOrchestrator
  |-- especificación: Goldfish nuevo, o especificación predeterminada explícita
  |-- plan de cobertura versionado del servidor
  |-- AuditLoop: generación / ejecución / verificación
  |     |-- propuesta LLM inicial + hasta un refinamiento: Goldfish nuevo
  |     |-- casos dirigidos + secuencias con semilla del catálogo seguro
  |     |-- ejecución y evaluación: servicios deterministas existentes
  |     `-- reproducir primer contraejemplo desde estado limpio
  |-- causa raíz por hallazgo: Goldfish nuevo, opcional
  |-- cerrar evidencia determinista
  |-- redacción final: Goldfish nuevo, opcional en modo híbrido
  `-- informe ensamblado por servidor + recorrido de pasos
```

`ElephantOrchestrator` abarca desde antes de extraer la especificación hasta ensamblar el informe. `run_enhanced_audit` conserva su API y delega al coordinador. No se crea un segundo motor de auditoría: `AuditLoop` reutiliza ejecutor y verificadores y recibe el plan de cobertura, el contexto de ejecución/delegación y la nueva política de parada. Las llamadas directas heredadas a `AuditLoop` conservan el perfil `legacy` salvo selección explícita de `standard`; la GUI/runner coordinados usan `standard` por defecto, tanto en clásico como en híbrido.

Elefante tiene `elephant-{run_id}` como identidad estable y posee opciones inmutables, especificación aceptada, resultados deterministas, registros de pasos y resultados LLM aceptados. La identidad del padre debe ser la misma en extracción, bucle, causa raíz y redacción. El servicio mantiene la tarea de background, no otro orquestador paralelo.

Executor/Evaluator se siguen mostrando como agentes **deterministas**; no se renombran Goldfish. La generación determinista también se registra separadamente de la delegación LLM. El wrapper RootCause puede adaptarse internamente, pero no duplica el trabajo ni publica un segundo ciclo para el mismo trabajador. Se conservan los imports/interfaces usados por pruebas y consumidores compatibles cuando no impidan estos contratos.

Los consumidores LLM existentes siguen siendo responsables de construir/validar sus contratos específicos. En la ejecución coordinada, un ejecutor de tareas Goldfish común envuelve una única operación de consumidor; no se envuelven recursivamente llamadas en más Goldfish. Las llamadas directas siguen disponibles y usan la misma política de cierre de recursos.

## 6. Contrato y ciclo de vida Goldfish

Un trabajador es un objeto Python/async de un solo uso. No requiere proceso separado ni modelo distinto.

Entrada servidor: `task_id`, `worker_id`, `run_id`, `session_id`, `parent_id`, tipo de tarea, fase/iteración, idioma, selección de proveedor/modelo y DTO de contexto específico. Identidades y opciones de ejecución nunca proceden del texto del modelo. El proveedor recibe únicamente la política, el esquema y los campos de contexto necesarios, no configuración completa ni credenciales.

| Tipo de tarea | Contexto permitido |
|---|---|
| Especificación | Target solicitado, planteamiento y código contextual acotados |
| Generación inicial/refinamiento | Especificación validada, código necesario, plan de cobertura y, en refinamiento, resumen estructurado de huecos y evidencia previa pertinente |
| Causa raíz | Un hallazgo, su certificado, especificación relevante y código contextual necesario |
| Informe | Manifiesto cerrado de evidencia, resultados/contadores servidor, alcance, limitaciones y estados de pasos; sin prompts ni configuración privada |

El resumen iterativo es construido por el servidor desde resultados aceptados, no una conversación libre ni un historial de instrucciones. Todas las entradas derivadas de modelo/usuario se mantienen como datos no confiables. No se transmite la memoria completa del Elefante.

Secuencia normal:
1. Elefante valida la entrada y registra `TASK_DELEGATED` con identidad y tipo.
2. Crea una instancia nueva; `AGENT_STARTED` precede a la operación real.
3. El trabajador ejecuta una tarea con límite de tiempo total derivado de la configuración existente: `timeout_seconds * (max_retries + 1) + max_retries * (max_retries + 1) / 2` segundos, incluyendo los reintentos y sus esperas lineales de transporte. El ejecutor Goldfish aplica ese límite al conjunto de la operación, además de los timeouts HTTP existentes; no reinicia el reloj en cada intento.
4. Se valida salida, contrato específico e identidad antes de aceptarla.
5. Se cierra el proveedor/cliente que posee el trabajador y se liberan referencias a su contexto.
6. Se registra exactamente un terminal: `AGENT_COMPLETED`, `AGENT_FAILED` o `AGENT_CANCELLED`. Elefante almacena salida aceptada y estado; la instancia no puede ejecutarse otra vez.

Los reintentos de transporte existentes permanecen dentro de la misma tarea, identificados como intentos; no implican conversación compartida ni nuevos Goldfish. Rechazos de seguridad no se reintentan ni activan fallback.

**Alcance temporal propuesto:** no se introduce un deadline global de auditoría. Extracción, generación, causa raíz y redacción usan sus límites por tarea; ejecución/verificación usan el presupuesto de campaña de §7.5, excluyendo espera LLM. En `standard`, las condiciones de §7.5 sustituyen al mínimo de dos/máximo de tres iteraciones y a la convergencia temprana por certificados. En `legacy` se mantienen los criterios existentes, sin presentarlos como cobertura completa ni plazo estricto extremo a extremo. Un timeout de tarea LLM obligatoria falla la auditoría; uno de causa raíz/redacción solo marca esa etapa opcional como no disponible y conserva la evidencia. El refinamiento opcional se rige por §7.3. Cancelar interrumpe toda la ejecución cuando el control vuelve al loop. El trabajo determinista síncrono conserva sus limitaciones actuales de interrupción; este cambio no promete cancelación inmediata ni aislamiento de proceso.

El terminal se emite al concluir el cierre, también en fallo/cancelación. Un error de cierre no oculta la excepción primaria ni invalida evidencia aceptada: queda como aviso de recursos del paso. Liberar contexto significa soltar referencias y cerrar clientes; no promete borrado criptográfico de memoria ni aislamiento del proceso.

Se añaden estado/evento de cancelación a los contratos compartidos. Una fase omitida no instancia un trabajador ficticio: registra paso `skipped` y un motivo. El árbol conserva nodos terminales de trabajadores anteriores para inspección, aunque sus objetos ya no estén activos.

## 7. Política de fallos y parada

| Situación | Resultado |
|---|---|
| Entrada o idioma inválido | Rechazo antes de crear auditoría/trabajadores; limpieza del upload |
| Fallo obligatorio de especificación/generación híbrida | Trabajador fallido; auditoría fallida con fase y motivo público; no ejecutar etapas dependientes |
| Especificación predeterminada sin planteamiento | Paso explícito sin Goldfish de extracción; generación híbrida sí usa LLM |
| Causa raíz sin hallazgos o modo clásico | Paso omitido con motivo, no fallo ni trabajador fingido |
| Falla una explicación de causa raíz | Conservar análisis previos válidos y toda evidencia; registrar la explicación ausente y continuar con los otros hallazgos |
| Falla redacción final, incluso por contrato | Informe determinista disponible; narrativa `unavailable`, motivo público y advertencia; sin fallback de texto que simule autoría LLM |
| Cancelación | Cancelar/cerrar el trabajador activo; marcarlo cancelado y después terminar auditoría cancelada; no iniciar tareas nuevas |
| Se alcanza criterio de parada | Registrar razón real; no presentar cobertura exhaustiva por ausencia de hallazgos |

Un rechazo en una etapa opcional se conserva explícitamente como fallo de esa etapa, no como éxito del trabajador. El informe no lo oculta aunque la auditoría determinista haya terminado.

Se conserva `AUDIT_FAILED` con `reason_code=cancelled` para compatibilidad del protocolo de ejecución; el estado servidor/GUI diferencia cancelación de error. Solo hay un evento terminal global y ningún trabajador queda `running` después. Desconectar/cerrar el modal o WebSocket no cancela la auditoría.

### 7.1. Unidades de cobertura y perfiles

No confundir estos contadores: tarea Goldfish, petición/intentona HTTP, hipótesis asesora, caso dirigido, secuencia ejecutada, operación, chequeo de propiedad y reproducción. Una llamada LLM no suma cobertura; una operación completada sin oráculo tampoco suma una comprobación satisfactoria.

`CoveragePlan` del servidor contiene versión de catálogo, perfil (`standard` o `legacy`), target e implementación realmente ejecutada, familias y casos requeridos, propiedades/oráculos, cantidades, límites y semilla maestra. Se fija antes de ejecutar, queda en el informe y no puede ser reducido por el LLM ni por resultados favorables. Los casos adicionales se registran aparte y no cambian el denominador base. El adjunto sigue siendo contexto: la cobertura corresponde a `instance_factory`, no automáticamente al archivo subido.

En `standard`, por cada una de las seis familias del target:
- Ejecutar cada caso dirigido obligatorio del catálogo **una vez** desde instancia limpia. El catálogo versionado enumera sus IDs y criterios observables; no se considera cubierto un caso por el texto de una hipótesis.
- Ejecutar **100 secuencias distintas**, cada una de 10–50 operaciones legales del catálogo, con semillas registradas. El generador debe asegurar que cada secuencia ejercita la condición de su familia (por ejemplo, un rehash real), no solo etiquetarla. El objetivo base son **600 secuencias por target**, más casos dirigidos y reproducciones; el total puede quedar incompleto por parada explícita.
- Comparar resultados observables con un oráculo compatible y comprobar los invariantes existentes tras cada operación cuando su contrato lo permita, conservando el índice del primer fallo. La validación final se mantiene; no basta con revisar solo el estado final si puede ocultar una corrupción intermedia.

Las 100 secuencias son una elección inicial de presupuesto de pruebas, no evidencia de independencia estadística ni de «99 % de seguridad». No se añade un perfil profundo/configurador de parámetros en esta versión. `legacy` conserva su catálogo y límites anteriores y siempre se identifica como alcance legado; no puede declarar completado el plan `standard`.

### 7.2. Matriz base del catálogo seguro

| Target | Familia | Casos dirigidos y condición que deben ejercitar las secuencias |
|---|---|---|
| Hash | Estado vacío y ausencias | Consulta/borrado de clave ausente, tabla vacía y vaciado completo; comprobar contrato de retorno y tamaño |
| Hash | Inserción y actualización | Clave nueva, sobrescritura de clave existente y unicidad; contrastar valores y recuento |
| Hash | Colisiones | Claves que colisionan para la capacidad/hash de la implementación integrada; todas recuperables, sin asumir que una coincidencia numérica implica colisión |
| Hash | Borrado en colisión | Borrar principio, intermedio y final de una cadena/cubeta poblada; preservar supervivientes y tamaño |
| Hash | Umbral y rehash | Justo antes, en y después del umbral configurado; observar cambio real de capacidad y conservación de todos los pares |
| Hash | Mezclas y ubicación | Alternar inserción/actualización/consulta/borrado, incluidos tipos de clave admitidos; validar cubeta canónica y estado contra referencia |
| BST | Vacío y ausencias | Búsqueda/borrado ausente, vaciado y reinserción; contrato de retorno, raíz y tamaño |
| BST | Orden de inserción | Ascendente, descendente, alternado y permutado; orden BST y aciclicidad después de mutaciones |
| BST | Duplicados y búsqueda | Repetición de claves según contrato real, búsqueda presente/ausente y coherencia del contenido; no imponer unicidad si el contrato no la promete |
| BST | Borrado hoja/un hijo | Hoja y nodo con un hijo, incluida raíz; conservar claves y enlaces existentes |
| BST | Borrado dos hijos | Raíz/interno, sucesor inmediato y profundo; conservar orden, contenido y referencias de padre si existen |
| BST | Altura y estructura | Topologías unilaterales, zigzag y ramificadas; altura coherente y enlaces; balance/rotaciones solo si la implementación promete AVL |

No inferir capacidades de nombres o de la especificación inventada por el modelo. El adaptador servidor declara contrato y capacidades de cada implementación integrada. Las seis familias son obligatorias para Hash/BST soportados; subchequeos como punteros de padre o balance AVL pueden ser `not_applicable` **solo antes de ejecutar**, con motivo contractual. Una capacidad obligatoria no implementada por el auditor es `unsupported` y deja cobertura parcial; nunca se excluye para mejorar un porcentaje.

El oráculo diferencial debe empezar desde el mismo estado inicial y recibir las mismas operaciones, no reaplicar la secuencia sobre una instancia ya mutada. Normalizar resultados únicamente según el contrato de la implementación, nunca para esconder discrepancias. No se añade concurrencia, TTL ni garantías de rendimiento si la implementación no las ofrece.

### 7.3. Participación acotada de Goldfish

En híbrido hay **una tarea de generación inicial obligatoria** para proponer hipótesis y prioridades, no una llamada por secuencia. Tras completar o interrumpir el primer barrido dirigido, Elefante puede crear **como máximo un Goldfish de refinamiento** si hay familias pendientes y todavía puede ejecutar trabajo. Recibe matriz estructurada de cobertura y evidencia relevante. Si no hay hueco o presupuesto, se omite con motivo; no se llama para reformular una respuesta ya válida.

El refinamiento es opcional: si falla, se conserva el plan base y se registra la ausencia de ayuda, sin simular éxito ni reintentar violaciones de seguridad. Un error obligatorio de generación inicial sigue fallando el modo híbrido, sin sustitución clásica silenciosa. En clásico se ejecuta el mismo plan determinista sin ninguna de estas tareas LLM.

El contrato LLM de propuesta permanece asesor y no acepta comandos, operaciones arbitrarias ni autoridad de ejecución. Elefante puede priorizar familias por una sugerencia; solo un planificador del servidor genera operaciones desde plantillas y dominios de valores autorizados del catálogo. No se evalúa texto del modelo ni se convierte `test_strategy` en código. Una propuesta sin traducción segura a un caso del catálogo queda `unmapped`/no ejecutada. Los casos ejecutados tienen identidad/fuente del servidor y referencia opcional a la propuesta; **la propuesta original conserva `executed=False`, `INCONCLUSIVE` y ausencia de certificado propio**.

Límites de coste LLM por ejecución: hasta una extracción si hay planteamiento, una generación inicial, un refinamiento, una causa raíz por hallazgo admitido y una redacción. Los reintentos de transporte se cuentan aparte. No se crea un trabajador de causa raíz por cada operación fallida duplicada: deduplicar hallazgos por propiedad/checker, tipo de violación y caso canónico; conservar todas las ocurrencias como evidencia. Primera versión admite como máximo 20 análisis de causa raíz; el exceso queda explícitamente sin explicación, nunca elimina hallazgos.

### 7.4. Semillas, independencia y reproducción

- Semilla maestra de 64 bits, generada por el servidor si no se proporciona o validada como entero de 0 a 2^64−1. Derivar cada semilla con un algoritmo estable documentado a partir de semilla maestra, target, versión de catálogo, familia e índice; no usar `hash()` de Python ni el LLM. Registrar versión del generador, configuración de instancia y operaciones completas para replay.
- Cada secuencia y caso dirigido empieza con una **instancia nueva** y referencia nueva. Las operaciones dentro de una secuencia comparten estado intencionalmente. Resetear también configuraciones/fuentes aleatorias propias de la implementación cuando existan.
- Dedupe por huella canónica de configuración, estado inicial y operaciones dentro de cada familia. Distintas semillas no garantizan secuencias distintas: un duplicado se registra, no incrementa la cuota de 100. Hasta 200 candidatos por familia para obtener 100 únicos; si no alcanza, registrar `insufficient_distinct_cases` y cobertura parcial, sin bucle ilimitado. Una misma ejecución puede informar varias propiedades, pero no se suma como secuencia nueva en varias familias.
- Al detectar la primera violación determinista, conservar el hallazgo inmediatamente y ejecutar **una reproducción adicional** con la misma secuencia/configuración en instancia limpia si queda presupuesto. Original + replay coincidentes: `reproduced`; replay distinto: `not_reproduced`; sin presupuesto: `not_attempted`. No borrar la violación original ni declararla falsa por un replay favorable. Un error del ejecutor/oráculo es evidencia inconclusa, no una violación estructural certificada.
- El primer hallazgo válido basta para rechazar la implementación dentro del alcance comprobado; la reproducción mide reproducibilidad, no concede al LLM veto sobre ese hallazgo. Una repetición idéntica no aumenta cobertura de casos únicos.
- Se conservan las secuencias originales; minimizar contraejemplos automáticamente y campañas para fallos concurrentes/intermitentes quedan fuera de esta versión.

### 7.5. Presupuestos y precedencia de parada

`standard` usa **30 segundos de ejecución/verificación acumulados**, incluyendo generación determinista de candidatos, construcción de instancias/oráculos, chequeos, dedupe y reproducción. Excluye tiempos de espera de tareas LLM y ensamblado/redacción. Medir con reloj monotónico en segmentos activos: esperar al LLM no consume este presupuesto ni lo reinicia. Los 600 casos no obligan a excederlo; si no caben, se informa cobertura parcial.

Procesar como máximo diez secuencias por lote y ceder control entre secuencias, además de comprobar cancelación/presupuesto antes de empezar cada caso y de llamar al refinamiento. Un caso síncrono ya iniciado puede exceder el tiempo: medir y registrar sobrepaso, no prometer deadline estricto ni preempción de operaciones arbitrarias. Un bloqueo del código integrado sigue siendo una limitación del ejecutor actual; no se introduce ejecución de código subido para resolverla.

Precedencia antes de nuevo trabajo: (1) cancelación o error/violación de seguridad obligatoria, (2) presupuesto agotado, (3) primer hallazgo válido y su único replay permitido, (4) cobertura requerida completada, (5) candidatos de una familia agotados. No esperar un mínimo de iteraciones para atender cancelación o presupuesto. El replay nunca sobrepasa un presupuesto ya agotado ni inicia otra tarea LLM.

- `counterexample_found`: parar la campaña tras el primer hallazgo y su replay, si pudo hacerse. Veredicto rechazado; cobertura normalmente parcial y resto de familias pendiente. El refinamiento no retrasa este cierre.
- `coverage_completed`: todos los casos dirigidos y las cuotas únicas requeridas ejecutados con oráculos disponibles, sin pendientes ni errores. Sin violaciones significa únicamente «sin violaciones observadas en el plan ejecutado».
- `budget_exhausted`, `insufficient_distinct_cases` o `unsupported`: cerrar parcial con cantidades y razones. No equiparar a aceptación ni convergencia; no activar fallback ni empezar trabajo extra para consumir cuotas.
- `cancelled`/`failed`: preservar snapshot y evidencia; no ejecutar narrativa de éxito.

Encontrar una excepción inesperada en un caso deja ese caso `error`, no `passed`. Un fallo técnico impide cobertura completada aun si otras secuencias pasan. Elefante continúa solo si el error está tipado como recuperable y queda trabajo seguro del catálogo; error de infraestructura/validador sin clasificación fiable detiene la campaña como fallida.

### 7.6. Contratos de cobertura e informe

Añadir `CoveragePlan`, `CoverageResult`, `CaseExecutionRecord` y `ReproductionRecord`, propiedad del servidor. Conservar perfil y parámetros efectivos, semilla y versiones, familias/casos previstos, capacidad de oráculos, secuencias únicas/duplicadas, operaciones, chequeos, fallos, errores, pendientes, presupuesto medido y razón de parada. Cada caso enlaza pasos/certificados/hallazgos reales; un certificado identifica caso, operaciones e índices comprobados, no afirma cobertura de toda la familia por una sola secuencia.

Separar tres ejes: estado del proceso (`completed`/`failed`/`cancelled`), resultado (`violation_found`/`no_violation_observed`/`inconclusive`) y cobertura (`complete`/`partial`/`not_started`). Una campaña terminada con presupuesto agotado puede tener proceso `completed` pero resultado `inconclusive` y cobertura `partial`. Un hallazgo previo mantiene `violation_found` aunque una etapa posterior falle. No mostrar `ACEPTADO` a partir únicamente de la ausencia de hallazgos en cobertura parcial; los campos heredados deben acompañarse de estos estados y el resumen autoritativo reflejar la incertidumbre.

Informar por familia, por ejemplo: «Borrado en colisión: 2/3 casos dirigidos; 47/100 secuencias únicas; 1 error; pendiente por presupuesto». Si se muestra porcentaje, es avance del plan versionado con denominador visible, **nunca probabilidad de corrección ni cobertura de líneas/ramas**. La síntesis LLM recibe esta matriz y sus limitaciones, no determina estados ni cantidades.

Modal e informe permiten inspeccionar operaciones, semilla, oráculo, chequeos y replay por caso mediante referencias. Para no superar el contexto de 256 KiB, el redactor recibe el manifiesto resumido del servidor (por familia, contadores, hallazgos y referencias), no las 600 secuencias completas. El informe descargado sí conserva cada secuencia aceptada y sus resultados; no duplicar el mismo artefacto por cada evento/paso. La referencia a un caso sigue siendo resoluble en la evidencia completa.

### 7.7. Migración y pruebas de aceptación de cobertura

La ampliación es explícita: el runner coordinado/GUI adoptan `standard` por defecto; `coverage_profile='legacy'` opcional conserva el comportamiento anterior para consumidores que lo pidan. Las llamadas directas a `AuditLoop` conservan su valor legado por compatibilidad. CLI y ambos endpoints enhanced validan perfil y semilla antes de crear trabajo; la GUI muestra perfil y semilla efectiva en informe, sin añadir un panel de presupuesto editable. La ruta histórica `/api/audit` queda sin cambios y no se presenta como campaña `standard`.

- Mismo plan/semilla/versión/configuración produce las mismas operaciones sin red externa; diferente semilla modifica candidatos, sin asumir independencia ni diversidad automática.
- Catálogo versionado con casos dirigidos por cada una de seis familias de Hash/BST. Probar umbral real, colisión real y todas las formas de borrado; un rótulo sin precondición ejercitada falla el test.
- Instancia/oráculo nuevos por caso; aserciones de estado intermedio detectan corrupción que desaparece antes del final; contrato de duplicados/retornos y AVL solo cuando corresponde.
- Un contador de llamadas LLM, semillas duplicadas, ejecuciones sin oráculo o repetir la misma secuencia no satisfacen cuotas; candidato agotado/unsupported/error produce cobertura parcial visible.
- Con presupuesto simulado suficiente, completar dirigidos y 100 secuencias únicas por familia permite `coverage_completed`; dos certificados válidos no bastan. Con reloj controlado verificar cancelación/presupuesto antes de iniciar el siguiente caso, sin depender de la velocidad de CI.
- Fallo canónico produce exactamente un replay como máximo; conservar violación con replay diferente o no intentado; no gastar presupuesto ya agotado. El LLM no puede cambiar cuotas ni ejecutar su estrategia textual.
- Máximo dos tareas de propuesta/gap-analysis (inicial + refinamiento) incluso con 600 secuencias. Refinamiento omitido/fallido no altera los contadores deterministas ni crea un éxito LLM falso.
- Snapshot, modal, descarga y narrativa muestran las mismas cantidades/semillas/estados, distinguiendo `legacy`, parcial y completo. Mantener pruebas anteriores sin red externa y añadir estas regresiones con TDD durante implementación.

## 8. Fuente común de pasos y evidencia

Añadir modelos servidor `AuditStepRecord`, `WorkerRecord` y `AuditRunSnapshot`, con versión de esquema. Cada paso tiene ID estable, fase, iteración, secuencia, agente/tarea, tipo LLM/determinista, estado, tiempos/duración, mensaje localizado, referencias de evidencia, entrada resumida segura, salida aceptada y motivo público si aplica.

Son registros de trabajo observable y resultados, **no razonamiento interno ni cadena de pensamiento**. La salida completa significa los campos aceptados del contrato y los detalles técnicos de ejecución disponibles, no prompts/respuestas crudas rechazadas. El código original, IDs, fórmulas y valores de prueba se conservan sin traducir.

Un registro por auditoría, propiedad del coordinador y accesible por el servicio, se actualiza antes de anunciar su evento. El mismo ID acompaña eventos y referencias del informe. El EventBus transporta cambios, no es la fuente única reconstruida desde un navegador o desde una cola que puede expirar.

- El registro se retiene durante la auditoría y después en la caché de ejecuciones terminadas, hasta 100 ejecuciones, con expulsión de la terminada menos reciente. No expulsar una ejecución activa para aceptar otra; si no hay capacidad, rechazar el arranque antes de crear trabajo.
- La política de retención de eventos y snapshots se coordina por `run_id`; un snapshot expirado devuelve 404 explícito. No se promete recuperación tras reinicio.
- Nuevo `GET /api/audit/runs/{run_id}/report`: snapshot en curso/parcial/final, sin repetir el informe en cada paso. Permite recuperar detalles aunque el navegador no recibiera todos los eventos.
- La respuesta final de `/api/audit/enhanced` usa el mismo ensamblador; la ruta streaming conserva respuesta de arranque y añade acceso al snapshot.
- Campos públicos añadidos a `EnhancedAuditReport`: versión, run_id, idioma, estado, pasos, trabajadores, razón de parada, advertencias, alcance y narrativa. Se preservan `base_report`, `formal_spec`, `root_cause_analyses`.
- En snapshot fallido temprano `report` puede ser nulo, pero pasos, errores y evidencia parcial ya registrada permanecen disponibles. Nunca fabricar un `AuditReport` exitoso para representar ese caso.

No se registran headers, claves, URLs privadas, configuración serializada ni texto de errores del proveedor. Los límites de entrada/salida OWASP continúan aplicándose a cada artefacto. Una entrada derivada demasiado grande para una tarea se rechaza explícitamente, sin truncar datos aceptados ni perderlos del informe servidor.

### Orden final y ausencia de autorreferencias

1. Terminar ejecución/verificación y análisis opcionales; sellar el manifiesto determinista.
2. Ejecutar redacción sobre ese manifiesto; registrar su resultado/terminal.
3. Ensamblar el informe con todos los pasos, incluido el paso de redacción.
4. Publicar `AUDIT_REPORT_EMITTED` con resumen y referencia al informe, no con una copia anidada del informe dentro de sus propios pasos.
5. El servicio publica `AUDIT_COMPLETED` para clientes compatibles y adjunta el informe final una sola vez. Los envoltorios de entrega/terminal global no se insertan como nuevos pasos de contenido.

Por tanto, el informe incluye todos los pasos de auditoría; no contiene una copia recursiva de su propia entrega. La instantánea superior aporta el estado global terminal.

## 9. Idioma de la ejecución

`output_language: Literal['es','en'] = 'es'` se valida en ambos endpoints enhanced, servicio, runner y opciones del coordinador. La selección en Ajustes se guarda localmente como preferencia y se copia al iniciar la ejecución; cambiarla no reescribe auditorías previas ni tareas activas. La UI identifica el idioma guardado en cada informe.

- Catálogo pequeño compartido por códigos para estados, fases, mensajes públicos, motivos de parada, alcance y textos deterministas conocidos; no sustituir cadenas por heurísticas.
- Los prompts usan una instrucción de idioma estática seleccionada por código validado en `system`, también en especificación, hipótesis, causa raíz y narrativa.
- La GUI localiza controles, modal y presentación del informe; fechas/números se formatean con la locale elegida.
- Se conservan identificadores, enums de API, código, expresiones formales y evidencia original. Textos técnicos ajenos al catálogo se muestran como evidencia original, etiquetada como tal, acompañados de explicación localizada cuando exista.
- No se añade una llamada de traducción por evento ni se reintenta un trabajo de auditoría solo porque una frase del modelo esté en otro idioma. El prompt y pruebas de contratos comprueban propagación; verificar calidad lingüística de un modelo real requiere prueba independiente.

El resumen final determinista describe qué se ejecutó y su cobertura limitada: «sin violaciones observadas en estas pruebas», no una garantía de corrección global. La narrativa LLM no controla esa formulación autoritativa.

## 10. Redacción LLM del informe

Añadir una tarea `audit_report` con modelo configurable igual que las tres tareas actuales; si se selecciona un modelo en la GUI, se aplica también al redactor. No implica cambiar la configuración externa del proveedor.

Contrato estructurado estricto `AuditNarrative`: resumen ejecutivo, metodología, observaciones referenciadas, recomendaciones referenciadas y limitaciones. Textos con límites compartidos, listas de hasta 50 elementos y referencias de hasta 100 IDs por sección. Cada observación/recomendación debe citar al menos un ID del manifiesto; una referencia inexistente rechaza la narrativa entera. No contiene veredicto, contadores autoritativos, nuevos certificados, estado de ejecución ni modificaciones de hallazgos.

El manifiesto contiene todos los IDs y resúmenes deterministas necesarios, distingue resultados ejecutados de propuestas no ejecutadas e incluye fallos/omisiones. Respeta el límite existente de contexto de 256 KiB. Si no cabe, la narrativa queda no disponible con motivo de presupuesto; el informe conserva detalles completos y no hace una segunda síntesis opaca.

La redacción se muestra bajo «Síntesis asistida por IA», separada de los resultados verificados. El servidor adjunta autoría, proveedor/modelo solicitado y modelo resuelto solo si el proveedor lo informa con fiabilidad, idioma y estado. Referencias válidas no garantizan que la prosa sea verdadera: las fuentes son accesibles para revisión.

Cero hallazgos permite describir únicamente la cobertura observada y sus límites. Propuestas LLM conservan `executed=False`/`INCONCLUSIVE` y nunca se convierten en pruebas por aparecer en una recomendación.

En modo clásico se muestra el informe determinista y narrativa `not_requested`; sin llamadas LLM ni falso redactor. Si una ejecución falla antes de terminar la evidencia, no se llama al redactor final: se ofrece snapshot parcial, no un informe final simulado.

## 11. Observatorio: detalle ampliado e informe

Conservar paleta, estructura y temas actuales. Cada fase/paso seleccionable ofrece «Ampliar detalle». Un paso múltiple muestra sus iteraciones/tareas; no limitarse al último evento de la fase.

```text
Generación · iteración 2                         [Ampliar detalle]
Goldfish generation-… · completado · 2,4 s

┌ Detalle del paso: generación · iteración 2 ───────────── [Cerrar] ┐
│ Estado / duración / Elefante padre / trabajador / modelo          │
│ Resumen localizado                                               │
│ [Resultado aceptado] [Evidencia original] [Eventos del paso]       │
│ Propuestas IA: no ejecutadas · referencias a registros reales     │
└──────────────────────────────────────────────────────────────────┘

Informe final
Resultados deterministas | Síntesis asistida por IA | Pasos | Límites
[Descargar informe JSON]
```

Usar `<dialog>` con nombre accesible, cierre por botón/Escape, foco inicial y restauración al disparador. Contenido desplazable, adaptable al móvil y a ambos temas, sin desbordamiento horizontal de toda la página. Abrirlo no detiene la auditoría; el paso seleccionado puede actualizarse sin robar foco ni cambiar la selección.

Modal, pestañas de informe y descarga consumen registros servidor. Se puede seleccionar un trabajador terminal para consultar su tarea. Diferenciar trabajador efímero completado, fase omitida, espera, error y cancelación.

Todo texto del modelo/usuario/evidencia se inserta con `textContent`; no interpretar HTML/Markdown, activar enlaces/imágenes ni cargar recursos sugeridos. El JSON descargado incluye informe, detalle de pasos y trabajadores del servidor; los eventos recibidos localmente pueden ser un anexo diagnóstico claramente separado, nunca la única evidencia.

## 12. Zonas de implementación y compatibilidad

- `agent/agents/`: coordinador/ejecutor Goldfish y adaptación de wrappers sin cambiar validadores.
- `agent/events/schema.py` y `bus.py`: identidades coherentes, delegación/cancelación y retención coordinada.
- `agent/schemas/audit_report.py`: contratos de narrativa, pasos y snapshot; ampliaciones aditivas del informe.
- `agent/llm/{config,prompts,problem_engine,hybrid_generator,root_cause_analyzer,providers}.py`: idioma, tarea de informe, contextos, cierre y contratos preservados; nuevo consumidor de narrativa.
- `agent/loop/{audit_loop,stopping_criteria}.py`, `agent/generator.py`, adaptadores de referencia/ejecutor y `audit_runner_enhanced.py`: delegación real, catálogo seguro, cobertura, seeds, replay, parada, evidencia y orden final; conservar API compatible y perfil legado donde §7.7 lo exige. Añadir idioma, perfil y semilla a CLI con los valores por defecto documentados.
- `gui/{main,input_safety}.py`, servicios y `gui/templates/designs/observatorio.html`: validar/propagar idioma, registro/snapshot, modal e informe.
- Tests existentes y nuevas pruebas de ciclo de vida, idioma, narrativa y DOM.

Las firmas públicas añaden argumentos opcionales al final o solo por nombre. Los fixtures se actualizan cuando representen un contrato nuevo obligatorio, sin relajar seguridad ni eliminar regresiones. Los consumidores heredados del informe siguen encontrando sus campos anteriores. No modificar archivos ajenos al alcance ni sobrescribir cambios previos; no hacer commit/push sin petición.

## 13. Evidencia exigida antes de darlo por terminado

TDD por comportamiento: observar fallo antes de implementar, pasar prueba mínima y luego suite completa.

1. Proveedores reales con transporte sintético, sin red externa: generación inicial y refinamiento cuando corresponda crean objetos/IDs distintos, llamadas reales del consumidor, contexto distinto/acotado, padre Elefante correcto y un solo terminal por trabajador. No crear una llamada por secuencia determinista. Reejecutar una instancia debe rechazarse.
2. Fallos: extracción, generación obligatoria, contrato/identidad, timeout, cancelación y cierre. No instanciar dependientes tras fallo; ningún estado activo después del terminal global. Conservar análisis válidos si falla otro hallazgo y conservar certificados ante fallo de narrativa.
3. Contexto/seguridad: configuración/credenciales ausentes de prompts/eventos/informes; datos no confiables en user; límites existentes; propuestas sin ejecución/certificación; referencias falsas/extras del redactor rechazadas sin fallback engañoso.
4. Idioma: español por defecto, inglés explícito, inválidos rechazados antes de tarea/upload, valor coherente en todas las etapas/CLI/API/informe y textos deterministas; cambio de ajuste sin alterar una ejecución activa.
5. Registro: modalidad síncrona y streaming equivalentes; recuperar informe sin reconstruir eventos del navegador; snapshots parciales y expiración explícitos; orden final sin autorreferencias ni dobles terminales; ejecuciones aisladas.
6. Navegador mediante preview tools: abrir/cerrar modal por ratón/teclado, navegar por todos los pasos, foco, escritorio/móvil y ambos temas; ver informe y descargar mismo detalle. Probar HTML hostil inerte y ausencia de peticiones de payload también en modal/narrativa.
7. Ejecutar `.venv/bin/python -m pytest -q --tb=short` y `git diff --check`; reportar fallos y advertencias por nombre. Las 373 pruebas previas y 6 subtests son un antecedente, no evidencia de esta implementación todavía inexistente.
8. Distinguir pruebas con respuestas sintéticas de inferencia real. Una prueba con modelo externo queda fuera de la ejecución automática y requiere autorización vigente para esa llamada/coste; nunca inferirla de animaciones o de mocks.
9. Cumplir la matriz de aceptación de §7.7: catálogo ejercitado, cuotas únicas, semillas y estado limpio, replay, límites de llamadas y parada parcial/complete coherente en todas las superficies.

## 14. Trabajo que queda al planificador

Elegir distribución concreta de módulos nuevos, nombres de helpers, migración incremental de wrappers, claves de traducción y tamaño de grupos de pruebas. Enumerar los IDs/casos dirigidos del catálogo versionado y el algoritmo estable de derivación de semillas conforme a §7; comprobar capacidades reales antes de definir precondiciones. No queda a su discreción reducir familias/cuotas para declarar éxito, cambiar validadores para ocultar fallos, alterar límites de autoridad, ejecutar código generado, eliminar detalle o sustituir Goldfish reales por nodos decorativos.

Tras la aprobación se prepara el plan de implementación en `docs/superpowers/plans/2026-12-05-goldfish-informes-cobertura.md`. La aprobación y planificación no significan que la implementación ya exista; no se han hecho nuevas llamadas a modelos para validarla.
