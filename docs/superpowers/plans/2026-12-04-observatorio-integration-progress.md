# SDD ledger — plan: /Users/gondowan/.claude/plans/bubbly-launching-mitten.md

## Estado al 2026-12-04
- Integración en la rama existente `design/tres-propuestas-html`; ningún commit, push ni worktree nuevo. Se preservan cambios previos y propuestas alternativas.
- Integración funcional implementada; revisión independiente realizada y fallos importantes corregidos. Limitación respecto al plan: los roles GEE tienen dependencias secuenciales; no hay planificación autónoma concurrente ni política general de retry. No se declara cumplida esa parte del alcance original.
- Las regresiones iniciales fallaron 6/6: bus global sin entrega, replay inexistente, parámetros de ejecución ausentes, raíz antigua, historial ausente y subida borrada antes del runner. Tras corregir los límites, pasan.
- Regresiones cliente RED→GREEN: nombres FormData, aislamiento por ejecución, deduplicación, fases minúsculas, ciclos GEE repetidos, selección separada del progreso y reporte anidado. Cierre de `.session-bar` también RED→GREEN.
- Suite completa final: `python3 -m pytest -q` → 162 passed, 6 subtests passed, 2 warnings (2.19 s); aviso adicional pytest-asyncio por loop_scope no configurado. Advertencias: Starlette/httpx deprecado y TestSchema no coleccionable.

## Decisiones
- Ruling: conservar los tres HTML independientes y JS inline de Observatorio — mantiene la entrega aprobada y evita alterar los otros dos prototipos — cuesta mantenimiento de un cliente sin bundler.
- Ruling: el historial/replay es acotado en memoria (100 ejecuciones, 10.000 eventos por ejecución), no persistencia — basta para reconexión/polling del proceso actual — reinicios o expulsión pierden historial.
- Ruling: mostrar hipótesis, invariantes, operaciones, certificados y causas raíz, no pensamiento interno privado — trazabilidad verificable — no presenta una transcripción de razonamiento interno.
- Ruling: distinguir archivo adjunto de implementación auditada — el runner actual analiza texto adjunto pero ejecuta referencias integradas — no se ofrece ejecución arbitraria ni auditoría real del archivo subido.
- Ruling: roles GEE especializados con dependencias secuenciales — generador, ejecutor y evaluador requieren el resultado anterior — no se afirma concurrencia autónoma entre estos roles.
- Ruling: causa raíz omitida se etiqueta como omitida — no inventar ejecución o éxito — la métrica puede mostrar 5/6 en una auditoría correcta.

## Prueba en aplicación real
- `preview_start("gui-server")` ejecuta Uvicorn y sirve Observatorio en `/`; puerto 8000 ocupado, preview asignó 8002.
- HASH_TABLE y BST clásicos desde formulario: 30 eventos, 2 iteraciones, informe y agentes visibles; causa raíz omitida.
- Dos POST concurrentes reales: HASH_TABLE y BST, 30 eventos por run, ambos AUDIT_COMPLETED y sin mezcla de IDs.
- WebSocket reemplazado temporalmente por transporte fallido durante comprobación: recuperación HTTP completa, 30 IDs únicos y reporte BST. Restaurado después.
- Click de fase selecciona logs relacionados sin alterar fase ejecutada; descarga inspeccionada: report.base_report, root_cause_analyses y 30 eventos crudos.
- Cuatro vistas × dos temas a 1440 y 390 px: una vista visible y sin overflow horizontal. Viewport restaurado.
- WebSocket nativo comprobado explícitamente con conexión tardía: 30 eventos, IDs únicos, run aislado y AUDIT_COMPLETED.
- Compatibilidad `/api/audit` BST: HTTP 200, summary y detection_matrix presentes (3 VP, 1 VN).
- Consola, red y servidor sin errores al terminar esas pruebas.
- No se ha comprobado inferencia LLM real contra Ollama/OmniRoute en esta pasada; no se debe afirmar disponibilidad del proveedor.

## Revisión
- Dos intentos de revisión (Opus/Sonnet) terminaron antes de ejecutar por cuota 429. El tercer revisor (fork) sí completó la revisión y encontró tres fallos importantes.
- Final: fixed replay/live desordenado — test_replay_and_live_are_serialized_per_socket RED→GREEN; lock por socket; suite 162 passed.
- Final: fixed pérdida del informe por causa raíz opcional — test_optional_root_cause_failure_preserves_deterministic_report RED→GREEN; suite 162 passed.
- Final: fixed cancelación inmediata sin limpieza/evento terminal — test_immediate_cancellation_finalizes_before_runner_start RED→GREEN; suite 162 passed.
- Final: cliente RED→GREEN para mezcla HTTP/WS ordenada, cursor consecutivo, evento terminal retenido hasta completar huecos, fase de explicación fallida y constructor WebSocket bloqueado. El caso de fase fallida original era débil: se reforzó con AGENT_STARTED antes del fallo y reprodujo el defecto real antes de corregirlo.
- Ruling: un prefijo perdido en el historial HTTP detiene la visualización con error explícito, sin inventar traza completa — la retención acotada puede eliminar eventos — exige una nueva auditoría si el prefijo expiró; no cancela el trabajo backend.
- Final: minor (deferred): RootCauseAnalyzer usa get_model_for_task('root_cause_analyzer'), pero la clave reconocida es 'root_cause'; override específico preexistente no respetado.
- Navegador final: BST con transporte nativo (30 eventos ordenados) y HASH_TABLE con constructor WS bloqueado (30 eventos por HTTP, informe completo); estado 'Causa raíz: No disponible' comprobado con eventos controlados y restauración posterior del estado real.
- Cuatro vistas × dos temas × 1440/390 px verificadas de nuevo: una vista visible y sin overflow; viewport restaurado. Capturas visuales compartidas, consola/red/logs sin errores en las comprobaciones.
- Límite de verificación: reiniciar gui-server fue denegado por permisos; no se intentó eludirlo. El navegador comprobó el HTML actualizado servido por el proceso existente, no la carga de los últimos cambios Python. Estos sí pasaron las pruebas de integración de la suite.
- Lectura Obsidian no disponible en herramientas; no se modificó `_resumen.md` sin leerlo. El intento final de añadir bitácora falló con `fetch failed`; registro conservado aquí. No se guardan secretos.
