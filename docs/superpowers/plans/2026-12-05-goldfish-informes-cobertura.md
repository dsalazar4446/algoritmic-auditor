# Goldfish efímeros, cobertura e informes — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implementar delegación LLM efímera verificable, campañas deterministas reproducibles e informes/modal en el idioma seleccionado, sin atribuir autoridad de ejecución o certificación al modelo.

**Architecture:** `ElephantOrchestrator` conserva opciones y evidencia desde antes de la extracción; cada operación LLM usa un `GoldfishWorker` nuevo. `AuditLoop` incorpora el perfil `standard`, reutilizando validadores y servicios deterministas, mientras preserva la ruta `legacy`. Un registro servidor alimenta eventos, snapshot, informe y GUI; la narrativa consume un manifiesto sellado, no decide resultados.

**Tech Stack:** Python, asyncio, Pydantic v2, httpx, FastAPI, pytest/pytest-asyncio y HTML/CSS/JS existentes; sin nuevas dependencias.

**Spec:** [Diseño aprobado el 2026-12-05](../specs/2026-12-05-goldfish-informes-idioma-design.md).

**Estado:** plan preparado; no es evidencia de implementación ni de pruebas ejecutadas. Las tareas están pendientes. Recomendación de ejecución: Native, secuencial, con revisión independiente final; las interfaces y la integración forman una sola entrega, no proyectos paralelos.

## Global Constraints

- Preservar el árbol de trabajo existente. No reset, commit, push, cambios de credenciales/configuración externa ni instalación de dependencias. Los checkpoints son pruebas/diff, no commits.
- No ejecutar archivos subidos ni código/estrategias/arreglos generados. La implementación auditada es `instance_factory`; adjuntos son contexto.
- Idiomas `es` predeterminado y `en`; fijarlos al iniciar. IDs, enums, código, fórmulas y evidencia técnica original no se traducen.
- Un trabajador LLM activo por auditoría; objeto nuevo y un único terminal por tarea. Cero trabajadores LLM en clásico.
- Por target: seis familias obligatorias; cada dirigido una vez, 100 secuencias únicas de 10–50 operaciones por familia, hasta 200 candidatos/familia; replay único del primer fallo si hay presupuesto.
- `standard`: presupuesto activo acumulado de 30 s, incluidos generación determinista/instancias/oráculos/checks/dedupe/replay; excluidas esperas LLM/ensamblado. Ceder control entre secuencias, lotes de como máximo diez. No prometer preempción síncrona ni deadline global.
- `standard` por defecto en runner/GUI/CLI coordinados, también clásico. `legacy` por defecto en llamadas directas existentes a `AuditLoop`. `/api/audit` histórico sin cambios.
- Mantener fronteras OWASP, límites UTF-8 existentes, identidad target/spec y finding/análisis, errores públicos controlados y propuestas `executed=False`/`INCONCLUSIVE`.
- LLM: extracción hasta una, generación inicial una, refinamiento hasta uno, causa raíz hasta 20, narrativa hasta una; transporte/reintentos no son nuevas tareas ni cobertura.
- Caché total 100 ejecuciones; nunca expulsar activas. Snapshot y eventos expiran juntos. Sin persistencia tras reinicio.
- Validar con consumidores/proveedores reales y `httpx.MockTransport`, no inferencia externa. Aislar `ENV_FILE` y configuración de pruebas de secretos reales.
- TDD por comportamiento: escribir una prueba, observar RED por ausencia de comportamiento, implementar mínimo, observar GREEN. No implementar un bloque entero antes de su primera prueba.

## Review Focus

1. Cancelación inmediata/repetida o fallo durante cierre: sin trabajadores huérfanos, sin segundo terminal y sin ocultar el fallo original (T2/T4/T9/T10).
2. Rehash/colisión realmente ejercitados, retornos Hash/BST distintos y corrupción intermedia transitoria: no falsos certificados ni comparación sobre estado previamente mutado (T5/T6).
3. Semillas distintas que generan duplicados, factory desconocida o capacidad imposible en 50 operaciones: cobertura parcial honesta, sin reducir denominadores (T5/T7).
4. Caché llena de activas, reconexión con eventos perdidos o respuesta de otra ejecución que llega tarde: no pérdida de evidencia ni mezcla entre runs (T2/T10/T11).
5. Referencias inventadas, manifiesto excesivo o HTML hostil en narrativa/modal: fallo opcional visible, evidencia intacta y cero contenido activo/peticiones del payload (T8/T11).

## Mapa de archivos y decisiones de integración

| Unidad | Crear | Modificar / reutilizar |
|---|---|---|
| Contratos | `agent/schemas/{audit_run,coverage,audit_narrative}.py` | `agent/schemas/audit_report.py` aditivo |
| Registro/idioma | `agent/runs/__init__.py`, `agent/runs/registry.py`, `agent/i18n.py` | `agent/events/{schema,bus}.py` |
| Consumidores | `agent/llm/audit_report_writer.py` | `agent/llm/{config,prompts,providers,problem_engine,hybrid_generator,root_cause_analyzer,errors}.py` |
| Delegación | `agent/agents/goldfish.py`, `agent/agents/elephant.py` | `agent/agents/{base_agent,generator_agent,executor_agent,evaluator_agent,root_cause_agent}.py` |
| Cobertura | `agent/coverage/{__init__,adapters,seeds,catalog,hash_cases,bst_cases,execution,campaign}.py` | `agent/executor.py`, `agent/evaluator.py`, `agent/loop/{audit_loop,stopping_criteria}.py` |
| Entradas/GUI | `gui/static/js/audit_i18n.js` | `audit_runner_enhanced.py`, `gui/{main,input_safety}.py`, `gui/services/audit_service.py`, `gui/templates/designs/observatorio.html` |
| Documentación | `docs/goldfish-cobertura-informes.md` | `docs/api.md`, diseño aprobado si se descubre una aclaración compatible |

