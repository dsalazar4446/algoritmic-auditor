# Defensas LLM y prevención por capas OWASP — 2026-12-05

## Cambio aplicado

- `generate_structured(prompt, schema, model, temperature)` conserva sus argumentos existentes y admite `system_prompt` y `extra_messages` como argumentos solo por nombre.
- OmniRoute envía la política y el esquema en un mensaje `system`; la entrada permanece íntegra en el mensaje `user`.
- El historial opcional solo admite mensajes de texto `user`/`assistant`, sin campos adicionales. Rechaza roles de política y herramientas antes de la petición HTTP. Es una API interna, no una opción expuesta al formulario.
- Ollama usa el campo nativo `system` de `/api/generate`. Con historial usa `/api/chat`, manteniendo roles y esquema JSON.
- **OpenAI, Anthropic (Claude) y Google Gemini** añadidos como proveedores HTTP nativos con salida estructurada vía JSON schema. Cada uno implementa `health_check`, `get_available_models`, `generate_structured`, `generate` y `generate_stream` siguiendo el contrato de `HTTPProvider`. Registrados en `ProviderRegistry` y creados por `create_provider`.
- AutoProvider propaga las opciones al backend elegido. Las llamadas antiguas sin opciones siguen funcionando.
- Especificación, generación de hipótesis y causa raíz usan política y ejemplos estáticos separados del contexto, serializado como `{"untrusted_data": ...}`. Los builders conservan retorno `str` y ofrecen `data_only=True` para esos consumidores.
- El generador envía directamente la especificación, sin duplicar el código dentro de ella. Sus instrucciones y ejemplos ahora coinciden con el objeto `{"hypotheses": [...]}` exigido por el esquema.

## Validación determinista del algoritmo

- La selección explícita `HASH_TABLE` o `BST` debe coincidir con `FormalSpec.algorithm_type`. Una salida `GENERIC` tampoco satisface una selección concreta. No se infiere la selección mediante palabras del planteamiento.
- `expected_target=None` o `GENERIC` conserva la extracción independiente sin restricción de tipo.
- La extracción comprueba resultados de IA, AST y fallback fuera del manejador de errores del LLM: una discrepancia no activa una sustitución silenciosa. El runner, el bucle y el generador híbrido también comprueban la coherencia antes de continuar; el bucle la repite al arrancar por si cambió la especificación.
- El error público solo indica el tipo solicitado y el recibido. El servicio streaming termina con `AUDIT_FAILED` en especificación, sin proponer hipótesis ni emitir certificados, y limpia el archivo temporal.

## Evidencia y alcance

Las pruebas usan proveedores reales con `httpx.MockTransport`: inspeccionan el JSON HTTP saliente y validan respuestas sintéticas. Cubren intentos de cerrar delimitadores, suplantar roles, añadir historial con `system`/`tool`, propagación de AutoProvider, ambos endpoints de Ollama y las tres etapas consumidoras. Se observó el fallo antes de implementar los parámetros y antes de conectar los consumidores.

Se conservan las pruebas existentes de respuestas inválidas y errores públicos sin contenido privado. No se enviaron estos casos a modelos externos ni se modificaron credenciales. No se ejecutó código generado.

Las 19 pruebas nuevas de `tests/test_spec_consistency.py` cubren discrepancias con fallback activado/desactivado, tipos coincidentes o sin restricción, AST, fallback, entradas vacías, consumidores directos, mutación previa al arranque y el ciclo de fallo/limpieza del servicio. Se observaron fallar antes de implementar las validaciones. La suite completa terminó con **241 passed, 6 subtests passed**, sin fallos, en 3,29 s; conserva dos advertencias de Starlette/colección y el aviso de configuración de pytest-asyncio. `git diff --check` terminó sin errores.

## Límites explícitos

