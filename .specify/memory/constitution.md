# Constitución del Agente de Auditoría Algorítmica (Grupo 2: Búsqueda)

## Principios Rectores (Innegociables)

### I. Verificación Independiente y Determinista
La afirmación o hipótesis de un agente/LLM **no constituye evidencia por sí misma**. Cualquier afirmación, hipótesis o hallazgo propuesto por el agente debe ser validado y certificado por validadores deterministas independientes antes de ser aceptado. Delegar el juicio humano a la IA es penalizado (Nivel ROJO).

### II. Arquitectura Generador-Ejecutor-Evaluador (GEE)
El agente debe operar bajo un ciclo causal explícito:
1. **Generador:** Formula hipótesis algorítmicas, invariantes y casos de prueba adversarios.
2. **Ejecutor:** Ejecuta las pruebas en un entorno aislado (sandbox), sin acceso a red y con timeouts estrictos.
3. **Evaluador:** Comprueba resultados contra oráculos y certificados deterministas, emitiendo veredictos formales (`ACEPTADO`, `RECHAZADO`, `SIN_EVIDENCIA`).
4. **Ciclo y Parada:** Ciclo con al menos 2 iteraciones documentadas y criterio de parada explícito.

### III. Trazabilidad Estricta y Registro de IA
Todo evento de auditoría debe registrarse en formato estructurado JSONL (`logs/audit_events.jsonl`) incluyendo:
- Identificador de evento, timestamp, commit git y versión de Python.
- Semilla aleatoria (`seed`) para reproducibilidad exacta.
- Nivel de IA declarado (A, B, C o D) y semáforo ético de uso.
- Certificado formal emitido por los validadores.

### IV. Banco de Mutantes y Matriz de Confusión
Las pruebas deben validarse no solo en código correcto sino contra un banco de al menos 6 mutantes con errores sembrados (sutiles y estructurales). Toda suite debe clasificar los resultados en Verdaderos Positivos (VP), Falsos Positivos (FP) y Falsos Negativos (FN).

### V. Reproducibilidad por Comando Único
El proyecto debe ser ejecutable y verificable desde un clon limpio mediante un único comando (`make all` o `bash run_all.sh`), garantizando la misma salida en cualquier entorno compatible.

## Gobernanza y Semáforo de IA
- **Verde:** Uso de IA para generar ideas, estructurar código auxiliar y proponer casos de prueba.
- **Ámbar:** Uso de IA para generar hipótesis algorítmicas sujetas a verificación determinista obligatoria.
- **Rojo:** Delegación de la toma de decisiones finales, validación o redacción de conclusiones críticas sin evidencia empírica. Cero tolerancia a referencias inexistentes (calificación 0.0 inmediata).

**Versión**: 1.0.0 | **Ratificado**: 2026-11-30 | **Ámbito**: Maestría TI - Análisis y Diseño de Algoritmos (UNEG)
