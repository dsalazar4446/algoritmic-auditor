# OmniRoute — verificación de WebSocket

Fecha: 2026-12-04. Investigación local de solo lectura; implementación HTTP pausada por petición del usuario.

## Evidencia del servidor instalado
- `http://127.0.0.1:20128/api/v1/ws?handshake=1` responde HTTP 200 y anuncia `/v1/ws`, mensajes `request` con `id`/`payload` y cancelación `cancel`. La respuesta de descubrimiento indica `authenticated: false`; no prueba inferencia.
- Los upgrades reales a `/v1/ws` y `/api/v1/ws` terminan en `ECONNRESET`/cierre 1006, sin upgrade 101. El entrypoint instalado `dist/server-ws.mjs:182-204` intercepta Responses y Live, pero no implementa un puente genérico para `/v1/ws`.
- `ws://127.0.0.1:20128/v1/responses` acepta upgrade 101. Enviar únicamente JSON malformado (`{`, sin prompt ni modelo) devuelve `response.failed` con código `invalid_json`; cierre limpio 1000. Esto demuestra transporte/protocolo local, no autenticación ni generación.
- El puente usa mensajes `response.create` y eventos Responses, incluidos `response.completed`/`response.failed`. El código instalado exige que el destino resuelto sea `codex`; otro proveedor produce `codex_ws_provider_required`. Existen casos que exigen HTTP/SSE (`responses_websocket_http_fallback`), como quota-share; las leases gestionadas también requieren HTTP.
- `127.0.0.1:20132/live-ws` es otro servicio: eventos del dashboard, no inferencia. El descubrimiento indica sesión dashboard o clave con permiso manage; no es apropiado para este proveedor del auditor.

## Fuentes locales
- `src/lib/ws/handshake.ts`: extracción Bearer/query y autorización configurable.
- `src/server/ws/liveServer.ts:1-17`: protocolo de eventos del dashboard.
- `scripts/dev/responses-ws-proxy.mjs:419-437, 668-783, 1046-1172`: framing, prepare y upgrade.
- `dist/server-ws.mjs:132-204`: wiring de upgrade real.
- Bundle instalado `dist/.build/next/server/chunks/_1crb_sloyspyr._.js`: comprobación Codex, autenticación, políticas y requisitos HTTP.

## Conclusión y límites
Socket es viable para una integración específica Codex, no está verificado como reemplazo general de OmniRoute/combos. No modificar el servidor global para reparar el endpoint anunciado sin autorización. Para conservar selección de proveedores y combos, se recomienda HTTP y opcionalmente SSE para deltas; el WebSocket Observatorio ↔ backend del auditor ya cubre los eventos de ejecución.

No se leyeron ni copiaron credenciales globales ni se enviaron prompts o información del proyecto. No se verificó autenticación, catálogo autenticado ni inferencia real. No hubo cambios de producto durante esta investigación. Los cambios parciales previos de configuración/dependencias/tests siguen pendientes; el adaptador de producción continúa provisional y las pruebas HTTP aún no están implementadas en verde. Sin commit ni push.
