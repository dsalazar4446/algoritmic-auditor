# Pruebas reales de OmniRoute — 2026-12-04

## Entorno
- Instancia nueva: http://localhost:8005 (`omniroute-three-cases`).
- Modo híbrido, proveedor OmniRoute, modelo manual vacío; predeterminado `auto`.
- Clave cargada desde la configuración actual, sin mostrarla ni modificar `.env`.
- Casos lanzados desde el formulario del navegador; informes y eventos consultados por ejecución.
- Catálogo: consulta correcta, HTTP 200 de la API de la aplicación, proveedor disponible y 49 identificadores.

## Resultados

| Tema | Ejecución | Tiempo de interfaz | Eventos | Propuestas IA | Certificados deterministas | Hallazgos estructurales |
|---|---|---:|---:|---:|---:|---:|
| Tabla hash: colisiones y eliminación | `89f7e680` | 22 s | 47 | 17 | 2 (HashValidator) | 0 |
| BST: orden, búsqueda y eliminación | `77705211` | 17 s | 47 | 17 | 2 (BSTValidator) | 0 |
| Caché de sesiones: TTL | `ac480d50` | 22 s | 48 | 18 | 2 (HashValidator) | 0 |

Las tres auditorías terminaron con `AUDIT_COMPLETED`, generación IA exitosa y sin eventos de fallo. El tipo de algoritmo de la especificación coincide con el solicitado en los tres casos.

Todas las propuestas IA quedaron `INCONCLUSIVE`, con `metadata.executed=false`. Ninguna recibió `VERIFICATION_CERTIFIED`. Los seis certificados corresponden exclusivamente a hipótesis deterministas ejecutadas.

## Planteamientos utilizados

### Tabla hash
Analiza una tabla hash con encadenamiento. Considera varias claves que colisionan en la misma cubeta. Propón pruebas para eliminar el primer, el intermedio y el último elemento sin perder las demás entradas. Incluye eliminar una clave inexistente, actualizar una existente y comprobar la consistencia del tamaño.

### BST
Analiza un árbol binario de búsqueda usado como catálogo de productos con identificadores únicos. Propón pruebas de inserción y búsqueda, recorrido en orden y eliminación de una hoja, un nodo con un hijo y otro con dos hijos. Incluye árbol vacío y claves duplicadas. Distingue la propiedad de orden de cualquier garantía de balanceo.

### TTL
Una caché de sesiones usa una tabla hash y requiere que cada sesión expire a los 30 minutos. Propón pruebas justo antes, durante y después del vencimiento, renovación de sesiones y eliminación de claves expiradas que colisionan con claves vigentes. Distingue qué requisitos necesitan un reloj simulado y cuáles son propiedades estructurales de la tabla.

## Límites de la verificación
- Se auditaron las implementaciones de referencia integradas, no código aportado por el usuario.
- La IA propuso casos temporales de vencimiento, renovación y límite exacto de 1800 segundos. Son hipótesis no ejecutadas, no defectos demostrados.
- No se comprobó funcionamiento de TTL ni semántica temporal: falta un contrato de ejecución y reloj simulado.
- Causa raíz omitida al no haber hallazgos; la interfaz muestra 5/6 etapas completas por esa omisión, no por un fallo.
- Consola del navegador sin errores.

## Regresión automatizada
`206 passed, 2 warnings, 6 subtests passed in 3.33s`.

También se emitió el aviso de pytest-asyncio por alcance de bucle no configurado. Los otros avisos son la deprecación de Starlette/httpx y la colección de `TestSchema`. `git diff --check` terminó sin errores.

No se modificó código funcional ni `.env` durante estas pruebas. Solo se añadió la configuración de lanzamiento de la instancia y este informe. Sin commits ni push.