No modificar los algoritmos o validadores para hacer pasar casos. No reemplazar toda la GUI ni trasladar su JS completo: extraer solo el catálogo de traducción, manteniendo handlers existentes. `agent/tools/differential_tool.py` queda legado: `standard` usa la nueva ejecución lockstep para evitar reaplicar operaciones; no romper sus consumidores actuales.

### Contratos compartidos (T1 los define; tareas posteriores los consumen)

- `OutputLanguage = Literal['es','en']`; `CoverageProfile = Literal['standard','legacy']`; `GoldfishTaskKind = Literal['specification','generation_initial','generation_refinement','root_cause','audit_report']`.
- `AuditRunOptions`: modelo frozen, `output_language='es'`, `coverage_profile='standard'`, `seed: int | None=None`, entero estricto 0..2**64−1 (rechazar bool/float). El runner resuelve None con `secrets.randbits(64)` una vez; las opciones efectivas guardan la semilla.
- `AuditStepRecord`: `step_id, run_id, phase, sequence, iteration, agent_id, parent_id, task_id`, `kind` LLM/deterministic, `status` pending/running/completed/failed/cancelled/skipped, tiempos/duración, `message_code, message`, resumen seguro de entrada, salida aceptada/referencias, `reason_code`, avisos de cierre. IDs y secuencias son del servidor.
- `WorkerRecord`: `worker_id, task_id, task_kind, parent_id, step_id, status`, tiempos, proveedor/modelo solicitado y modelo resuelto solo si es fiable; sin config/prompts/respuestas rechazadas.
- `AuditRunSnapshot`: `schema_version='2'`, run/session/idioma, estado pending/running/completed/failed/cancelled, pasos/trabajadores, `report: EnhancedAuditReport | None`, evidencia parcial, razón/avisos. `EnhancedAuditReport` añade esos metadatos, `coverage_plan`, `coverage_result`, `cases`, `reproductions`, `narrative`; conserva los tres campos históricos.
- `CoveragePlan`: `catalog_version='hash-bst-v1'`, `generator_version='sha256-counter-v1'`, perfil/target/implementation_id/config/capacidades/seed, seis `FamilyPlan`, cuota 100, límite 200, longitud 10..50, `active_budget_seconds=30.0`. Familia contiene `family_id`, IDs dirigidos obligatorios, checkers y subchecks N/A fijados antes de ejecutar.
- `Operation`: op de allowlist y args JSON escalares permitidos por adaptador. `CaseDefinition`: `case_id, family_id, kind` directed/seeded/additional, índice/seed/config/operations, precondiciones y condición observable de familia, huella canónica, `proposal_id` opcional. Nunca construido desde texto ejecutable del modelo.
- `OperationObservation`: índice, retorno o tipo de excepción normalizado por contrato, resultado de oráculo/estado y referencias de checks. `CaseExecutionRecord`: definición, estado passed/violation/error/unsupported, observaciones, certificados por operación/final, primer índice fallido, pasos y hallazgos referenciados, duración.
- `CoverageResult`: estado complete/partial/not_started, resultado violation_found/no_violation_observed/inconclusive, razón, por familia dirigidos previstos/completados, candidatos/duplicados/únicos/operaciones/checks/errores/pendientes, tiempo activo/sobrepaso. Replay y propuestas no suman únicos.
- `ReproductionRecord`: original/replay case IDs, estado reproduced/not_reproduced/not_attempted, razón e identidad del fallo comparado. La violación original nunca se elimina.
- `AuditFinding` añade `finding_id`, `case_id`, `checker_id`, `violation_type`, `operation_index`, ocurrencias/replay de manera compatible. `mutant_id` mantiene su significado histórico; no reutilizarlo como ID nuevo.
- `AuditNarrative` estricto: `executive_summary`, `methodology`, `observations`, `recommendations`, `limitations`; observaciones/recomendaciones contienen texto y `evidence_ids` (1..100); listas <=50 y `OutputText` compartido (8 KiB UTF-8 por texto). No admite veredictos/contadores/extra fields.
- `NarrativeResult`: estado available/unavailable/not_requested, texto validado opcional, razón, idioma/proveedor/modelo solicitado/resuelto. `EvidenceManifest`: IDs resolubles y resumen por familia/hallazgo/paso, alcance, límites y omisiones; serialización <=256 KiB.

## Task 1 — Contratos, estados e idioma servidor

**Files:** crear los tres esquemas y `agent/i18n.py`; modificar `agent/schemas/audit_report.py`, `agent/events/schema.py`, `agent/agents/base_agent.py`; crear `tests/test_audit_run_contracts.py`, `tests/test_audit_language.py`. Cada modelo servidor usa tipos concretos para evitar contenedores Any en el nuevo contrato; conservar Any histórico solo por compatibilidad.

**Interfaces:** producir los modelos de la tabla; `message(code: str, language: OutputLanguage, **params: object) -> str`; añadir `TASK_DELEGATED`, `AGENT_CANCELLED`, `AgentState.CANCELLED`. No cambiar los seis valores de `PhaseType`; narrativa usa evidence.

