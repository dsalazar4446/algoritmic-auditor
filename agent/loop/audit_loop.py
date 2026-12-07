"""
Orquestador del Bucle de Auditoría Algorítmica (Audit Loop).
Ejecuta el ciclo formal: Proponer -> Ejecutar -> Verificar -> Corregir/Refinar.
Garantiza al menos 2 iteraciones documentadas y emite un AuditReport formal con matriz de detección.

Refactored to use subagent architecture:
- GeneratorAgent (GENERATION phase)
- ExecutorAgent (EXECUTION phase)
- EvaluatorAgent (VERIFICATION phase)
- RootCauseAgent (ROOT_CAUSE phase, optional)

All subagents publish events to EventBus for real-time observability.
"""
import time
import uuid
from typing import Any, Callable, Dict, List, Optional

from agent.context.context_builder import ContextBuilder
from agent.schemas.hypothesis import AlgorithmTarget, AuditHypothesis, HypothesisSet, HypothesisSource, HypothesisStatus
from agent.llm.errors import public_error
from agent.schemas.verification import VerificationCertificate, Verdict
from agent.schemas.audit_report import AuditReport, AuditFinding, DetectionMatrix, EnhancedAuditReport, RootCauseAnalysis
from agent.schemas.formal_spec import FormalSpec, validate_spec_consistency
from agent.generator import Generator
from agent.executor import Executor
from agent.evaluator import Evaluator
from agent.memory.working_memory import WorkingMemory
from agent.memory.hypothesis_tracker import HypothesisTracker
from agent.memory.audit_evidence_store import AuditEvidenceStore
from agent.loop.stopping_criteria import StoppingCriteria, StopReason
from agent.logger import AuditLogger
from agent.llm.hybrid_generator import HybridGenerator, LLMHypothesisAugmenter
from agent.llm.config import LLMConfig, get_config

# Subagent imports
from agent.agents.base_agent import BaseAgent, AgentState
from agent.agents.generator_agent import GeneratorAgent
from agent.agents.executor_agent import ExecutorAgent
from agent.agents.evaluator_agent import EvaluatorAgent
from agent.agents.root_cause_agent import RootCauseAgent

# Event system
from agent.events.schema import EventType, PhaseType, create_run_scoped_event
from agent.events.bus import get_event_bus

try:
    from agent.llm.root_cause_analyzer import RootCauseAnalyzer
    ROOT_CAUSE_AVAILABLE = True
except ImportError:
    ROOT_CAUSE_AVAILABLE = False
    RootCauseAnalyzer = None


