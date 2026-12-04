"""
Orquestador del Bucle de Auditoría Algorítmica (Audit Loop).
Ejecuta el ciclo formal: Proponer -> Ejecutar -> Verificar -> Corregir/Refinar.
Garantiza al menos 2 iteraciones documentadas y emite un AuditReport formal con matriz de detección.

Extended with hybrid LLM support:
- Accepts formal_spec from Problem Statement Engine
- Uses HybridGenerator for augmented hypothesis generation
- Integrates RootCauseAnalyzer for finding explanations
"""
import time
from typing import Any, Callable, Dict, List, Optional

from agent.context.context_builder import ContextBuilder
from agent.schemas.hypothesis import AlgorithmTarget, AuditHypothesis, HypothesisSet, HypothesisSource
from agent.schemas.verification import VerificationCertificate, Verdict
from agent.schemas.audit_report import AuditReport, AuditFinding, DetectionMatrix
from agent.schemas.formal_spec import FormalSpec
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

try:
    from agent.llm.root_cause_analyzer import RootCauseAnalyzer
    ROOT_CAUSE_AVAILABLE = True
except ImportError:
    ROOT_CAUSE_AVAILABLE = False


class AuditLoop:
    """Orquesta el ciclo GEE para auditar una implementación o mutante.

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
    ):
        self.target = target
        self.instance_factory = instance_factory
        self.is_mutant = is_mutant
        self.mutant_id = mutant_id
        self.verbose = verbose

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

        # Core GEE components (unchanged)
        self.generator = Generator(self.context_builder)
        self.executor = Executor()
        self.evaluator = Evaluator(
            working_memory=self.working_memory,
            hypothesis_tracker=self.hypothesis_tracker,
            evidence_store=self.evidence_store
        )

        # NEW: Hybrid AI components
        self.formal_spec = formal_spec
        self.llm_config = llm_config or get_config()
        self.code_snippet = code_snippet
        self.enable_hybrid = enable_hybrid

        # Hybrid generator (lazy initialization)
        self._hybrid_generator: Optional[HybridGenerator] = None

    @property
    def hybrid_generator(self) -> HybridGenerator:
        """Lazy initialization of hybrid generator."""
        if self._hybrid_generator is None and self.enable_hybrid:
            augmenter = LLMHypothesisAugmenter(self.llm_config)
            self._hybrid_generator = HybridGenerator(
                deterministic_generator=self.generator,
                llm_augmenter=augmenter,
                config=self.llm_config,
            )
        return self._hybrid_generator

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

    async def run(self) -> AuditReport:
        """
        Ejecuta el bucle completo de auditoría y retorna el dictamen estructurado.
        Async version for use with hybrid generator.
        """
        start_time = time.perf_counter()
        iteration = 0
        findings: List[AuditFinding] = []
        stop_reason = StopReason.MIN_ITERATIONS_NOT_MET
        stop_message = ""

        while True:
            iteration += 1
            self.working_memory.next_iteration()

            # 1. PROPONER (Generator - now Hybrid if enabled)
            if self.enable_hybrid and self.hybrid_generator and self.formal_spec:
                # Use hybrid generator (async)
                hypothesis_set = await self.hybrid_generator.generate_hypotheses(
                    target=self.target,
                    formal_spec=self.formal_spec,
                    code_snippet=self._get_code_snippet(),
                    iteration=iteration,
                    max_total_hypotheses=10,
                )
                # Use first hypothesis for this iteration (round-robin or priority)
                if hypothesis_set.hypotheses:
                    hypothesis = hypothesis_set.hypotheses[0]
                    # Store remaining for future iterations
                    self.working_memory.set_hypothesis_pool(hypothesis_set.hypotheses[1:])
                else:
                    # Fallback to deterministic
                    hypothesis = self.generator.generate_hypothesis(iteration=iteration)
            else:
                # Original deterministic path
                hypothesis = self.generator.generate_hypothesis(iteration=iteration)

            self.working_memory.set_active_hypothesis(hypothesis)
            self.hypothesis_tracker.register(hypothesis)

            self.logger.log_event(
                event_type="HYPOTHESIS_PROPOSED",
                session_id=self.working_memory.session_id,
                iteration=iteration,
                details={
                    "hypothesis_id": hypothesis.id,
                    "statement": hypothesis.statement,
                    "invariant": hypothesis.formal_invariant,
                    "source": hypothesis.source.value if hasattr(hypothesis, 'source') else "deterministic",
                    "confidence": getattr(hypothesis, 'confidence', 1.0),
                    "priority": getattr(hypothesis, 'priority', 3),
                }
            )

            # 2. EJECUTAR (Executor en Sandbox)
            instance = self.instance_factory()
            operations = self.generator.generate_test_operations(hypothesis)
            exec_output = self.executor.execute_test(
                target_instance=instance,
                operations=operations,
                run_differential=True,
                target_type=self.target.value
            )
            exec_res = exec_output["execution_result"]
            self.working_memory.record_execution(exec_res)

            self.logger.log_event(
                event_type="EXECUTION_COMPLETED",
                session_id=self.working_memory.session_id,
                iteration=iteration,
                details={
                    "operations_count": len(operations),
                    "execution_time_ms": exec_res.execution_time_ms,
                    "success": exec_res.success,
                    "error": exec_res.error
                }
            )

            # 3. VERIFICAR (Evaluator con Validadores Deterministas)
            cert: VerificationCertificate = self.evaluator.evaluate_state(
                target_instance=instance,
                target_type=self.target.value,
                hypothesis=hypothesis,
                is_mutant=self.is_mutant,
                mutant_id=self.mutant_id
            )

            self.logger.log_event(
                event_type="VERIFICATION_CERTIFIED",
                session_id=self.working_memory.session_id,
                iteration=iteration,
                details={
                    "verdict": cert.verdict.value,
                    "violations": cert.violations,
                    "certified_by": cert.certified_by
                }
            )

            # 4. CORREGIR / REFINAR
            if cert.verdict == Verdict.REFUTED:
                finding = AuditFinding(
                    mutant_id=self.mutant_id,
                    expected_behavior=hypothesis.statement,
                    observed_behavior=f"Violaciones detectadas: {'; '.join(cert.violations)}",
                    classification="VP" if self.is_mutant else "FP",
                    counterexample={"operations": operations, "violations": cert.violations}
                )
                findings.append(finding)

            # Evaluar criterios formales de parada
            elapsed = time.perf_counter() - start_time
            should_stop, stop_reason, stop_message = self.stopping_criteria.evaluate(
                current_iteration=iteration,
                counterexamples_count=len(self.evidence_store.get_all_counterexamples()),
                certificates=self.evidence_store.get_all_certificates(),
                elapsed_seconds=elapsed
            )

            if self.verbose:
                source_info = getattr(hypothesis, 'source', 'deterministic')
                conf_info = getattr(hypothesis, 'confidence', 1.0)
                print(f"      [Iteración {iteration}]")
                print(f"        1. PROPONER : {hypothesis.id} ({source_info}, conf={conf_info:.2f}) -> '{hypothesis.statement}'")
                print(f"           Invariante: {hypothesis.formal_invariant}")
                print(f"        2. EJECUTAR : {len(operations)} operaciones -> Éxito: {exec_res.success} ({exec_res.execution_time_ms:.2f}ms)")
                print(f"        3. VERIFICAR: {cert.verdict.value} por {cert.certified_by} -> Violaciones: {len(cert.violations)}")
                if cert.violations:
                    for v in cert.violations:
                        print(f"           [!] {v}")
                print(f"        4. ESTADO   : {stop_message} (Parar: {should_stop})")

            if should_stop:
                break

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
            session_id=self.working_memory.session_id,
            algorithm=self.target.value,
            iterations_count=iteration,
            total_hypotheses=len(self.hypothesis_tracker.get_all()),
            accepted_count=len(self.hypothesis_tracker.get_confirmed()),
            refuted_count=len(self.hypothesis_tracker.get_refuted()),
            findings=findings,
            summary=summary,
            detection_matrix=detection_matrix
        )

        self.logger.log_event(
            event_type="AUDIT_REPORT_EMITTED",
            session_id=self.working_memory.session_id,
            iteration=iteration,
            details={
                "verdict": final_verdict,
                "summary": summary,
                "findings_count": len(findings)
            }
        )

        return report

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

    async def run_async(self) -> AuditReport:
        """Async version of run() for use in enhanced runner."""
        # The actual implementation is now in run() which is async
        # This is kept for API compatibility
        return await self._run_async_impl()

    async def _run_async_impl(self) -> AuditReport:
        """Actual async implementation."""
        start_time = time.perf_counter()
        iteration = 0
        findings: List[AuditFinding] = []
        stop_reason = StopReason.MIN_ITERATIONS_NOT_MET
        stop_message = ""

        while True:
            iteration += 1
            self.working_memory.next_iteration()

            # 1. PROPONER (Generator - now Hybrid if enabled)
            if self.enable_hybrid and self.hybrid_generator and self.formal_spec:
                # Use hybrid generator (async)
                hypothesis_set = await self.hybrid_generator.generate_hypotheses(
                    target=self.target,
                    formal_spec=self.formal_spec,
                    code_snippet=self._get_code_snippet(),
                    iteration=iteration,
                    max_total_hypotheses=10,
                )
                # Use first hypothesis for this iteration (round-robin or priority)
                if hypothesis_set.hypotheses:
                    hypothesis = hypothesis_set.hypotheses[0]
                    # Store remaining for future iterations
                    self.working_memory.set_hypothesis_pool(hypothesis_set.hypotheses[1:])
                else:
                    # Fallback to deterministic
                    hypothesis = self.generator.generate_hypothesis(iteration=iteration)
            else:
                # Original deterministic path
                hypothesis = self.generator.generate_hypothesis(iteration=iteration)

            self.working_memory.set_active_hypothesis(hypothesis)
            self.hypothesis_tracker.register(hypothesis)

            self.logger.log_event(
                event_type="HYPOTHESIS_PROPOSED",
                session_id=self.working_memory.session_id,
                iteration=iteration,
                details={
                    "hypothesis_id": hypothesis.id,
                    "statement": hypothesis.statement,
                    "invariant": hypothesis.formal_invariant,
                    "source": hypothesis.source.value if hasattr(hypothesis, 'source') else "deterministic",
                    "confidence": getattr(hypothesis, 'confidence', 1.0),
                    "priority": getattr(hypothesis, 'priority', 3),
                }
            )

            # 2. EJECUTAR (Executor en Sandbox)
            instance = self.instance_factory()
            operations = self.generator.generate_test_operations(hypothesis)
            exec_output = self.executor.execute_test(
                target_instance=instance,
                operations=operations,
                run_differential=True,
                target_type=self.target.value
            )
            exec_res = exec_output["execution_result"]
            self.working_memory.record_execution(exec_res)

            self.logger.log_event(
                event_type="EXECUTION_COMPLETED",
                session_id=self.working_memory.session_id,
                iteration=iteration,
                details={
                    "operations_count": len(operations),
                    "execution_time_ms": exec_res.execution_time_ms,
                    "success": exec_res.success,
                    "error": exec_res.error
                }
            )

            # 3. VERIFICAR (Evaluator con Validadores Deterministas)
            cert: VerificationCertificate = self.evaluator.evaluate_state(
                target_instance=instance,
                target_type=self.target.value,
                hypothesis=hypothesis,
                is_mutant=self.is_mutant,
                mutant_id=self.mutant_id
            )

            self.logger.log_event(
                event_type="VERIFICATION_CERTIFIED",
                session_id=self.working_memory.session_id,
                iteration=iteration,
                details={
                    "verdict": cert.verdict.value,
                    "violations": cert.violations,
                    "certified_by": cert.certified_by
                }
            )

            # 4. CORREGIR / REFINAR
            if cert.verdict == Verdict.REFUTED:
                finding = AuditFinding(
                    mutant_id=self.mutant_id,
                    expected_behavior=hypothesis.statement,
                    observed_behavior=f"Violaciones detectadas: {'; '.join(cert.violations)}",
                    classification="VP" if self.is_mutant else "FP",
                    counterexample={"operations": operations, "violations": cert.violations}
                )
                findings.append(finding)

            # Evaluar criterios formales de parada
            elapsed = time.perf_counter() - start_time
            should_stop, stop_reason, stop_message = self.stopping_criteria.evaluate(
                current_iteration=iteration,
                counterexamples_count=len(self.evidence_store.get_all_counterexamples()),
                certificates=self.evidence_store.get_all_certificates(),
                elapsed_seconds=elapsed
            )

            if self.verbose:
                source_info = getattr(hypothesis, 'source', 'deterministic')
                conf_info = getattr(hypothesis, 'confidence', 1.0)
                print(f"      [Iteración {iteration}]")
                print(f"        1. PROPONER : {hypothesis.id} ({source_info}, conf={conf_info:.2f}) -> '{hypothesis.statement}'")
                print(f"           Invariante: {hypothesis.formal_invariant}")
                print(f"        2. EJECUTAR : {len(operations)} operaciones -> Éxito: {exec_res.success} ({exec_res.execution_time_ms:.2f}ms)")
                print(f"        3. VERIFICAR: {cert.verdict.value} por {cert.certified_by} -> Violaciones: {len(cert.violations)}")
                if cert.violations:
                    for v in cert.violations:
                        print(f"           [!] {v}")
                print(f"        4. ESTADO   : {stop_message} (Parar: {should_stop})")

            if should_stop:
                break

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
            session_id=self.working_memory.session_id,
            algorithm=self.target.value,
            iterations_count=iteration,
            total_hypotheses=len(self.hypothesis_tracker.get_all()),
            accepted_count=len(self.hypothesis_tracker.get_confirmed()),
            refuted_count=len(self.hypothesis_tracker.get_refuted()),
            findings=findings,
            summary=summary,
            detection_matrix=detection_matrix
        )

        self.logger.log_event(
            event_type="AUDIT_REPORT_EMITTED",
            session_id=self.working_memory.session_id,
            iteration=iteration,
            details={
                "verdict": final_verdict,
                "summary": summary,
                "findings_count": len(findings)
            }
        )

        return report

    async def run_async(self) -> AuditReport:
        """Async version of run() for use in enhanced runner."""
        return await self._run_async_impl()

    async def run_with_root_cause_analysis(self) -> "EnhancedAuditReport":
        """Run audit loop and then perform root cause analysis on findings.

        Returns EnhancedAuditReport with root cause analyses.
        """
        from agent.schemas.audit_report import EnhancedAuditReport, RootCauseAnalysis
        from agent.schemas.verification import VerificationCertificate

        # Run standard audit (sync - it handles async internally)
        base_report = self.run()

        # Collect certificates from evidence store
        certificates = self.evidence_store.get_all_certificates()

        # Perform root cause analysis if available and findings exist
        root_cause_analyses = []
        if ROOT_CAUSE_AVAILABLE and base_report.findings and self.formal_spec:
            try:
                analyzer = RootCauseAnalyzer(self.llm_config)
                # Convert findings to dict format expected by analyzer
                findings_dict = [
                    {
                        "mutant_id": f.mutant_id or f"finding_{i}",
                        "expected_behavior": f.expected_behavior,
                        "observed_behavior": f.observed_behavior,
                        "classification": f.classification,
                        "counterexample": f.counterexample or {},
                    }
                    for i, f in enumerate(base_report.findings)
                ]
                # Convert certificate dicts to VerificationCertificate objects
                from agent.schemas.verification import VerificationCertificate, Verdict
                certificate_objects = []
                for cert_dict in certificates:
                    certificate_objects.append(VerificationCertificate(
                        target_id=cert_dict.get("target_id", self.target.value),
                        verdict=Verdict(cert_dict.get("verdict", "REFUTED")),
                        violations=cert_dict.get("violations", []),
                        metrics=cert_dict.get("metrics", {}),
                        certified_by=cert_dict.get("certified_by", "UnknownValidator"),
                        timestamp=cert_dict.get("timestamp", "")
                    ))

                analyses = await analyzer.analyze_all(
                    findings=findings_dict,
                    formal_spec=self.formal_spec,
                    code_snippet=self._get_code_snippet(),
                    certificates=certificate_objects,
                )
                root_cause_analyses = analyses
            except Exception as e:
                self.logger.log_event(
                    event_type="ROOT_CAUSE_ANALYSIS_FAILED",
                    session_id=self.working_memory.session_id,
                    iteration=0,
                    details={"error": str(e)}
                )

        return EnhancedAuditReport(
            base_report=base_report,
            formal_spec=self.formal_spec,
            root_cause_analyses=root_cause_analyses,
        )