- [ ] Escribir `test_options_reject_invalid_seed_and_language` con rechazo de -1, 2**64, True, 1.5, 'fr'; aceptar 0 y 2**64−1; comprobar frozen. Añadir `test_partial_zero_findings_is_not_acceptance`: completed/partial/inconclusive y resumen sin «ACEPTADO».
- [ ] Ejecutar `.venv/bin/python -m pytest tests/test_audit_run_contracts.py tests/test_audit_language.py -q`; observar RED por contratos/localización ausentes, no por fixtures rotos.
- [ ] Implementar modelos y catálogo `es/en` para fases, estados, parada, alcance, error público, dirigido/sembrado/replay y omisiones. Usar códigos, no buscar palabras en hipótesis traducidas. Defaults aditivos permiten cargar informes antiguos; estándar nunca hereda aceptación de ausencia de hallazgos parcial.
- [ ] Añadir `test_narrative_rejects_authority_and_unbounded_references`: extras `verdict/counts/certificate` rechazados; 0 o 101 refs inválidas; textos multibyte de límite y +1; máximo 50 entradas. Serializar ida/vuelta snapshot sin recursion/import circular (usar TYPE_CHECKING/rebuild explícito).
- [ ] Repetir comando hasta GREEN; checkpoint `git diff --check` y revisar únicamente archivos de T1.

## Task 2 — Registro autoritativo y retención coordinada

**Files:** crear `agent/runs/{__init__,registry}.py`, `tests/test_run_registry.py`; modificar `agent/events/bus.py`; extender `tests/test_event_bus.py`.

**Interfaces:** `RunRegistry(bus: EventBus, capacity: int=100)`; `reserve(run_id: str, session_id: str, options: AuditRunOptions) -> None`; `get(run_id: str) -> AuditRunSnapshot | None`; `async publish_step(step: AuditStepRecord, event: RunScopedEvent) -> None`; `set_report(run_id: str, report: EnhancedAuditReport) -> None`; `finish(run_id: str, status: str, reason_code: str | None) -> None`; `EventBus.retain_run(run_id: str)`, `release_run(run_id: str)`, `forget_run(run_id: str) -> None`.

- [ ] Escribir `test_full_active_registry_rejects_before_start` (100 activas, 101 rechazada, cero eventos/trabajo); `test_evicts_oldest_finished_snapshot_and_events_together` (consultas actualizan recencia de terminadas, nunca activas); `test_registry_is_independent_of_client_history` (perder >10000 eventos no pierde pasos/casos).
- [ ] Ejecutar `.venv/bin/python -m pytest tests/test_run_registry.py tests/test_event_bus.py -q`; observar RED.
- [ ] Implementar reserva sin await entre comprobar capacidad y ocuparla; estado por run, snapshots deep-copy, referencias únicas. Actualizar registro antes de publicar evento y enlazar `step_id`. Bus mantiene límite de eventos/run; runs coordinados usan la retención del registro, otros conservan política compatible. Rechazar run_id activo/retained duplicado, no sobrescribir.
- [ ] Añadir `test_terminal_freezes_work_but_allows_delivery_event`: no iniciar pasos tras terminal, finish idempotente, entrega no añade pasos recursivos; `test_cancel_before_coroutine_starts_retains_snapshot` para cancelación previa al primer await de tarea.
- [ ] Repetir comando hasta GREEN; checkpoint diff sin cambios en logs/datos existentes.

## Task 3 — Idioma y propiedad/cierre de proveedores

**Files:** modificar los siete módulos LLM existentes del mapa; crear `tests/test_llm_lifecycle.py`; extender `tests/test_audit_language.py`, `tests/test_prompt_boundaries.py`, `tests/test_omniroute_config.py`.

**Interfaces:** `LLMProvider.close() -> None` async/idempotente (default no-op), implementado también por AutoProvider; consumidores `ProblemStatementEngine`, `LLMHypothesisAugmenter`, `RootCauseAnalyzer` añaden kwargs `provider: LLMProvider | None=None, output_language: OutputLanguage='es'` y `async close()`. `build_system_prompt(stage: str, output_language: OutputLanguage='es') -> str`. Config añade `audit_report_model` y override `audit_report`.

- [ ] Escribir `test_auto_closes_selected_and_discarded_candidates`, `test_injected_provider_is_not_closed_by_consumer`, `test_owned_consumer_closes_on_success_failure_and_cancel`. Usar transporte httpx sintético y comprobar cierre de streams/clientes reales; no red. Una instancia consumidor directa se puede reutilizar: cierra el cliente propio en finally por operación, no invalida el objeto.
- [ ] Ejecutar `.venv/bin/python -m pytest tests/test_llm_lifecycle.py tests/test_prompt_boundaries.py tests/test_omniroute_config.py tests/test_audit_language.py -q`; observar RED.
- [ ] Implementar propiedad: consumidor cierra solo proveedor propio; Goldfish cierra proveedor inyectado que el worker posee. AutoProvider conserva/rechaza candidatos sin fugas y cierra todos los que creó; no ocultar cancelación con selección/fallback. No serializar proveedor/config en pasos.
- [ ] Añadir `test_language_is_static_system_policy_for_all_tasks` para es/en y las cuatro etapas, sin mover datos al system; default sigue es. Extender `LLMHypothesisAugmenter.generate(..., *, coverage_summary: dict | None=None)` y builder para contexto de plan/huecos bounded; `RootCauseAnalyzer.analyze(..., *, expected_finding_id: str | None=None)` comprueba ese ID si existe, o `finding.mutant_id` en llamada antigua.
- [ ] Repetir comando hasta GREEN y ejecutar `tests/test_owasp_transport.py`, `tests/test_llm_output_contracts.py`, `tests/test_spec_consistency.py`; checkpoint sin mensajes privados en fallos.

## Task 4 — Trabajador Goldfish de un solo uso

**Files:** crear `agent/agents/goldfish.py`, `tests/test_goldfish_lifecycle.py`; consumir contratos/registro T1–T3.

