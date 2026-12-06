# Progreso — plan: docs/superpowers/plans/2026-12-04-propuestas-html.md

Ruling: El plan ya está aprobado; se ejecuta aquí, sin una segunda ronda de selección ni sesiones adicionales — las tres variantes constituyen la comparación solicitada, no trabajos independientes — el riesgo es preferir otra organización, que seguirá siendo elegible.
Ruling: Se crea rama design/tres-propuestas-html, no worktree ni commits — las instrucciones superiores solo permiten worktree solicitado expresamente y prohíben commits no pedidos — los archivos quedan sin confirmar.
Ruling: Han aparecido otros archivos de propuestas y configuración durante la exploración; se preservan también proposal_2_observatorio.html, proposal_3_laboratorio.html y gui/design_preview.py — no son los nombres aprobados para este entregable — el coste es coexistencia de propuestas previas.
Pre-flight: tarea 2 consume tres HTML autónomos producidos por tarea 1; interfaz de eventos y rutas coincide.

2026-12-04 — Corrección cromática solicitada por el usuario: imagen de referencia muestreada, tonos #4b2816/#743724/#101f22/#1e3338/#586866/#889393. Se retira azul/violeta de los tres nuevos HTML; derivados claros/oscuros por contraste.
Verificación: test de paleta falló en tres variantes antes de corregir; después suite 97 passed, 6 subtests. Advertencias preexistentes pytest-asyncio y TestSchema.
Browser: 12 combinaciones (3 composiciones × 2 temas × 1440/390 px) sin overflow; estados y texto visibles. Botones: contraste 8.73:1; texto secundario estable >7:1 sobre panel. La primera medición durante transición produjo falsos negativos; repetir tras 220 ms confirmó colores finales.
Ruling: revisión independiente intentada con Opus y Sonnet, ambas rechazadas por cuota 429 — se documenta revisión del autor, no se inventa aprobación externa — menor independencia de la comprobación.
Revisión del autor: se detectó solapamiento de etapas con leyenda tras ampliar tipografía; ajustadas alturas. Browser confirma noOverlap=true para las seis combinaciones composición/1440/390. Se preserva alineación escritorio.
Documentados DESIGN.md y .impeccable/design.json como sistema de prototipos, sin elección de producción. Sin commits, push ni integración backend.
Límite: apertura file:// no probada; autonomía comprobada estáticamente sin recursos externos. Revisión independiente no completada por indisponibilidad del servicio.
Decisión visual: briefing interestelar y tres composiciones aprobadas prevalecen sobre selección aleatoria. Concept seed ejecutado, referencia seed:c4bb68cdd8c70b6a. Diagramas con énfasis de estado y texto, sin paleta categórica multiserie.
