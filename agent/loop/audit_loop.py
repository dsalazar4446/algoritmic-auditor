"""
Orquestador del Bucle de Auditoría Algorítmica (Audit Loop).
Ejecuta el ciclo formal: Proponer -> Ejecutar -> Verificar -> Corregir/Refinar.
Garantiza al menos 2 iteraciones documentadas y emite un AuditReport formal con matriz de detección.
"""
import time
from typing import Any, Callable, Dict, Optional, List
from agent.context.context_builder import ContextBuilder
from agent.schemas.hypothesis import AlgorithmTarget, AuditHypothesis
from agent.schemas.verification import VerificationCertificate, Verdict
from agent.schemas.audit_report import AuditReport, AuditFinding, DetectionMatrix
from agent.generator import Generator
from agent.executor import Executor
from agent.evaluator import Evaluator
from agent.memory.working_memory import WorkingMemory
from agent.memory.hypothesis_tracker import HypothesisTracker
from agent.memory.audit_evidence_store import AuditEvidenceStore
from agent.loop.stopping_criteria import StoppingCriteria, StopReason
from agent.logger import AuditLogger


class AuditLoop:
    """Orquesta el ciclo GEE para auditar una implementación o mutante."""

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
        verbose: bool = False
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

        self.generator = Generator(self.context_builder)
        self.executor = Executor()
        self.evaluator = Evaluator(
            working_memory=self.working_memory,
            hypothesis_tracker=self.hypothesis_tracker,
            evidence_store=self.evidence_store
        )

    def run(self) -> AuditReport:
        """
        Ejecuta el bucle completo de auditoría y retorna el dictamen estructurado.
        """
        start_time = time.perf_counter()
        iteration = 0
        findings: List[AuditFinding] = []
        stop_reason = StopReason.MIN_ITERATIONS_NOT_MET
        stop_message = ""

        while True:
            iteration += 1
            self.working_memory.next_iteration()

            # 1. PROPONER (Generator)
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
                    "invariant": hypothesis.formal_invariant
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
                print(f"      [Iteración {iteration}]")
                print(f"        1. PROPONER : {hypothesis.id} -> '{hypothesis.statement}'")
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