**Interfaces:** `GoldfishTask` frozen con identidades/tipo/fase/iteración/idioma y resumen seguro. `GoldfishWorker(task: GoldfishTask, config: LLMConfig, registry: RunRegistry, provider_factory: Callable[[], LLMProvider])`; `async run(operation: Callable[[LLMProvider], Awaitable[T]], validate: Callable[[T], T]) -> T`. Factory/closures liberadas en finally; worker no almacena copia de DTO/contexto después del terminal.

- [ ] Escribir `test_new_worker_real_call_distinct_context_and_single_terminal` con dos consumidores reales/MockTransport, objetos/IDs distintos, mismo elephant parent, un start antes de llamada y un terminal después de cierre; `test_worker_reuse_rejected_without_call`.
- [ ] Ejecutar `.venv/bin/python -m pytest tests/test_goldfish_lifecycle.py -q`; observar RED.
- [ ] Implementar delegación validada, guarda de un uso y timeout total `timeout_seconds*(max_retries+1)+max_retries*(max_retries+1)/2`, con `asyncio.wait_for`. Validación específica ocurre dentro de timeout. Transporte conserva sus reintentos; no duplicarlos en worker.
- [ ] Añadir `test_timeout_cancel_and_cleanup_failure_have_one_terminal` y `test_repeated_cancel_waits_for_cleanup`: proteger cierre en tarea acotada por timeout de configuración, esperar esa tarea incluso ante otra cancelación, registrar aviso si cierre falla/vence. Mantener excepción primaria; no crear segundo fallo/terminal. Validación errónea no acepta salida ni reintenta. No publicar textos de excepciones privadas.
- [ ] Repetir hasta GREEN; comprobar `task`/operación/proveedor sin referencias retenidas tras terminar (no prometer borrado de memoria); checkpoint diff.

## Task 5 — Adaptadores fiables, semillas y catálogo versionado

**Files:** crear `agent/coverage/{__init__,adapters,seeds,catalog,hash_cases,bst_cases}.py`, `tests/test_coverage_catalog.py`, `tests/test_coverage_seeds.py`.

**Interfaces:** `ImplementationAdapter` con `implementation_id/config/capabilities`, `new_target() -> object`, `new_oracle() -> object`, `apply_target(target: object, operation: Operation) -> object`, `apply_oracle(oracle: object, operation: Operation) -> object`, `snapshot(target: object) -> dict`, `validate(target: object) -> dict` (ValidatorTool existente). `resolve_adapter(target: AlgorithmTarget, instance_factory: Callable[[], Any], *, implementation_id: str | None=None) -> ImplementationAdapter`. `build_plan(target, adapter, options) -> CoveragePlan`; `directed_cases(plan, adapter) -> list[CaseDefinition]`; `candidate(plan, adapter, family_id: str, index: int) -> CaseDefinition`; `derive_seed(master: int, target: str, catalog: str, family: str, index: int) -> int`.

- [ ] Escribir `test_catalog_six_families_required_ids` con todos los IDs de la tabla siguiente; `test_hash_collision_and_rehash_preconditions_are_observed`, `test_bst_shapes_are_real_before_deletion`, `test_unknown_factory_is_unsupported_not_guessed`. Adaptador por clases integradas explícitamente registradas, incluidos M1–M6, no inferencia de nombres/spec ni aceptación de subclases arbitrarias.
- [ ] Ejecutar `.venv/bin/python -m pytest tests/test_coverage_catalog.py tests/test_coverage_seeds.py -q`; observar RED.
- [ ] Implementar catálogo/contratos reales. Hash usa dict, put→None, get/delete ausente→KeyError, delete presente→valor, update conserva size. BST usa dict independiente, insert→bool y valor por defecto key, search→valor/None, delete→bool; parent/height presentes, AVL no prometido. Oráculo de contenido no construye otra instancia del algoritmo bajo prueba.
- [ ] Implementar derivación: JSON UTF-8 compacto `['goldfish-seed-v1',master,target,catalog,family,index]`, SHA-256, primeros 8 bytes big-endian. PRNG v1: bloques SHA-256 de seed 8 bytes + contador 8 bytes, consumir enteros 64-bit big-endian y selección `value % bound`. Huella SHA-256 sobre JSON canónico con tipos de claves preservados, config/estado inicial/operaciones; sin hash() para derivación/dedupe ni PRNG global. Registrar valores completos; no claim criptográfico sobre diversidad.
- [ ] Añadir `test_seed_reproducible_across_hash_randomization` con procesos de prueba `PYTHONHASHSEED` distintos, mismo plan/operaciones; `test_each_candidate_has_10_to_50_legal_ops_and_family_witness`, `test_impossible_required_witness_is_unsupported`. Colliders enteros mediante función hash/capacidad reales, búsqueda determinista acotada 4096 candidatos; mixed incluye strings/floats admitidos pero no usa hashes aleatorios de strings para generar operaciones. Precondición imposible no genera caso «pasado».
- [ ] Repetir hasta GREEN; checkpoint documentar algoritmo/IDs en `docs/goldfish-cobertura-informes.md` (crear aquí).

### Catálogo `hash-bst-v1`: IDs dirigidos obligatorios

Prefijar `hash.` o `bst.`; cada ID es un caso limpio. Los generadores sembrados reutilizan constructor de la familia, variando claves/valores/topología/operaciones de relleno legales sin perder el witness.

