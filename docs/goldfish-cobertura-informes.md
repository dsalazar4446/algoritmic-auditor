# Cobertura determinista e informes Goldfish

## Catálogo `hash-bst-v1`

El servidor conserva seis familias obligatorias por objetivo. Cada caso dirigido parte de estado vacío; los candidatos sembrados conservan su precondición y usan entre 10 y 50 operaciones. Hay 100 secuencias únicas requeridas y como máximo 200 candidatos por familia. Las repeticiones no son confianza estadística ni prueba de corrección global.

Hash: `hash.empty` (absent_get, absent_delete, drain_reinsert), `hash.update` (new_key, overwrite, repeated_update), `hash.collision` (pair, chain), `hash.collision_delete` (head, middle, tail), `hash.rehash` (before_threshold, at_threshold, after_threshold), `hash.mixed` (alternating, key_types).

BST: `bst.empty` (absent_search, absent_delete, drain_reinsert), `bst.order` (ascending, descending, alternating, permuted), `bst.duplicates` (duplicate_update, present_absent_search), `bst.delete_simple` (leaf, internal_left_child, internal_right_child, root_left_child, root_right_child), `bst.delete_two` (root_immediate, root_deep, internal_immediate, internal_deep), `bst.structure` (unilateral_left, unilateral_right, zigzag, branched).

Cada ID dirigido completo es `<familia>.<sufijo>`. Cada secuencia registra operaciones, configuración, semilla derivada, witness y huella. Los witnesses identifican el límite de operación anterior a la observación; deben comprobarse en la estructura real, no inferirse del nombre del caso. AVL no es una garantía de este BST.

## Reproducibilidad

Semilla: SHA-256 del JSON UTF-8 compacto `['goldfish-seed-v1', master, target, catalog, family, index]`; primeros 8 bytes big-endian. PRNG `sha256-counter-v1`: SHA-256(seed de 8 bytes + contador de 8 bytes, desde cero), palabras consecutivas de 64 bits big-endian; elección por módulo del tamaño del dominio. Sin PRNG global ni `hash()` de Python para semillas/identidad.

La huella SHA-256 etiqueta tipos escalares y claves de mapas y cubre configuración, estado inicial y operaciones, no IDs ni valores aleatorios ajenos a la ejecución. No implica diversidad criptográfica ni confianza estadística. Cambiar de versión de catálogo/generador puede cambiar secuencias.

## Adaptadores y límites

Solo clases integradas exactas: Hash/BST canónicos y M1–M6 del runner enhanced. Una factory se usa para identificar clase y configuración; las instancias de cada caso se construyen desde esa clase/configuración registrada. Subclases desconocidas no se aceptan por semejanza de nombre o atributos. Código subido y propuestas del modelo no se ejecutan.

El oráculo de contenido es un diccionario independiente con retornos y excepciones compatibles. Los validadores deterministas existentes siguen comprobando invariantes. Las colisiones se buscan entre hasta 4096 enteros con la función hash real; strings/float del dominio mixto no determinan el azar. Hash comprueba carga antes de insertar: capacidad 8, umbral .75, 5 elementos antes, 6 en umbral, séptima inserción redimensiona a 17.

M3 conserva capacidad 10 y umbral 10: un dirigido puede superar 50 operaciones para observar rehash. Un candidato cuyo witness no cabe en 50 se declara unsupported, nunca aprobado ni adaptado cambiando configuración. No se garantiza preempción de operaciones síncronas.

## Coordinación y alcance integrado

`ElephantOrchestrator` existe antes de extraer la especificación y conserva las opciones, propuestas y evidencia. Cada tarea LLM instancia un `GoldfishWorker` nuevo, de un solo uso y sin conversación persistente. Son trabajadores Python asíncronos reales, no procesos del sistema operativo ni aislamiento OS. Solo hay un trabajador LLM activo por ejecución; distintas ejecuciones pueden coexistir.

Por auditoría híbrida: hasta una extracción (si hay planteamiento), una generación inicial obligatoria, hasta un refinamiento, hasta 20 análisis de hallazgos secuenciales y hasta una síntesis final. El modo clásico no crea trabajadores LLM. Un fallo obligatorio interrumpe dependencias sin fallback determinista; fallos opcionales conservan resultados deterministas. Tareas LLM, peticiones HTTP/reintentos, secuencias, operaciones y replay son unidades distintas: 600 secuencias no provocan 600 llamadas al modelo.

Cada tarea dispone de `timeout_seconds * (max_retries + 1) + max_retries * (max_retries + 1) / 2` segundos para operación y validación, más cierre acotado por `timeout_seconds`. Esto no es un deadline global. El perfil estándar acumula 30 segundos activos de generación determinista, instanciación, oráculos, checks, deduplicación y replay; excluye esperas LLM. Cede control entre secuencias; no puede preemptar una operación síncrona bloqueada.

Se conserva inmediatamente el primer contraejemplo y se intenta como máximo un replay limpio, sin sumar únicos. Un replay ausente o discordante no borra el hallazgo. Casos duplicados, unsupported, errores y casos sin checks no completan cuotas. Una ejecución sin hallazgos pero con cobertura parcial es inconclusa, no aceptación. Los estados de proceso, resultado de auditoría y cobertura son ejes independientes.

## Informe, idioma y recuperación

El runner/CLI/GUI coordinados usan `standard` por defecto; `AuditLoop` directo conserva `legacy`. El perfil legado no acredita cobertura estándar. `output_language` (`es` predeterminado o `en`) y semilla efectiva se fijan al iniciar; cambiar la preferencia del navegador solo afecta la siguiente auditoría. IDs, enums, operaciones y evidencia técnica se conservan literalmente.

El registro servidor es fuente de verdad. `GET /api/audit/runs/{run_id}/report` devuelve `AuditRunSnapshot` versión 2, incluidos pasos, trabajadores, `report` y `partial_evidence`. Puede existir evidencia con `report: null` ante fallo temprano. La descarga JSON reproduce ese snapshot, no un informe reconstruido desde eventos. Los eventos son diagnóstico/entrega y su pérdida no cambia la auditoría. El modal nativo muestra pasos y referencias con texto inerte; Escape, cierre o desconexión no cancelan la ejecución. La cancelación es explícita.

Retención en memoria de hasta 100 ejecuciones, expulsando la terminal menos recientemente consultada, nunca activas. Snapshot y eventos expiran juntos; reiniciar pierde la retención. Un run desconocido/expirado da 404; reservar cuando todas las plazas están activas da 409.

La síntesis IA se presenta separada como orientativa. Solo consume un manifiesto acotado de evidencia aceptada; referencias inventadas o exceso de tamaño la hacen no disponible sin alterar certificados. El manifiesto omite operaciones completas y certificados aprobados para caber en 256 KiB; el snapshot los conserva. `finding_id` identifica el hallazgo actual; `mutant_id` sigue identificando la mutación histórica. Que un JSON cumpla esquema y sus referencias existan no prueba que la prosa sea verdadera.

## Verificación y límites

Pruebas locales con proveedores/consumidores reales y transporte HTTP sintético: Hash/BST sanos, M1–M6, cuotas, duplicados, presupuestos, cancelación, fallos opcionales, idiomas, perfil legado, contratos API y DOM Chromium real. No se ha medido resistencia de un modelo real ni realizado inferencia externa para estas pruebas. Sin garantías estadísticas, corrección universal, ejecución de adjuntos o arreglos, ni aislamiento de procesos.