class AuditLoop:
    """Orquesta el ciclo GEE para auditar una implementación o mutante.

    Refactored to use autonomous subagents that communicate via EventBus:
    - GeneratorAgent: Genera hipótesis (fase GENERATION)
    - ExecutorAgent: Ejecuta tests en sandbox (fase EXECUTION)
    - EvaluatorAgent: Verifica estado con validadores deterministas (fase VERIFICATION)
    - RootCauseAgent: Analiza hallazgos para causas raíz (fase ROOT_CAUSE, opcional)

    Enhanced with hybrid AI capabilities:
    - formal_spec: Formal specification from Problem Statement Engine
    - llm_config: LLM configuration for hybrid generation
    - root_cause_analyzer: Optional RootCauseAnalyzer for post-audit analysis
    """

    def __init__(
        self,
        target: AlgorithmTarget,
        instance_factory: Callable[[], Any],
        is_mutant: bool = False,
        mutant_id: Optional[str] = None,
        min_iterations: int = 2,
        max_iterations: int = 5,
        stop_on_first_refutation: bool = False,
        logger: Optional[AuditLogger] = None,
        verbose: bool = False,
        # NEW: Hybrid AI parameters
        formal_spec: Optional[FormalSpec] = None,
        llm_config: Optional[LLMConfig] = None,
        code_snippet: Optional[str] = None,
        enable_hybrid: bool = True,
        session_id: Optional[str] = None,
        run_id: Optional[str] = None,
        coverage_profile: str = 'legacy',
        coverage_plan=None,
        run_context=None,
    ):
        if formal_spec is not None:
            validate_spec_consistency(formal_spec, target)
        if coverage_profile not in ('legacy', 'standard'):
            raise ValueError('Unsupported coverage profile')
        self.coverage_profile = coverage_profile
        self.coverage_plan = coverage_plan
        self.run_context = run_context
        self.target = target
        self.instance_factory = instance_factory
        self.is_mutant = is_mutant
        self.mutant_id = mutant_id
        self.verbose = verbose

        # Session and run identification
        self.session_id = session_id or str(uuid.uuid4())
        self.run_id = run_id or str(uuid.uuid4())

        # Core memory and tracking components
        self.context_builder = ContextBuilder(target=target)
        self.working_memory = WorkingMemory(target_algorithm=target.value)
        self.hypothesis_tracker = HypothesisTracker()
        self.evidence_store = AuditEvidenceStore()
        self.stopping_criteria = StoppingCriteria(
            min_iterations=min_iterations,
            max_iterations=max_iterations,
            stop_on_first_refutation=stop_on_first_refutation,
            allow_early_convergence=not is_mutant
        )
        self.logger = logger or AuditLogger()

        # Core GEE components (kept for fallback/compatibility)
        self.generator = Generator(self.context_builder)
        self.executor = Executor()
        self.evaluator = Evaluator(
            working_memory=self.working_memory,
            hypothesis_tracker=self.hypothesis_tracker,
            evidence_store=self.evidence_store
        )

        # Hybrid AI components
        self.formal_spec = formal_spec
        self.llm_config = llm_config or get_config()
        self.code_snippet = code_snippet
        self.enable_hybrid = enable_hybrid

        # Hybrid generator (lazy initialization)
        self._hybrid_generator: Optional[HybridGenerator] = None

        # Event bus for real-time communication
        self._event_bus = get_event_bus()

        # Subagents (initialized lazily)
        self._generator_agent: Optional[GeneratorAgent] = None
        self._executor_agent: Optional[ExecutorAgent] = None
        self._evaluator_agent: Optional[EvaluatorAgent] = None
        self._root_cause_agent: Optional[RootCauseAgent] = None

    @property
    def hybrid_generator(self) -> Optional[HybridGenerator]:
        """Lazy initialization of hybrid generator."""
        if self._hybrid_generator is None and self.enable_hybrid:
            augmenter = LLMHypothesisAugmenter(self.llm_config)
            self._hybrid_generator = HybridGenerator(
                deterministic_generator=self.generator,
                llm_augmenter=augmenter,
                config=self.llm_config,
            )
        return self._hybrid_generator

    @property
    def generator_agent(self) -> GeneratorAgent:
        """Lazy initialization of GeneratorAgent."""
        if self._generator_agent is None:
            self._generator_agent = GeneratorAgent(
                agent_id=f"generator-{self.run_id[:8]}",
                parent_id=self.run_id,
                session_id=self.session_id,
                run_id=self.run_id,
                target=self.target,
                formal_spec=self.formal_spec,
                llm_config=self.llm_config,
                code_snippet=self._get_code_snippet(),
                enable_hybrid=self.enable_hybrid,
                logger=self.logger,
            )
        return self._generator_agent

    @property
    def executor_agent(self) -> ExecutorAgent:
        """Lazy initialization of ExecutorAgent."""
        if self._executor_agent is None:
            self._executor_agent = ExecutorAgent(
                agent_id=f"executor-{self.run_id[:8]}",
                parent_id=self.run_id,
                session_id=self.session_id,
                run_id=self.run_id,
                target=self.target,
                instance_factory=self.instance_factory,
                logger=self.logger,
            )
        return self._executor_agent

    @property
    def evaluator_agent(self) -> EvaluatorAgent:
        """Lazy initialization of EvaluatorAgent."""
        if self._evaluator_agent is None:
            self._evaluator_agent = EvaluatorAgent(
                agent_id=f"evaluator-{self.run_id[:8]}",
                parent_id=self.run_id,
                session_id=self.session_id,
                run_id=self.run_id,
                target=self.target,
                evaluator=self.evaluator,
                logger=self.logger,
            )
        return self._evaluator_agent

    @property
    def root_cause_agent(self) -> Optional[RootCauseAgent]:
        """Lazy initialization of RootCauseAgent (only if available)."""
        if self._root_cause_agent is None and ROOT_CAUSE_AVAILABLE and self.formal_spec:
            self._root_cause_agent = RootCauseAgent(
                agent_id=f"rootcause-{self.run_id[:8]}",
                parent_id=self.run_id,
                session_id=self.session_id,
                run_id=self.run_id,
                formal_spec=self.formal_spec,
                llm_config=self.llm_config,
                code_snippet=self._get_code_snippet(),
                logger=self.logger,
            )
        return self._root_cause_agent

    def _get_code_snippet(self) -> str:
        """Get code snippet for LLM hypothesis generation."""
        if self.code_snippet:
            return self.code_snippet
        # Try to get from instance factory if it's a class
        try:
            instance = self.instance_factory()
            if hasattr(instance, "__class__"):
                import inspect
                return inspect.getsource(instance.__class__)
        except Exception:
            pass
        return f"# {self.target.value} algorithm implementation"

    async def _publish_orchestrator_event(
        self,
        event_type: EventType,
        phase: PhaseType,
        iteration: int,
        details: Dict[str, Any],
    ) -> None:
        """Publish an orchestrator-level event to the EventBus."""
        event = create_run_scoped_event(
            event_type=event_type,
            session_id=self.session_id,
            run_id=self.run_id,
            agent_id="orchestrator",
            parent_id=self.run_id,
            phase=phase,
            iteration=iteration,
            details=details,
        )
        await self._event_bus.publish(event)

        # Also log via AuditLogger
        self.logger.log_event(
            event_type=event_type.value,
            session_id=self.session_id,
            iteration=iteration,
            details=details,
            run_id=self.run_id,
            agent_id="orchestrator",
            parent_id=self.run_id,
            phase=phase.value,
            publish=False,
        )

    def run(self) -> AuditReport:
        """Sync version - runs async in new event loop."""
        import asyncio
        try:
            loop = asyncio.get_running_loop()
            # If we're in an async context, we need to run in a thread
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, self.run_async())
                return future.result()
        except RuntimeError:
            # No running event loop - safe to use asyncio.run
            return asyncio.run(self.run_async())

    async def _run_standard(self) -> AuditReport:
        from agent.coverage.adapters import resolve_adapter
        from agent.coverage.catalog import build_plan
        from agent.coverage.campaign import ActiveBudget, CoverageCampaign
        from agent.schemas.run_types import AuditRunOptions
        from agent.i18n import message
        adapter = resolve_adapter(self.target, self.instance_factory)
        options = self.run_context.options if self.run_context else AuditRunOptions()
        self.coverage_plan = self.coverage_plan or build_plan(self.target, adapter, options)
        self.case_records = []
        self._root_cause_analyses = []
        findings = []
        async def record_case(record):
            self.case_records.append(record)
            hypothesis = AuditHypothesis(id='coverage-' + record.definition.case_id, target=self.target,
                hypothesis_type='INVARIANT', statement=record.definition.family_id,
                formal_invariant='observables == oracle; structural invariants', test_strategy='lockstep')
            self.evaluator.evaluate_case(record, hypothesis, is_mutant=self.is_mutant, mutant_id=self.mutant_id)
            if record.status == 'violation' and not record.definition.case_id.endswith('.replay'):
                for check in record.checks:
                    if check.passed: continue
                    finding_id = f'finding-{self.run_id}-{len(findings)+1}'
                    record.finding_ids.append(finding_id)
                    findings.append(AuditFinding(finding_id=finding_id, case_id=record.definition.case_id,
                        checker_id=check.checker_id, violation_type=check.violation_type,
                        operation_index=check.operation_index, occurrences=[record.definition.case_id],
                        mutant_id=self.mutant_id, expected_behavior=record.definition.family_id,
                        observed_behavior=message('result.violation_found', options.output_language),
                        classification='VP' if self.is_mutant else 'FP',
                        counterexample={'operations': [op.model_dump(mode='json') for op in record.definition.operations],
                            'original_description': check.original_description}))
            if self.run_context: await self.run_context.record_case(record)
        self.coverage_result = await CoverageCampaign(self.coverage_plan, adapter,
            budget=ActiveBudget(self.coverage_plan.active_budget_seconds), record_case=record_case).run(
                self.run_context.refine_if_needed if self.run_context else None)
        for finding in findings:
            finding.replay = next((r for r in self.coverage_result.reproductions if r.original_case_id == finding.case_id), None)
        matrix = DetectionMatrix()
        if findings:
            if self.is_mutant: matrix.true_positives = 1
            else: matrix.false_positives = 1
        elif self.coverage_result.status == 'complete':
            if self.is_mutant: matrix.false_negatives = 1
            else: matrix.true_negatives = 1
        return AuditReport(session_id=self.session_id, algorithm=self.target.value,
            iterations_count=len(self.case_records), total_hypotheses=len(self.case_records),
            accepted_count=sum(r.status == 'passed' for r in self.case_records),
            refuted_count=sum(r.status == 'violation' for r in self.case_records), findings=findings,
            summary=message('result.' + self.coverage_result.outcome, options.output_language),
            verification_scope=message('scope.standard', options.output_language), detection_matrix=matrix)

    async def _publish_step(self, phase: PhaseType, status: str = 'completed', code: str = 'status.completed', **details) -> None:
        """Publish a deterministic step to RunRegistry via run_context."""
        if self.run_context and hasattr(self.run_context, 'publish_step'):
            from agent.schemas.run_types import AuditStepRecord
            from datetime import datetime, timezone
            from agent.events.schema import EventType, create_run_scoped_event
            import uuid
            sequence = getattr(self, '_step_sequence', 0) + 1
            self._step_sequence = sequence
            agent_id = f'orchestrator-{self.run_id[:8]}'
            step = AuditStepRecord(
                step_id=f'step-{self.run_id}-{sequence}',
                run_id=self.run_id,
                sequence=sequence,
                phase=phase,
                agent_id=agent_id,
                parent_id=self.run_id,
                kind='deterministic',
                status=status,
                message_code=code,
                message=details.get('message', ''),
                accepted_output=details.get('accepted_output'),
                evidence_ids=details.get('evidence_ids', []),
                reason_code=details.get('reason_code'),
                finished_at=datetime.now(timezone.utc)
            )
            event = create_run_scoped_event(
                event_type=EventType.PHASE_TRANSITION,
                session_id=self.session_id,
                run_id=self.run_id,
                agent_id=agent_id,
                parent_id=self.run_id,
                phase=phase,
                iteration=details.get('iteration', 0),
                details=details
            )
            await self.run_context.publish_step(step, event)

    async def run_async(self) -> AuditReport:
        """
        Ejecuta el bucle completo de auditoría usando subagentes autónomos.

        Orquesta el ciclo GEE delegando a subagentes especializados:
        1. GENERATION - GeneratorAgent propone hipótesis
        2. EXECUTION - ExecutorAgent ejecuta tests en sandbox
        3. VERIFICATION - EvaluatorAgent verifica con validadores deterministas
        4. ROOT_CAUSE (opcional) - RootCauseAgent analiza hallazgos

        Returns:
            AuditReport con hallazgos, matriz de detección y veredicto
        """
        if self.coverage_profile == 'standard':
            return await self._run_standard()
        # Recheck mutable specs before any generation or execution begins.
        if self.formal_spec is not None:
            validate_spec_consistency(self.formal_spec, self.target)
        start_time = time.perf_counter()
        iteration = 0
        findings: List[AuditFinding] = []
        ai_proposals = []
        proposal_keys = set()
        ai_generation_succeeded = False
        stop_reason = StopReason.MIN_ITERATIONS_NOT_MET
        stop_message = ""

        # Publish orchestrator started event
        await self._publish_orchestrator_event(
            event_type=EventType.AGENT_STARTED,
            phase=PhaseType.SPECIFICATION,
            iteration=0,
            details={
                "target": self.target.value,
                "is_mutant": self.is_mutant,
                "mutant_id": self.mutant_id,
                "enable_hybrid": self.enable_hybrid,
                "has_formal_spec": self.formal_spec is not None,
            },
        )
            # Register SPECIFICATION step
        await self._publish_step(PhaseType.SPECIFICATION, iteration=0, message='SPECIFICATION started')

        while True:
            iteration += 1
            self.working_memory.next_iteration()

            # ============ FASE 1: GENERATION ============
            await self._publish_orchestrator_event(
                event_type=EventType.PHASE_TRANSITION,
                phase=PhaseType.GENERATION,
                iteration=iteration,
                details={"phase": "GENERATION", "action": "start"},
            )
            # Register GENERATION step
            await self._publish_step(PhaseType.GENERATION, iteration=iteration, message='GENERATION started')

            gen_task = {
                "iteration": iteration,
                "deterministic_generator": self.generator,
            }
            gen_result = await self.generator_agent.run(gen_task)

            hypothesis_set = gen_result.get("hypothesis_set")
            primary_hypothesis = gen_result.get("primary_hypothesis")
            remaining_hypotheses = gen_result.get("remaining_hypotheses", [])

            if not primary_hypothesis:
                # Fallback to deterministic generator
                primary_hypothesis = self.generator.generate_hypothesis(iteration=iteration)

            self.working_memory.set_active_hypothesis(primary_hypothesis)
            self.hypothesis_tracker.register(primary_hypothesis)
            for proposal in remaining_hypotheses:
                if proposal.source != HypothesisSource.LLM or not proposal.metadata.get('llm_generated'):
                    continue
                ai_generation_succeeded = True
                key = (' '.join(proposal.statement.lower().split()),
                       ' '.join(proposal.formal_invariant.split()))
                if key in proposal_keys:
                    continue
                proposal_keys.add(key)
                proposal = proposal.model_copy(deep=True)
                proposal.id = f'LLM-{self.run_id}-{len(ai_proposals) + 1:02d}'
                proposal.status = HypothesisStatus.INCONCLUSIVE
                proposal.metadata.update(executed=False,
                    reason='Estrategia en lenguaje natural, sin prueba ejecutable; no certificada.')
                ai_proposals.append(proposal)
                await self._publish_orchestrator_event(
                    EventType.HYPOTHESIS_PROPOSED, PhaseType.GENERATION, iteration,
                    {'hypothesis_id': proposal.id, 'source': 'llm', 'executed': False,
                     'status': 'INCONCLUSIVE', 'statement': proposal.statement,
                     'message': 'Propuesta IA no ejecutada (inconclusa): ' + proposal.statement})

            # ============ FASE 2: EXECUTION ============
            await self._publish_orchestrator_event(
                event_type=EventType.PHASE_TRANSITION,
                phase=PhaseType.EXECUTION,
                iteration=iteration,
                details={"phase": "EXECUTION", "action": "start"},
            )
            # Register EXECUTION step
            await self._publish_step(PhaseType.EXECUTION, iteration=iteration, message='EXECUTION started')

            exec_task = {
                "iteration": iteration,
                "hypothesis": primary_hypothesis,
                "generator": self.generator,
            }
            try:
                exec_result = await self.executor_agent.run(exec_task)
            except Exception as exc:
                # Infrastructure failure in executor - mark run as failed
                await self._publish_orchestrator_event(
                    EventType.AGENT_FAILED, PhaseType.EXECUTION, iteration,
                    {"error": public_error(exc), "message": "Fallo de infraestructura en ejecutor; auditoría marcada como fallida."},
                )
                raise

            execution_result = exec_result.get("execution_result")
            operations = exec_result.get("operations", [])
            # Get the instance that was used for execution (from executor agent)
            instance = exec_result.get("instance") or self.instance_factory()
            self.working_memory.record_execution(execution_result)

            # ============ FASE 3: VERIFICATION ============
            await self._publish_orchestrator_event(
                event_type=EventType.PHASE_TRANSITION,
                phase=PhaseType.VERIFICATION,
                iteration=iteration,
                details={"phase": "VERIFICATION", "action": "start"},
            )
            # Register VERIFICATION step
            await self._publish_step(PhaseType.VERIFICATION, iteration=iteration, message='VERIFICATION started')

            eval_task = {
                "iteration": iteration,
                "hypothesis": primary_hypothesis,
                "instance": instance,
                "is_mutant": self.is_mutant,
                "mutant_id": self.mutant_id,
            }
            try:
                eval_result = await self.evaluator_agent.run(eval_task)
            except Exception as exc:
                # Infrastructure failure in evaluator - mark run as failed
                await self._publish_orchestrator_event(
                    EventType.AGENT_FAILED, PhaseType.VERIFICATION, iteration,
                    {"error": public_error(exc), "message": "Fallo de infraestructura en evaluador; auditoría marcada como fallida."},
                )
                raise

            certificate = eval_result.get("certificate")
            verdict = eval_result.get("verdict")
            violations = eval_result.get("violations", [])

            # ============ FASE 4: CORREGIR / REFINAR ============
            if verdict == Verdict.REFUTED:
                finding = AuditFinding(
                    mutant_id=self.mutant_id,
                    expected_behavior=primary_hypothesis.statement,
                    observed_behavior=f"Violaciones detectadas: {'; '.join(violations)}",
                    classification="VP" if self.is_mutant else "FP",
                    counterexample={"operations": operations, "violations": violations}
                )
                findings.append(finding)

            # ============ EVALUAR CRITERIOS DE PARADA ============
            elapsed = time.perf_counter() - start_time
            should_stop, stop_reason, stop_message = self.stopping_criteria.evaluate(
                current_iteration=iteration,
                counterexamples_count=len(self.evidence_store.get_all_counterexamples()),
                certificates=self.evidence_store.get_all_certificates(),
                elapsed_seconds=elapsed
            )

            if self.verbose:
                source_info = getattr(primary_hypothesis, 'source', 'deterministic')
                conf_info = getattr(primary_hypothesis, 'confidence', 1.0)
                print(f"      [Iteración {iteration}]")
                print(f"        1. PROPONER : {primary_hypothesis.id} ({source_info}, conf={conf_info:.2f}) -> '{primary_hypothesis.statement}'")
                print(f"           Invariante: {primary_hypothesis.formal_invariant}")
                print(f"        2. EJECUTAR : {len(operations)} operaciones -> Éxito: {execution_result.success} ({execution_result.execution_time_ms:.2f}ms)")
                print(f"        3. VERIFICAR: {verdict.value} por {certificate.certified_by} -> Violaciones: {len(violations)}")
                if violations:
                    for v in violations:
                        print(f"           [!] {v}")
                print(f"        4. ESTADO   : {stop_message} (Parar: {should_stop})")

            if should_stop:
                break

        # ============ FASE 5: ROOT_CAUSE (opcional) ============
        root_cause_analyses = []
        if findings and self.enable_hybrid and self.root_cause_agent:
            await self._publish_orchestrator_event(
                event_type=EventType.PHASE_TRANSITION,
                phase=PhaseType.ROOT_CAUSE,
                iteration=iteration,
                details={"phase": "ROOT_CAUSE", "action": "start", "findings_count": len(findings)},
            )
            # Register ROOT_CAUSE step
            await self._publish_step(PhaseType.ROOT_CAUSE, iteration=iteration, message='ROOT_CAUSE started')

            rc_task = {
                "iteration": iteration,
                "findings": findings,
                "certificates": self.evidence_store.get_all_certificates(),
            }
            try:
                rc_result = await self.root_cause_agent.run(rc_task)
                root_cause_analyses = rc_result.get("root_cause_analyses", [])
            except Exception as exc:
                # Optional explanations must not discard certified evidence.
                await self._publish_orchestrator_event(
                    EventType.ROOT_CAUSE_ANALYSIS_FAILED, PhaseType.ROOT_CAUSE, iteration,
                    {"error": public_error(exc), "message": "Explicación de causa raíz no disponible; se conserva la evidencia determinista."},
                )
        else:
            await self._publish_orchestrator_event(
                EventType.PHASE_TRANSITION, PhaseType.ROOT_CAUSE, iteration,
                {"action": "skipped", "message": "Causa raíz omitida: sin hallazgos o modo clásico."},
            )
        self._root_cause_analyses = root_cause_analyses

        # ============ FASE 6: EVIDENCE ============
        await self._publish_orchestrator_event(
            event_type=EventType.PHASE_TRANSITION,
            phase=PhaseType.EVIDENCE,
            iteration=iteration,
            details={"phase": "EVIDENCE", "action": "compile"},
        )
        # Register EVIDENCE step
        await self._publish_step(PhaseType.EVIDENCE, iteration=iteration, message='EVIDENCE compilation started')

        # Ensamblar matriz de detección
        detection_matrix = self.evidence_store.get_detection_matrix()
        if not self.is_mutant and len(findings) == 0:
            detection_matrix.true_negatives = max(1, detection_matrix.true_negatives)

        # Determinar veredicto general
        if len(findings) > 0:
            final_verdict = "RECHAZADO" if not self.is_mutant else "MUTANTE_DETECTADO_VP"
            summary = f"Auditoría completó {iteration} iteraciones. Se detectaron {len(findings)} anomalías estructurales. Razón de parada: {stop_message}"
        else:
            final_verdict = "ACEPTADO"
            summary = f"Auditoría completó {iteration} iteraciones sin violaciones estructurales. Todos los certificados validados formalmente. Razón de parada: {stop_message}"

        report = AuditReport(
            session_id=self.session_id,
            algorithm=self.target.value,
            iterations_count=iteration,
            ai_generation_succeeded=ai_generation_succeeded,
            ai_proposals=ai_proposals,
            total_hypotheses=len(self.hypothesis_tracker.get_all()),
            accepted_count=len(self.hypothesis_tracker.get_confirmed()),
            refuted_count=len(self.hypothesis_tracker.get_refuted()),
            findings=findings,
            summary=summary,
            detection_matrix=detection_matrix
        )

        # Coordinated runs deliver only the final enriched report.
        if self.run_context is not None:
            return report
        # Publish completion event
        await self._publish_orchestrator_event(
            event_type=EventType.AUDIT_REPORT_EMITTED,
            phase=PhaseType.EVIDENCE,
            iteration=iteration,
            details={
                "verdict": final_verdict,
                "summary": summary,
                "findings_count": len(findings),
                "iterations": iteration,
            },
        )

        return report

    async def run_with_root_cause_analysis(self) -> EnhancedAuditReport:
        """Run audit loop and then perform root cause analysis on findings.

        Returns EnhancedAuditReport with root cause analyses.
        """
        # Run standard audit using async version
        base_report = await self.run_async()

        return EnhancedAuditReport(
            base_report=base_report,
            formal_spec=self.formal_spec,
            root_cause_analyses=self._root_cause_analyses,
        )