| Familia | Sufijos de IDs dirigidos (todos obligatorios) | Witness |
|---|---|---|
| hash.empty | absent_get, absent_delete, drain_reinsert | ausencias en vacío y tras vaciado; size y retornos |
| hash.update | new_key, overwrite, repeated_update | contenido actualizado sin duplicación |
| hash.collision | pair, chain | >=2 / >=3 enteros con mismo bucket real, todos recuperables |
| hash.collision_delete | head, middle, tail | cadena de 3, posición observada antes de borrar, supervivientes |
| hash.rehash | before_threshold, at_threshold, after_threshold | tamaño/capacidad observados según timing real del resize |
| hash.mixed | alternating, key_types | put/update/get/delete y ubicación canónica; tipos sin alias inesperado |
| bst.empty | absent_search, absent_delete, drain_reinsert | raíz vacía y repoblada, contenido/size/retornos |
| bst.order | ascending, descending, alternating, permuted | orden/aciclicidad tras cada mutación |
| bst.duplicates | duplicate_update, present_absent_search | valor/retorno de actualización y tamaño |
| bst.delete_simple | leaf, internal_left_child, internal_right_child, root_left_child, root_right_child | grado/posición real antes de borrar |
| bst.delete_two | root_immediate, root_deep, internal_immediate, internal_deep | dos hijos y sucesor inmediato/profundo real |
| bst.structure | unilateral_left, unilateral_right, zigzag, branched | altura real, padres/orden/aciclicidad; AVL N/A contractual |

Hash normal del runner: capacidad 8/umbral .75; put comprueba carga ANTES de insertar: 5 pares antes, 6 en umbral, séptimo put cambia capacidad a 17. No aplicar el supuesto incorrecto «capacidad inicial 4» del generador antiguo. M3 capacidad10/umbral10 exige más operaciones para rehash: dirigido puede exceder50; si witness sembrado no cabe en50, familia queda unsupported/partial, no modificar configuración para esconderlo. Colisiones/borrado usan configuración real y evitan rehash que destruiría su precondición. Dominio mixto seguro inicial: int/str/float para Hash, enteros comparables para BST, valores escalares no nulos para distinguir ausencia.

## Task 6 — Ejecución lockstep y certificación por operación

**Files:** crear `agent/coverage/execution.py`, `tests/test_coverage_execution.py`; modificar `agent/executor.py`, `agent/evaluator.py`, wrappers deterministas solo para aceptar contexto/parent estándar opcional.

**Interfaces:** `execute_case(case: CaseDefinition, adapter: ImplementationAdapter) -> CaseExecutionRecord`; `Executor.execute_case(case, adapter) -> CaseExecutionRecord` delega al helper. `Evaluator.evaluate_case(record: CaseExecutionRecord, hypothesis: AuditHypothesis, *, is_mutant: bool=False, mutant_id: str | None=None) -> list[VerificationCertificate]`. Certificados existentes añaden case_id/checker/index opcionales en `agent/schemas/verification.py`.

- [ ] Escribir `test_target_and_oracle_start_clean_and_apply_each_operation_once`, `test_hash_and_bst_contract_returns_are_not_false_violations`, `test_intermediate_corruption_detected_before_later_repair`; prueba de ausencia esperada no cuenta como error del ejecutor.
- [ ] Ejecutar `.venv/bin/python -m pytest tests/test_coverage_execution.py -q`; observar RED.
- [ ] Implementar una instancia/oráculo por caso; aplicar misma operación una vez a ambos, comparar retorno/excepción compatible/contenido/size y ejecutar ValidatorTool tras cada operación y al final. No invocar `execute_test` seguido de DifferentialTool en `standard`. Un índice de corrupción conserva observación y certificado aun si más tarde desaparece; detener caso al primer fallo válido evita recorrer estructura corrupta.
- [ ] Añadir `test_oracle_or_validator_exception_is_error_not_violation`, `test_finding_identity_and_certificate_references_are_host_owned`. Emitir error tipado para fallos técnicos; no fabricar certificado REFUTED por excepción inesperada. Guardar checker/type estables por comprobación, descripción original aparte; dedupe no depende de texto traducido. No alterar el cálculo de validadores existentes.
- [ ] Repetir hasta GREEN y ejecutar `tests/test_validators_pos.py tests/test_validators_neg.py tests/test_mutants_matrix.py tests/test_differential.py`; checkpoint sin regresión legado.

## Task 7 — Campaña estándar, cuotas, replay y parada

**Files:** crear `agent/coverage/campaign.py`, `tests/test_coverage_campaign.py`, `tests/test_coverage_replay.py`; modificar `agent/loop/{audit_loop,stopping_criteria}.py`.

**Interfaces:** `ActiveBudget(limit_seconds: float=30.0, clock: Callable[[], float]=time.monotonic)`, contexto `segment()`, `elapsed`, `exhausted`; `CoverageCampaign(plan, adapter, *, budget: ActiveBudget, record_case: Callable[[CaseExecutionRecord], Awaitable[None]])`; `async run(after_directed: Callable[[CoverageResult], Awaitable[None]] | None=None) -> CoverageResult`. `AuditLoop` añade kwargs `coverage_profile='legacy', coverage_plan=None, run_context=None`; `run_context` es Elephant de T9, con `record_case`, `refine_if_needed`, `options`, `registry` y `parent_id`.

