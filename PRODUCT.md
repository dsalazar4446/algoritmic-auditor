# Auditor Algorítmico Híbrido

<!-- impeccable:product-schema 1 -->

## Platform
web

## Product Purpose
Auditar tablas hash y árboles binarios de búsqueda mediante hipótesis falsables y validación determinista. La interfaz permite configurar una auditoría, seguir el ciclo generador–ejecutor–evaluador y consultar evidencias.

## Capabilities and Constraints
El código existente usa FastAPI y permite modo clásico e híbrido, elección Hash/BST, planteamiento, archivo opcional y proveedor. Las propuestas de diseño son tres documentos HTML independientes: no ejecutan auditorías, no suben archivos y no se conectan al backend. Sus datos deben identificarse como demostración.

## Brand Commitments
Español predeterminado. Paleta interestelar según imagen aportada: marrón, óxido, petróleo y verde grisáceo; no azul/violeta. Valores extraídos aproximados: #4b2816, #743724, #101f22, #1e3338, #586866, #889393. Dos temas por propuesta: Espacio profundo y Luz estelar. Actividad agéntica y logs deben tener igual prioridad y correlación, no relegar los logs al pie de la aplicación.

## Operating Context
Comparación de tres alternativas antes de elegir el frontend de producción. Observatorio prioriza supervisión; Bitácora de misión, seguimiento por etapas; Mesa de análisis, investigación de evidencias. La audiencia específica no se ha confirmado; se diseñan para la operación descrita, sin inventar roles.

## Evidence on Hand
README.md describe el ciclo GEE, validadores y banco de mutantes. gui/main.py y gui/services/audit_service.py documentan las capacidades actuales. Las propuestas anteriores son trabajo preexistente y no deben sobrescribirse.

## Product Principles
- Ningún estado de demostración se presenta como ejecución real.
- Una fuente de eventos alimenta actividad, evidencia y logs.
- Controles familiares, navegación accesible y prioridad para el trabajo.
- La elección de un prototipo no está decidida: las tres alternativas siguen abiertas.
