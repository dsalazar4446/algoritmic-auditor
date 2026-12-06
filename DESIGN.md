---
name: Auditor Híbrido — propuestas interestelares
description: Sistema compartido por tres prototipos de comparación; ninguna opción elegida para producción.
colors:
  petroleum-deep: "#101f22"
  petroleum-surface: "#1e3338"
  brown: "#4b2816"
  rust: "#743724"
  gray-green: "#586866"
  gray: "#889393"
  dark-ink: "#f1f3ed"
  dark-secondary: "#c0cbc5"
  dark-accent-readable: "#e5ab91"
  light-ground: "#eef0eb"
  light-surface: "#fafbf7"
  light-rail: "#dce2de"
  light-secondary: "#435753"
  light-selection: "#ead6c8"
typography:
  body:
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif'
    fontSize: "14px"
    lineHeight: 1.5
  title:
    fontSize: "28px"
    fontWeight: 650
    lineHeight: 1.2
  label:
    fontSize: "12px"
  data:
    fontFamily: 'ui-monospace, SFMono-Regular, Consolas, monospace'
    fontSize: "12px"
rounded:
  control: "5px"
  panel: "8px"
spacing:
  compact: "8px"
  group: "16px"
  section: "24px"
components:
  button-primary:
    backgroundColor: "{colors.rust}"
    textColor: "{colors.light-surface}"
    rounded: "{rounded.control}"
    padding: "8px 12px"
---

# Design System: Auditor Híbrido

## Overview

**Creative North Star: "Evidencia a la vista"**

Documento limitado a los tres HTML de comparación, no al frontend de producción. La referencia cromática aportada por el usuario el 2026-12-04 sustituye la interpretación inicial azul/violeta. Los hexadecimales base son muestras aproximadas de esa imagen, no valores originales certificados.

**Key Characteristics:**
- Petróleo dominante, acciones óxido y selección marrón.
- Dos temas reales: Espacio profundo y Luz estelar.
- Español, controles familiares y datos explícitamente demostrativos.

## Colors

La paleta original reúne marrón, óxido, petróleo y verdes grisáceos. Los tonos aclarados mantienen el parentesco cromático y permiten leer sobre superficies oscuras.

### Primary
Óxido para botones principales; su variante aclarada para foco, indicadores y texto de estado en oscuro. Marrón para selección sobre petróleo.

### Neutral
Petróleo profundo como fondo oscuro y petróleo superficial como panel. El tema claro usa neutros verdosos aclarados, texto petróleo y el mismo óxido en acciones.

**The Reference Rule.** No sustituir esta referencia por una paleta espacial genérica violeta/azul.

## Typography

Fuente de sistema para operación; mono para códigos, identificadores y tiempos. Etiquetas e información secundaria con suelo de 12 px. Títulos de 28 px en Observatorio y Bitácora, 24 px en Mesa y móvil. No se establece una voz tipográfica de marca para producción.

## Layout

Observatorio: navegación lateral y dos paneles. Bitácora: navegación superior y etapas verticales. Mesa: navegación compacta, índice de escenario y dos paneles. Actividad y logs alineados en escritorio; apilados, sin esconder registros, a 700 px o menos. Mesa retira su tercera columna a 920 px. El modo compacto adicional empieza a 1150 px.

Los paneles de Bitácora y Mesa miden 650 px en escritorio para que las seis etapas no invadan la leyenda. En móvil la actividad requiere 550 px en Observatorio y 650 px en las otras dos composiciones.

## Elevation & Depth

Separación por tono y bordes finos, con sombra suave desplazada de apoyo. No hay cristales, halos ni fondos de estrellas decorativos.

## Shapes

Controles de esquinas discretas y paneles de 8 px; Mesa reduce esquinas para mayor densidad. Los estados no dependen solo del color: incorporan texto, número de etapa y marca de completado.

## Components

### Buttons
Acción principal óxido con texto claro; secundarias tonales con borde. Foco visible de 2 px y separación de 4 px. Las acciones deshabilitadas reducen opacidad.

### Inputs / Fields
Superficie del tema y borde neutro; configuración avanzada bajo un desplegable. Los campos de demostración no ejecutan código ni envían datos.

### Navigation
Cuatro rutas hash: supervisión, nueva auditoría, evidencias y ajustes. En móvil se conserva texto bajo cada icono SVG.

### Activity and logs
Una secuencia de doce eventos controla ambas vistas. Seleccionar etapa o registro correlaciona su contraparte. Búsqueda y filtro no cambian la simulación. La leyenda y el detalle de selección deben permanecer fuera de las etapas.

## Do's and Don'ts

### Do:
- **Do** mantener actividad y logs con igual prioridad.
- **Do** identificar resultados y descargas como demostración.
- **Do** conservar estados legibles en ambos temas y con movimiento reducido.

### Don't:
- **Don't** introducir violeta o azul espacial ajenos a la referencia.
- **Don't** presentar estos escenarios como auditorías reales.
- **Don't** considerar aprobada una composición de producción por existir estos prototipos.