- [ ] Escribir `test_completes_all_directed_and_600_unique_not_two_certificates`, `test_duplicates_do_not_fill_quotas_and_stop_at_200_candidates`, `test_same_execution_not_counted_in_two_families`; reloj inyectado evita depender de velocidad CI. Caso passed solo suma cuota si witness/oráculos/checks requeridos disponibles.
- [ ] Ejecutar `.venv/bin/python -m pytest tests/test_coverage_campaign.py tests/test_coverage_replay.py -q`; observar RED.
- [ ] Implementar en AuditLoop rama standard con campaña; legacy mantiene bucle anterior. Primero barrido dirigido, luego hook refinamiento solo si quedan familias y puede ejecutarse; después semillas por familia/índice. Todo trabajo determinista de campaña dentro de segmentos del presupuesto; la espera del hook fuera de ellos. Ceder `await asyncio.sleep(0)` entre secuencias; batch nunca >10, verificar límite antes de cada caso/hook.
- [ ] Añadir `test_budget_excludes_llm_wait_and_counts_generation_and_replay`, `test_budget_checked_before_min_iterations`, `test_first_violation_replays_once_from_clean_state`, `test_mismatching_or_skipped_replay_preserves_original`. Precedencia: cancel/fallo obligatorio, presupuesto, primer fallo/replay permitido, completo, agotamiento candidatos. Cancelación no inicia replay/refinamiento; replay no suma únicos.
- [ ] Añadir `test_unknown_capability_and_recoverable_case_error_leave_partial`, `test_unclassified_infrastructure_error_stops`, `test_legacy_direct_loop_keeps_old_stop_policy`. Dedupe hallazgo por checker/tipo/huella canónica conservando ocurrencias. Si hallazgo previo y fallo posterior, resultado sigue violation_found; error sin hallazgo es inconclusive. N/A solo subchecks opcionales previamente fijados.
- [ ] Repetir hasta GREEN; checkpoint registrar limitación del sobrepaso síncrono medido, no prometer30s extremo a extremo.

## Task 8 — Redactor sobre manifiesto cerrado

**Files:** crear `agent/llm/audit_report_writer.py`, `tests/test_audit_narrative.py`; modificar `agent/llm/prompts.py`, `agent/schemas/audit_narrative.py`.

**Interfaces:** `build_manifest(snapshot: AuditRunSnapshot, plan: CoveragePlan, result: CoverageResult) -> EvidenceManifest`; `validate_references(narrative: AuditNarrative, manifest: EvidenceManifest) -> AuditNarrative`; `AuditReportWriter(config=None, *, provider=None, output_language='es')`, `async write(manifest: EvidenceManifest) -> AuditNarrative`, `async close() -> None` con propiedad T3.

- [ ] Escribir `test_narrative_uses_real_provider_and_only_manifest_references`, `test_unknown_reference_rejects_entire_narrative`, `test_oversize_manifest_unavailable_without_truncation`. Probar límite256KiB exacto/+1 UTF-8 y payload sin600 secuencias completas, IDs siempre resolubles en evidencia servidor.
- [ ] Ejecutar `.venv/bin/python -m pytest tests/test_audit_narrative.py -q`; observar RED.
- [ ] Implementar prompt system estático/idioma + user untrusted_data, esquema estricto y overrides audit_report. Manifiesto incluye cantidades/pendientes/alcance/omisiones/IDs y distingue propuestas no ejecutadas. Exceso se detecta antes de proveedor y no hace segunda síntesis/truncado; el coordinador de T9 traduce fallo opcional a unavailable.
- [ ] Añadir `test_writer_cannot_change_verdict_counts_or_findings`, `test_writer_timeout_or_bad_contract_preserves_evidence` (integrar T9 al estar disponible); no convertir fallo en texto atribuido a IA. Mantener autoría solicitada vs resuelta, desconocida queda null.
- [ ] Repetir hasta GREEN; checkpoint pruebas de extras/privacidad de T1/T3 sin relajarlas.

## Task 9 — Elefante y runner compatible de extremo a extremo

**Files:** crear `agent/agents/elephant.py`, `tests/test_elephant_orchestrator.py`, `tests/test_runner_options.py`; modificar `audit_runner_enhanced.py`, `agent/loop/audit_loop.py`, wrappers generator/root_cause para no duplicar ciclos coordinados.

**Interfaces:** `ElephantOrchestrator(target, instance_factory, *, options: AuditRunOptions, llm_config: LLMConfig, registry: RunRegistry, session_id: str, run_id: str, problem_statement=None, code_path=None, code_snippet=None, enable_hybrid=True, is_mutant=False, mutant_id=None)`; `parent_id='elephant-'+run_id`; `async run() -> EnhancedAuditReport`, `async record_case(record) -> None`, `async refine_if_needed(coverage: CoverageResult) -> None`. Runner añade al final kwargs `output_language='es', coverage_profile='standard', seed=None, run_registry=None`; full-run propaga las mismas opciones. Cada run hijo del full guarda su propia semilla efectiva.

- [ ] Escribir `test_elephant_exists_before_spec_and_owns_all_workers`, `test_required_failure_stops_dependents_with_partial_snapshot`, `test_classic_zero_llm_workers_and_no_narrative`. Usar consumer/provider reales con MockTransport, capturar IDs/orden y entradas, no reemplazar Goldfish por mocks.
- [ ] Ejecutar `.venv/bin/python -m pytest tests/test_elephant_orchestrator.py tests/test_runner_options.py -q`; observar RED.
- [ ] Implementar orquestación: validar/reservar antes de extracción; spec default explícita si no planteamiento; configuración efectiva strict sin fallback en todas las tareas coordinadas; generación inicial obligatoria una vez; standard no usa generación LLM repetida del wrapper antiguo. Refinamiento máximo uno solo con huecos/presupuesto, respuesta asesora conserva executedFalse/INCONCLUSIVE. Puede mapear/priorizar únicamente family_id de allowlist servidor; texto sin mapeo queda unmapped, jamás eval/exec/operaciones del modelo.
- [ ] Implementar análisis secuencial de hallazgos admitidos (máximo20), preservando previos aunque otro falle. Usar finding_id nuevo validado por expected_finding_id, sin cambiar mutant_id. Después sellar manifiesto, redacción opcional y terminal del worker, ensamblar informe, publicar AUDIT_REPORT_EMITTED solo referencia/resumen. El servicio T10 es dueño del terminal global; runner directo finaliza snapshot sin emitir segundo global.
- [ ] Añadir `test_refinement_failure_keeps_plan_and_max_two_proposal_tasks`, `test_root_cause_cap_and_partial_results`, `test_report_includes_narrative_step_without_recursive_delivery`, `test_no_running_worker_after_cancel_or_failure`. Wrapper legado sigue importable; ruta coordinada no crea árboles start/completed duplicados para la misma operación.
- [ ] Añadir `test_cli_all_branches_forward_validated_options_and_model`: flags `--output-language {es,en}`, `--coverage-profile {standard,legacy}`, `--seed` rango64bit; incluido --full y --mutant (actualmente bypassa runner). Modelo explícito llega a las cuatro tareas. Entradas inválidas no construyen worker/upload; semilla None se resuelve una vez. Reporte standard parcial no dice ACEPTADO ni registra VN/FN como resultado concluyente de cobertura incompleta.
- [ ] Repetir hasta GREEN; ejecutar regresiones `tests/test_strict_hybrid.py tests/test_enhanced_integration.py tests/test_subagents.py`; checkpoint revisar API posicional anterior intacta y sin llamadas de red.

