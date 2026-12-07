"""Static host messages; original technical evidence is not translated."""
from agent.schemas.run_types import OutputLanguage

_MESSAGES = {
    'phase.specification': ('Especificación', 'Specification'),
    'phase.generation': ('Generación', 'Generation'),
    'phase.execution': ('Ejecución', 'Execution'),
    'phase.verification': ('Verificación', 'Verification'),
    'phase.root_cause': ('Causa raíz', 'Root cause'),
    'phase.evidence': ('Evidencia', 'Evidence'),
    'status.pending': ('Pendiente', 'Pending'),
    'status.running': ('En ejecución', 'Running'),
    'status.completed': ('Completado', 'Completed'),
    'status.failed': ('Fallido', 'Failed'),
    'status.cancelled': ('Cancelado', 'Cancelled'),
    'status.skipped': ('Omitido', 'Skipped'),
    'result.inconclusive': ('Resultado inconcluso: cobertura incompleta.', 'Inconclusive result: incomplete coverage.'),
    'result.violation_found': ('Violación observada en las pruebas ejecutadas.', 'Violation observed in the executed tests.'),
    'result.no_violation_observed': ('Sin violaciones observadas en el plan ejecutado; no garantiza corrección global.', 'No violations observed in the executed plan; this does not guarantee global correctness.'),
    'scope.standard': ('Pruebas deterministas del catálogo; las propuestas IA no se ejecutan ni certifican.', 'Deterministic catalog tests; AI proposals are not executed or certified.'),
    'scope.legacy': ('Alcance legado; no acredita cobertura estándar.', 'Legacy scope; does not establish standard coverage.'),
    'case.directed': ('Caso dirigido', 'Directed case'),
    'case.seeded': ('Secuencia con semilla {seed}', 'Sequence with seed {seed}'),
    'case.replay': ('Reproducción desde estado limpio', 'Replay from clean state'),
    'reason.budget_exhausted': ('Presupuesto activo agotado', 'Active budget exhausted'),
    'reason.coverage_completed': ('Plan de cobertura completado', 'Coverage plan completed'),
    'reason.counterexample_found': ('Contraejemplo encontrado', 'Counterexample found'),
    'reason.insufficient_distinct_cases': ('Candidatos distintos insuficientes', 'Insufficient distinct candidates'),
    'reason.unsupported': ('Capacidad requerida no soportada', 'Required capability unsupported'),
    'reason.cancelled': ('Auditoría cancelada', 'Audit cancelled'),
    'reason.classic': ('Modo clásico: sin llamadas LLM', 'Classic mode: no LLM calls'),
    'reason.no_findings': ('Sin hallazgos para analizar', 'No findings to analyze'),
    'reason.default_spec': ('Especificación predeterminada del servidor', 'Server default specification'),
    'reason.no_refinement': ('Refinamiento omitido: sin trabajo pendiente ejecutable', 'Refinement skipped: no executable remaining work'),
    'error.public': ('No se pudo completar esta etapa.', 'This stage could not be completed.'),
    'worker.delegated': ('Tarea delegada a Goldfish', 'Task delegated to Goldfish'),
}


def message(code: str, language: OutputLanguage, **params: object) -> str:
    if language not in ('es', 'en'):
        raise ValueError('Unsupported output language')
    return _MESSAGES[code][language == 'en'].format(**params)
