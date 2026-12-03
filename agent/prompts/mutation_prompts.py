"""
Prompts para análisis de mutantes y diseño de contraejemplos adversarios.
"""

MUTATION_ANALYSIS_PROMPT = """Analiza la siguiente descripción o implementación sospechosa / mutante:
Nombre de mutante: {mutant_name}
Código / comportamiento observado:
{mutant_code_snippet}

Objetivo del Agente:
1. Identificar la violación potencial del invariante respecto a la especificación canónica.
2. Sintetizar un caso de prueba adversario mínimo (secuencia de operaciones) que exponga el fallo.
3. Clasificar el hallazgo esperado en la matriz de detección:
   - Verdadero Positivo (VP): El validador detecta correctamente el fallo sembrado.
   - Falso Positivo (FP): El validador rechaza una ejecución que en realidad es válida.
   - Falso Negativo (FN): El validador aprueba la ejecución a pesar del defecto sembrado.
"""

ADVERSARIAL_GENERATION_PROMPT = """Genera un contraejemplo determinista para refutar la hipótesis o aislar el fallo:
Hipótesis evaluada: {hypothesis_statement}
Invariante comprometido: {invariant_name}
Semilla de generación: {seed}

Instrucción:
Proporciona la lista exacta de operaciones [op, args] requerida para reproducir el contraejemplo.
"""


class MutationPrompts:
    ANALYSIS = MUTATION_ANALYSIS_PROMPT
    ADVERSARIAL_GENERATION = ADVERSARIAL_GENERATION_PROMPT