## Task 10 — API, snapshots y cancelación segura

**Files:** modificar `gui/{main,input_safety}.py`, `gui/services/audit_service.py`; crear `tests/test_run_report_api.py`; extender `tests/test_owasp_inputs.py`, `tests/test_websocket_live.py`.

**Interfaces:** ambos métodos enhanced de AuditService añaden `output_language='es', coverage_profile='standard', seed=None`; síncrono acepta `audit_mode='enhanced'` al final para simetría. `llm_config(provider, model)` incluye audit_report_model. Formularios añaden esos campos (seed opcional decimal estricto); `GET /api/audit/runs/{run_id}/report -> AuditRunSnapshot`,404 desconocido/expirado; inicio sin capacidad409. Usar el mismo RunRegistry para servicio/runner; no segunda reserva.

- [ ] Escribir `test_sync_and_stream_report_same_server_source`, `test_report_available_during_run_and_early_failure`, `test_invalid_options_before_tempfile_or_task`, `test_capacity_rejection_cleans_upload`. Validar idioma/perfil/seed antes de prepare_upload/LLM; el límite ASGI1MiB sigue vigente.
- [ ] Ejecutar `.venv/bin/python -m pytest tests/test_run_report_api.py tests/test_owasp_inputs.py tests/test_websocket_live.py -q`; observar RED.
- [ ] Implementar publicación AUDIT_STARTED con elephant ID, reserva protegida antes de task, task map/cancel compatible. Compartir finalizador idempotente entre background/fallback done callback para cancelación antes del primer paso; limpiar upload siempre, cerrar worker antes del único global. Cancelled usa AUDIT_FAILED reason_code=cancelled; otra excepción usa public_error/phase real. Sync termina con la misma evidencia/registro; streaming adjunta informe una vez en AUDIT_COMPLETED.
- [ ] Añadir `test_cancel_immediately_after_start_has_one_terminal_and_no_upload`, `test_disconnect_does_not_cancel_run`, `test_two_runs_do_not_share_reports_workers_or_language`; no usar sleep de duración arbitraria, barreras asyncio explícitas. La consulta de snapshot no depende de WebSocket ni de archivo JSONL.
- [ ] Repetir hasta GREEN; checkpoint ruta histórica /api/audit sin cambios, snapshots/errores sin configuración privada.

## Task 11 — Observatorio: idioma, detalle/modal y reporte canónico

**Files:** modificar `gui/templates/designs/observatorio.html`; crear `gui/static/js/audit_i18n.js`, `tests/test_goldfish_ui.py`, `tests/goldfish_dom_probe.js`; extender `tests/owasp_dom_probe.js`, `tests/test_observatorio_client.py`.

**Interfaces:** JS `setLanguage(language)`, `async fetchRunSnapshot(runId)`, `renderRunSnapshot(snapshot)`, `openStepDetail(stepId, trigger)`, `closeStepDetail()`. Estado `preferenceLanguage`, idioma inmutable por snapshot, `selectedStepId`, `snapshot`; funciones del probe solo en tests, no endpoints de inyección productivos.

