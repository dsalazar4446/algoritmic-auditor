# Referencia de API Pública del Agente

Esta guía detalla las interfaces públicas del auditor para integración o extensión.

## 1. AuditLoop (`agent/loop/audit_loop.py`)
El orquestador principal del ciclo GEE (Generador-Executor-Evaluador).

```python
class AuditLoop:
    async def run(self, 
                  target: AlgorithmTarget, 
                  problem_statement: str, 
                  code_file: Optional[Path] = None,
                  *, 
                  enable_hybrid: bool = True) -> EnhancedAuditReport:
        """
        Ejecuta el ciclo de auditoría completo:
        1. Generación de especificación formal.
        2. Bucle GEE (híbrido o determinista).
        3. Análisis de causa raíz.
        """
```

## 2. ValidatorTool (`validators/`)
Herramienta de validación formal basada en certificados.

```python
# Ejemplo para Hash Table
class HashValidator(ValidatorTool):
    def validate(self, implementation: Any) -> HashCertificate:
        """
        Valida la implementación contra invariantes de tabla hash:
        - Correcto encadenamiento.
        - Redimensionamiento sin pérdida de claves.
        """
```

## 3. RootCauseAnalyzer (`agent/llm/root_cause_analyzer.py`)
Motor de análisis de fallos.

```python
class RootCauseAnalyzer:
    async def analyze(self, finding: AuditFinding, ...) -> RootCauseAnalysis:
        """Explica un hallazgo y sugiere un fix concreto."""
```