- Esto es defensa en profundidad, no un detector ni una garantía de inmunidad frente a prompt injection. El modelo todavía puede producir texto engañoso o sugerir comandos peligrosos; no se añade una lista negra que prometa eliminarlos.
- JSON/Pydantic comprueba estructura, no verdad, corrección semántica ni seguridad de una sugerencia.
- Las propuestas y arreglos siguen siendo texto asesor. Este cambio no amplía permisos, herramientas, ejecución ni certificación determinista.
- La comparación determinista garantiza identidad del tipo, no que las invariantes describan correctamente el problema ni que el código implemente ese tipo. Una salida con el tipo correcto todavía requiere revisión y verificación de sus afirmaciones.
- Las rutas de texto libre y streaming no cambian; el nuevo contrato se aplica a generación estructurada.
- Los builders usados en modo combinado por clientes antiguos no ofrecen por sí solos la frontera de roles. Los tres consumidores internos sí usan el modo separado.
- No se mide resistencia de un modelo real ni se afirma una prueba end-to-end nueva de OmniRoute. La comprobación HTTP anterior recuperó eventos, pero no activó una discrepancia: sin planteamiento, el runner usa la especificación predeterminada del target aunque haya un archivo adjunto. No se cuenta como evidencia del rechazo por identidad. Ese rechazo se verifica en los contratos automatizados.

## Ampliación OWASP aplicada

Referencia: [LLM Prompt Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html). Se aplican las medidas pertinentes al auditor; no se afirma cumplimiento integral ni inmunidad.

| Área OWASP | Estado | Aplicación y alcance |
|---|---|---|
| Separación de instrucciones/datos | Ya cubierta | Política estática en system, contexto JSON en user; historial sin roles de política/herramientas. |
| Validación de entradas | Nueva | Presupuestos UTF-8 y cuerpo HTTP antes del multipart; uploads acotados, UTF-8 estricto y limpieza. Revalidación para consumidores directos. |
| Normalización y contenido codificado | Nueva, informativa | Copia NFKC, conteo de controles invisibles y candidatos Base64/hex de una capa. No altera originales ni bloquea ejemplos educativos por palabras. |
| Validación/monitorización de salidas | Ampliada | Transporte estructurado acotado, modelos estrictos, rangos/listas/textos limitados; rechazos explícitos sin reintento ni fallback de seguridad. |
| Contención de autoridad | Ampliada | IDs, target, source y metadata de hipótesis pertenecen al servidor. El modelo no puede añadir executed/certificates/status. Causa raíz debe conservar finding_id. |
| HTML/Markdown y exfiltración visual | Ya cubierta, verificada | Cinco superficies usan textContent; no interpretan scripts, imágenes, enlaces Markdown ni javascript:. Descarga mediante blob JSON local. |
| Mínimo privilegio y supervisión humana | Ya cubierta | Propuestas asesoras INCONCLUSIVE, no ejecutadas ni certificadas. Aplicar sugerencias requiere revisión externa a este flujo. |
| Monitorización privada | Ampliada | Errores públicos fijos y logs de límites/señales sin payload. Se retiran excepciones/cuerpos del camino estructurado y la impresión del planteamiento del runner. |
| Herramientas ejecutables/RAG/multimodal/memoria conversacional persistente | No aplicable a este cambio | No se incorporan estas capacidades. La evidencia de auditoría no es una fuente RAG de instrucciones del modelo. |
| Modelo guardián/clasificador de ataques | No añadido | No es una frontera de autorización; añadirlo introduce coste y falsos positivos. Screening no sustituye contratos ni permisos. |

### Presupuestos operativos

Se rechaza el exceso; no se trunca el input nuevo silenciosamente. KiB = 1024 bytes.

| Frontera | Límite |
|---|---:|
| Planteamiento | 16 KiB UTF-8 |
| Código adjunto/contextual | 64 KiB UTF-8 |
| Modelo seleccionado | 200 caracteres y 800 bytes UTF-8 |
| Contexto JSON por etapa | 256 KiB |
| Historial interno | 16 mensajes, 64 KiB de contenido acumulado |
| Cuerpo HTTP de ambos endpoints enhanced | 1 MiB real, antes del parser multipart |
| Respuesta HTTP de generación estructurada | 512 KiB de bytes decodificados |
| Contenido textual del modelo | 128 KiB |
| Hipótesis por lote | 1–20; validar lote completo antes de seleccionar |
| Listas de especificación/patrones de causa raíz | Hasta 50 elementos |
| Identificadores de salida | 200 caracteres |
| Texto descriptivo por campo | 8 KiB UTF-8 |
| Código sugerido/referencia en salida | 32 KiB UTF-8 |
| Planteamiento en salida | 16 KiB UTF-8 |