- [ ] Antes de editar UI invocar `modern-web-guidance`, buscar guía enfocada a native dialog/focus con consulta inglesa genérica y recuperar recomendaciones; no escanear/rediseñar toda la app. Escribir `test_modal_and_report_use_server_step_ids`, `test_language_preference_is_captured_per_run`, `test_late_snapshot_other_run_is_ignored`; pruebas cliente existentes y probe DOM real deben fallar por comportamiento ausente, no solo buscar strings en HTML.
- [ ] Ejecutar `.venv/bin/python -m pytest tests/test_goldfish_ui.py tests/test_observatorio_client.py -q`; observar RED. Con preview real ejecutar probe inicial sobre app y observar falta de modal/pasos, sin contactar modelos.
- [ ] Implementar selector es/en persistido junto al tema, traducciones de controles/aria/fases/estados/razones/cobertura; `Intl` con locale del run. FormData captura idioma/perfil standard. Mantener inglés/español de una auditoría activa aunque cambie preferencia. Mostrar perfil/semilla/contadores, tres ejes de estado y aviso de cobertura limitada, nunca porcentajes de certeza.
- [ ] Implementar snapshot fetch al arrancar/reconectar, tras eventos de trabajo y al terminal (coalescer sin peticiones concurrentes ilimitadas); ignorar respuestas de run anterior. Eventos siguen como actividad/diagnóstico, pero pasos/casos/reporte vienen del servidor. Cada fase enumera TODOS sus pasos/Goldfish terminales y dirigidos/sembrados/replay; no solo último evento. Conservar selección al actualizar.
- [ ] Implementar `<dialog aria-labelledby>` con botón ampliar/cerrar, Escape nativo, foco inicial/restauración, scroll interno y estilos ambos temas/móvil. Al actualizar el contenido no reemplazar elemento enfocado ni cambiar selectedStepId. Mostrar resumen, salida aceptada, operación/seed/oráculo/checker/replay, estado/parent/modelo y referencias resolubles. Sin prompts ni chain-of-thought.
- [ ] Implementar informe con resultados deterministas, síntesis IA separada, pasos y límites; descarga del snapshot servidor completo (incluye evidencia parcial aun con report null). Eventos locales solo anexo diagnostic explícito. Insertar todo dato no confiable con textContent, también refs/código/Markdown; nunca innerHTML, enlaces o recursos del modelo.
- [ ] Añadir probe con `test_modal_focus_selection_survives_updates`, `test_hostile_narrative_and_case_are_inert`, `test_download_matches_server_cases_and_steps`: comprobar DOM, foco, blob JSON, cero nodos activos/peticiones payload; modal cerrar/desconectar no cancela auditoría.
- [ ] Verificar mediante preview_start (no Bash servidor), snapshot/click/fill/eval de inspección, console/network, inspect CSS; desktop +375x812 y ambos temas. Screenshot final y reset viewport desktop. Repetir pruebas GREEN; checkpoint sin inferencia externa ni fixtures secretos.

## Task 12 — Regresión completa y documentación de alcance

**Files:** completar `docs/goldfish-cobertura-informes.md`, actualizar `docs/api.md`; nuevas regresiones `tests/test_goldfish_acceptance.py`. No modificar documentos ajenos ni reescribir notas de trabajo previas.

**Interfaces:** usar runner/API/GUI reales ya definidos, fixtures de transporte sintético y reloj controlado. No añadir endpoints/product flags de prueba.

- [ ] Escribir `test_acceptance_standard_hash_bst_full_coverage_synthetic_clock`, `test_acceptance_mutants_preserve_evidence_and_single_replay`, `test_acceptance_optional_failure_and_early_cancel`. Probar Hash/BST sanos, M1–M6, clásico/híbrido, es/en, legacy; cada caso usa plan/semilla explícitos y contexto reducido. Verificar evidencia/manifiesto/snapshot/download idénticos donde corresponda, y como máximo dos tareas de propuesta independientemente de600 secuencias.
- [ ] Ejecutar `.venv/bin/python -m pytest tests/test_goldfish_acceptance.py -q`; si revela fallo nuevo, observar RED y corregir el componente propietario antes de continuar; no relajar cuotas/validadores ni esconder un resultado sano rechazado por invariante real.
- [ ] Documentar firmas/flags, endpoint/retención/404/409, catálogo/semillas/retornos, timeout por tarea y presupuesto activo, estados parciales, capacidad unsupported y referencia finding_id nueva vs mutant_id heredado. Diferenciar tareas LLM, HTTP, secuencias, operaciones y replay. Adjuntos no ejecutados; JSON no prueba veracidad; sin garantía estadística/global ni aislamiento OS.
- [ ] Ejecutar `.venv/bin/python -m pytest -q --tb=short`; registrar todos los fallos/advertencias por nombre, no solo número. Ejecutar `git diff --check` y revisar estado/diff de archivos tocados sin incluir secretos/logs previos. Las373 pruebas/6 subtests anteriores no sustituyen esta ejecución.
- [ ] Revisión final independiente sobre el diff del alcance (sin volver a revisar ruido preexistente como si fuese nuevo); corregir cada hallazgo confirmado con prueba RED/GREEN. Si una verificación no se puede completar, reportar qué no cubrió; no afirmar inferencia real a partir de mocks o animaciones.
- [ ] Añadir entrada breve en `equipo2_bitacora2/bitacora.md` y actualizar estado/pendientes de `_resumen.md` solo por herramientas Obsidian disponibles. Si falla/no está expuesta la herramienta requerida, informarlo y seguir sin acceso directo a la bóveda. Sin commits/push.

## Autorrevisión del plan (2026-12-05)

- Diseño §§5–6: T3/T4/T9 cubren nacimiento del Elefante, propiedad de clientes, efimeridad, timeout, cierre y terminales; no crear nodos decorativos.
- Diseño §7 y §7.1–7.7: T1/T5/T6/T7/T9/T12 cubren familias/IDs/capacidades, seeds/únicos, oráculos limpios por operación, replay/parada/presupuesto y compatibilidad. No hay reducción de denominadores por sugerencias LLM.
- Diseño §8: T1/T2/T9/T10/T11 cubren registro fuente de verdad, parciales, retención coordinada, informe sin autorreferencia y recuperación.
- Diseño §§9–11: T1/T3/T8/T11 cubren idioma inmutable, narrativa referenciada y modal accesible/inert rendering; no traducir evidencia original.
- Cinco clases Review Focus tienen pruebas con nombre en sus tareas. Las firmas/DTO compartidos se definen antes de consumirse; los tests de integración dependientes se completan al existir T9/T10.
- Dependencias: T1 → T2/T3 → T4/T5 → T6 → T7 → T8 → T9 → T10 → T11 → T12. Son componentes de una sola funcionalidad: no abrir sesiones/ramas de implementación separadas para piezas que deben integrarse aquí.
- No se ejecutó este plan al redactarlo. No queda autorizado ejecutar código arbitrario, red externa de modelos, commit o push.
