# Propuestas HTML Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Entregar tres prototipos HTML autónomos para comparar organización y navegación.

**Architecture:** HTML semántico, CSS inline y JavaScript local sin dependencias. El mismo escenario determinista y contrato de eventos en tres composiciones. No integrar backend.

**Tech Stack:** HTML, CSS, JavaScript; Python http.server solo para previsualización.

**Spec:** Plan aprobado en esta sesión: tres propuestas (Observatorio, Bitácora de misión, Mesa de análisis), cada una con temas Espacio profundo/Luz estelar, español, vistas hash y logs junto al gráfico.

## Global Constraints
- Sin dependencias externas, peticiones de IA, credenciales ni ejecución de archivos.
- Preservar frontend y prototipos existentes; no commit ni push.
- Demostración explícita, correlación bidireccional fase/log y controles accesibles.

## Review Focus
- Almacenamiento bloqueado: alternar tema aún funciona.
- Pausar/reanudar/reiniciar: no duplicar temporizadores ni eventos.
- Filtro sin coincidencias: enseñar recuperación y conservar estado.
- Pantalla estrecha: ni gráfico ni logs desaparecen.
- Texto introducido: insertar como texto, nunca HTML ejecutable.

### Task 1: Tres prototipos y contexto visual
**Files:** crear `gui/templates/designs/{observatorio,bitacora_mision,mesa_analisis}.html`, `PRODUCT.md` y contrato en `.impeccable/`; modificar `.claude/launch.json` conservando la configuración existente.
**Interfaces:** escenario de eventos `{id,phase,time,level,message}`; `render()`, `start()`, `pause()`, `reset()`, `selectPhase(index)`; rutas `#supervision`, `#nueva`, `#evidencias`, `#ajustes`.
- [ ] Crear y comprobar contrato: tres composiciones, misma funcionalidad y datos.
- [ ] Construir documentos autocontenidos y servidor estático de previsualización.
- [ ] Comprobar estáticamente recursos locales, idioma y unicidad de IDs.
- [ ] Verificar en Browser temas, reproducción, correlación, filtros, formulario y navegación.

### Task 2: Verificación y entrega
**Files:** documentación `DESIGN.md` y `.impeccable/design.json`; capturas de revisión cuando la herramienta permita guardarlas.
**Interfaces:** consumir los tres HTML sin modificación backend.
- [ ] Revisar escritorio y móvil, ambos temas, consola y red.
- [ ] Probar almacenamiento denegado y reinicio repetido; documentar cualquier límite.
- [ ] Ejecutar detector una vez y revisión independiente; corregir hallazgos materiales.
- [ ] Documentar tokens y variantes, entregar tres HTML y enlaces. Sin commit.