El límite de código de salida es deliberadamente menor que el de entrada: el proveedor no debe devolver todo el adjunto como referencia. Los límites pueden rechazar trabajos legítimos grandes y no clasifican ataques. La lectura HTTP cuenta bytes reales, incluso sin Content-Length; cancelación y rechazo cierran el response. Las rutas de texto libre/discovery no reciben estos nuevos límites.

### Evidencia automatizada final

Comando: `.venv/bin/python -m pytest -q --tb=short`.

Resultado final: **373 passed, 6 subtests passed**, sin fallos, en 3,82 s. `git diff --check` sin errores. Persisten StarletteDeprecationWarning por TestClient/httpx, PytestCollectionWarning por TestSchema y el aviso previo de pytest-asyncio sobre asyncio_default_fixture_loop_scope; no se cambian dependencias por estas advertencias.

- `tests/test_owasp_inputs.py`: bytes exactos/+1, UTF-8 inválido/multibyte, corpus educativo/roles/Unicode/codificación, contexto agregado, rechazo HTTP antes del servicio, cuerpo sin longitud y limpieza del upload ante error o cancelación antes de transferirlo a la tarea.
- `tests/test_owasp_transport.py`: OmniRoute y Ollama reales con MockTransport; tamaño HTTP/contenido/JSON inválido, cierre, corte de lectura, cancelación e historial; rechazos sin reintentos ni marcadores privados.
- `tests/test_llm_output_contracts.py`: extras, tipos/rangos, límites de listas/texto, autoridad del servidor, lotes completos antes de truncar, identidad de hallazgo y privacidad; incluye fallback activado/desactivado.
- `tests/test_owasp_empty_batch.py`: lote vacío rechazado como contrato, sin reemplazarlo por hipótesis fallback.
- Se mantienen `tests/test_prompt_boundaries.py`, `tests/test_spec_consistency.py` y `tests/test_strict_hybrid.py` para roles, coherencia y propuestas sin ejecución/certificación.
- Durante la regresión se actualizaron fixtures de éxito que omitían campos requeridos o usaban un finding_id ajeno. La expectativa antigua de error crudo se sustituyó por LLMStageError controlado, no se volvió a exponer el mensaje del proveedor.
- Se observaron fallar las pruebas nuevas de lote vacío y limpieza por cancelación antes de corregir esas dos rutas; ambas pasan en la suite final.

### Evidencia en navegador real

Aplicación en localhost, sin llamar a un modelo ni añadir endpoints de prueba:

1. POST real a `/api/audit/enhanced/stream` con 16385 caracteres ASCII de planteamiento: **HTTP 413** y mensaje fijo de límites. El error de consola asociado a esa respuesta es esperado; no hubo errores del servidor en la inspección.
2. Fixture `tests/owasp_dom_probe.js`, ejecutada como diagnóstico con los handlers y renderizadores reales de Observatorio. Eventos/informe sintéticos incluyen script, img/onerror, Markdown y javascript:.
3. En logs, detalle, hipótesis, tabla de evidencia y JSON: texto conservado, **cero nodos de payload activos y cero peticiones `/__owasp_probe`**. En JSON se comprueba la representación escapada reversible, no una coincidencia literal sin escapes. La primera aserción del probe confundía esa representación con pérdida de texto; se corrigió el test, no el renderer.
4. Snapshot, captura y registro de red confirman la visualización como texto. Estos datos son sintéticos: no corresponden a una auditoría real ni prueban resistencia semántica del modelo.

### Límites y estado operativo

- Un modelo todavía puede inventar invariantes, explicaciones o sugerencias peligrosas dentro de campos válidos. Contratos y aislamiento de autoridad contienen efectos; no garantizan veracidad.
- No se filtran universalmente secretos desconocidos que una persona incluya en el código/planteamiento. Evitar enviarlos al proveedor sigue siendo responsabilidad operativa.
- El código adjunto es contexto; la implementación ejecutada la elige instance_factory. SandboxRunner no es aislamiento de sistema operativo.
- No se ejecutaron nuevas llamadas a modelos externos en esta ampliación, ni código generado; no se modificaron credenciales, ni se hicieron commits/push.
- Obsidian devolvió `fetch failed`; no se pudo añadir la bitácora. No se abrió la bóveda directamente.
- El intento de detener el preview fue denegado por permisos; no se intentó otra vía. El preview permanece abierto con datos de prueba sintéticos.

