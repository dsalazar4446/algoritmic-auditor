"""Run-scoped coordination; only ephemeral Goldfish workers may call an LLM."""
import asyncio
import secrets
import uuid
from datetime import datetime, timezone
from agent.agents.goldfish import GoldfishTask, GoldfishWorker
from agent.coverage.adapters import resolve_adapter
from agent.coverage.catalog import build_plan
from agent.events.schema import EventType, PhaseType, create_run_scoped_event
from agent.i18n import message
from agent.llm.providers import create_provider
from agent.llm.problem_engine import ProblemStatementEngine
from agent.llm.hybrid_generator import LLMHypothesisAugmenter
from agent.llm.root_cause_analyzer import RootCauseAnalyzer
from agent.llm.audit_report_writer import AuditReportWriter, build_manifest
from agent.llm.safety import validate_inputs, check_text, CODE_BYTES
from agent.loop.audit_loop import AuditLoop
from agent.schemas.run_types import AuditRunOptions, AuditStepRecord
from agent.schemas.formal_spec import get_default_spec, validate_spec_consistency
from agent.schemas.audit_report import EnhancedAuditReport
from agent.schemas.audit_narrative import NarrativeResult
from agent.schemas.coverage import CoverageResult
from agent.schemas.hypothesis import AlgorithmTarget, HypothesisStatus


class ElephantOrchestrator:
    def __init__(self, target, instance_factory, *, options: AuditRunOptions,
                 llm_config, registry, session_id, run_id, problem_statement=None,
                 code_path=None, code_snippet=None, enable_hybrid=True,
                 is_mutant=False, mutant_id=None):
        self.target = AlgorithmTarget(target)
        validate_inputs(problem_statement)
        check_text(code_snippet or '', CODE_BYTES, 'code_limit')
        self.options = AuditRunOptions.model_validate(options.model_dump())
        if self.options.seed is None:
            self.options = self.options.model_copy(update={'seed': secrets.randbits(64)})
        self.config = llm_config.model_copy(deep=True, update={'enable_fallback': False})
        self.registry, self.session_id, self.run_id = registry, session_id, run_id
        self.parent_id = 'elephant-' + run_id
        retained = registry.get(run_id)
        if retained is None:
            registry.reserve(run_id, session_id, self.options)
        elif retained.session_id != session_id or retained.options != self.options or retained.status != 'pending':
            raise ValueError('Invalid reserved run')
        self.instance_factory = instance_factory
        self.problem_statement, self.code_path = problem_statement, code_path
        self.code_snippet = code_snippet or ''
        self.enable_hybrid, self.is_mutant, self.mutant_id = enable_hybrid, is_mutant, mutant_id
        self.formal_spec = None
        self.coverage_plan = None
        self.proposals, self.cases, self.analyses, self.warnings = [], [], [], []
        self._refined = False
        self._used = False
        self._sequence = 0

    def _event(self, kind, phase, **details):
        return create_run_scoped_event(kind, self.session_id, self.run_id,
            self.parent_id, self.run_id, phase, details=details)

    async def _host_step(self, phase, *, code='status.completed', status='completed',
                         accepted_output=None, evidence_ids=None, reason=None, kind=None):
        self._sequence += 1
        step = AuditStepRecord(step_id=f'step-{self.run_id}-{self._sequence}',
            run_id=self.run_id, sequence=self._sequence, phase=phase,
            agent_id=self.parent_id, parent_id=self.run_id, kind='deterministic',
            status=status, message_code=code, message=message(code, self.options.output_language),
            accepted_output=accepted_output, evidence_ids=evidence_ids or [], reason_code=reason,
            finished_at=datetime.now(timezone.utc))
        await self.registry.publish_step(step, self._event(kind or EventType.PHASE_TRANSITION, phase))
        return step

    async def _delegate(self, kind, phase, operation, *, summary=None, validate=lambda value: value):
        identifier = uuid.uuid4().hex
        task = GoldfishTask(task_id='task-'+identifier, worker_id='goldfish-'+identifier,
            run_id=self.run_id, session_id=self.session_id, parent_id=self.parent_id,
            task_kind=kind, phase=phase, output_language=self.options.output_language,
            input_summary=summary or {'target': self.target.value})
        worker = GoldfishWorker(task, self.config, self.registry, lambda: create_provider(config=self.config))
        try:
            return await worker.run(operation, validate)
        finally:
            self._sequence += 1

    async def _generate(self, kind, coverage=None):
        async def operation(provider):
            return await LLMHypothesisAugmenter(self.config, provider=provider,
                output_language=self.options.output_language).generate(
                    self.formal_spec, self.code_snippet, coverage_summary=coverage)
        def accept(proposals):
            accepted = []
            for proposal in proposals:
                key = (proposal.statement.strip(), proposal.formal_invariant.strip())
                if any((p.statement.strip(), p.formal_invariant.strip()) == key for p in self.proposals):
                    continue
                proposal.id = f'proposal-{self.run_id}-{len(self.proposals)+1}'
                proposal.status = HypothesisStatus.INCONCLUSIVE
                # A model string can only name an already-fixed server family, never an operation.
                families = {f.family_id for f in self.coverage_plan.families} if self.coverage_plan else set()
                mapped = proposal.test_strategy if proposal.test_strategy in families else None
                proposal.metadata = {'llm_generated': True, 'executed': False, 'certified': False,
                                     'family_id': mapped, 'mapping': 'mapped' if mapped else 'unmapped'}
                self.proposals.append(proposal)
                accepted.append(proposal)
            return accepted
        proposals = await self._delegate(kind, PhaseType.GENERATION, operation, validate=accept)
        for proposal in proposals:
            await self.registry.bus.publish(self._event(EventType.HYPOTHESIS_PROPOSED,
                PhaseType.GENERATION, hypothesis_id=proposal.id, statement=proposal.statement,
                source='llm', executed=False, status='INCONCLUSIVE'))
        self.registry.set_partial(self.run_id, 'ai_proposals', [p.model_dump(mode='json') for p in self.proposals])

    async def record_case(self, record):
        self.cases.append(record)
        step = await self._host_step(PhaseType.EXECUTION,
            code='case.replay' if record.definition.case_id.endswith('.replay') else 'case.directed' if record.definition.kind == 'directed' else 'status.completed',
            accepted_output={'case_id': record.definition.case_id, 'status': record.status,
                             'operations': len(record.observations)},
            evidence_ids=[record.definition.case_id], reason=record.reason_code,
            kind=EventType.EXECUTION_COMPLETED)
        record.step_ids.append(step.step_id)
        verification = await self._host_step(PhaseType.VERIFICATION,
            accepted_output={'case_id': record.definition.case_id, 'checks': len(record.checks),
                'failed_checks': sum(not check.passed for check in record.checks)},
            evidence_ids=[check.certificate_id for check in record.checks if check.certificate_id],
            kind=EventType.VERIFICATION_CERTIFIED)
        record.step_ids.append(verification.step_id)
        self.registry.append_partial(self.run_id, 'cases', record.model_dump(mode='json'))

    async def refine_if_needed(self, coverage):
        if not self.enable_hybrid or self._refined:
            return
        self._refined = True
        if coverage.outcome == 'violation_found' or coverage.active_seconds >= self.coverage_plan.active_budget_seconds:
            return
        remaining = [f.family_id for f in coverage.families if f.unique_sequences < self.coverage_plan.unique_quota]
        if not remaining:
            return
        try:
            await self._generate('generation_refinement', {'remaining_family_ids': remaining,
                'active_seconds': coverage.active_seconds, 'unique_quota': self.coverage_plan.unique_quota})
        except Exception:
            self.warnings.append('refinement_unavailable')

    async def _analyze_findings(self, findings, certificates):
        from agent.schemas.verification import VerificationCertificate
        certificates = [VerificationCertificate.model_validate(c) for c in certificates]
        for finding in findings[:20]:
            async def operation(provider):
                return await RootCauseAnalyzer(self.config, provider=provider,
                    output_language=self.options.output_language).analyze(finding,
                        self.formal_spec, self.code_snippet, certificates,
                        expected_finding_id=finding.finding_id)
            try:
                analysis = await self._delegate('root_cause', PhaseType.ROOT_CAUSE,
                    operation, summary={'finding_id': finding.finding_id})
                self.analyses.append(analysis)
                self.registry.set_partial(self.run_id, 'root_cause_analyses', [a.model_dump(mode='json') for a in self.analyses])
            except Exception:
                self.warnings.append('root_cause_unavailable')
        if len(findings) > 20:
            self.warnings.append('root_cause_cap_reached')

    async def _narrative(self, report):
        result = NarrativeResult(status='unavailable', output_language=self.options.output_language,
            requested_provider=self.config.provider.value,
            requested_model=self.config.get_task_model_override('audit_report'))
        async def operation(provider):
            manifest = build_manifest(self.registry.get(self.run_id), self.coverage_plan, report.coverage_result)
            return await AuditReportWriter(self.config, provider=provider,
                output_language=self.options.output_language).write(manifest)
        try:
            result.narrative = await self._delegate('audit_report', PhaseType.EVIDENCE, operation)
            result.status = 'available'
        except Exception:
            result.reason_code = 'narrative_unavailable'
        return result

    async def run(self):
        if self._used:
            raise RuntimeError('Elephant is single-use')
        self._used = True
        try:
            if self.problem_statement and self.enable_hybrid:
                async def extract(provider):
                    return await ProblemStatementEngine(self.config, provider=provider,
                        output_language=self.options.output_language).extract(
                            self.problem_statement, self.code_path, expected_target=self.target)
                self.formal_spec = await self._delegate('specification', PhaseType.SPECIFICATION, extract)
            else:
                self.formal_spec = get_default_spec(self.target).model_copy(deep=True)
                self.formal_spec.problem_statement = message('reason.default_spec', self.options.output_language)
                # Server defaults describe the catalog, not unsupported balancing requirements.
                self.formal_spec.invariants = []
                self.formal_spec.constraints = []
                self.formal_spec.edge_cases = []
                await self._host_step(PhaseType.SPECIFICATION, code='reason.default_spec',
                    accepted_output=self.formal_spec.model_dump(mode='json'))
            validate_spec_consistency(self.formal_spec, self.target)
            self.registry.set_partial(self.run_id, 'formal_spec', self.formal_spec.model_dump(mode='json'))
            if self.options.coverage_profile == 'standard':
                self.coverage_plan = build_plan(self.target, resolve_adapter(self.target, self.instance_factory), self.options)
                self.registry.set_partial(self.run_id, 'coverage_plan', self.coverage_plan.model_dump(mode='json'))
            if self.enable_hybrid:
                await self._generate('generation_initial')
            else:
                await self._host_step(PhaseType.GENERATION, code='reason.classic', status='skipped')
            loop = AuditLoop(self.target, self.instance_factory, is_mutant=self.is_mutant,
                mutant_id=self.mutant_id, formal_spec=self.formal_spec, llm_config=self.config,
                code_snippet=self.code_snippet, enable_hybrid=False, session_id=self.session_id,
                run_id=self.run_id, coverage_profile=self.options.coverage_profile,
                coverage_plan=self.coverage_plan, run_context=self)
            base = await loop.run_async()
            base.ai_proposals = self.proposals
            base.ai_generation_succeeded = self.enable_hybrid
            if self.options.coverage_profile == 'legacy':
                base.summary = message('result.violation_found' if base.findings else 'result.inconclusive', self.options.output_language)
                base.verification_scope = message('scope.legacy', self.options.output_language)
                for i, finding in enumerate(base.findings):
                    finding.finding_id = f'finding-{self.run_id}-{i+1}'
            
            # Persist findings and coverage evidence immediately
            report_init = EnhancedAuditReport(run_id=self.run_id, output_language=self.options.output_language,
                base_report=base, formal_spec=self.formal_spec, coverage_plan=self.coverage_plan,
                coverage_result=getattr(loop, 'coverage_result', CoverageResult(reason_code='legacy')),
                cases=self.cases, reproductions=getattr(loop, 'coverage_result', CoverageResult()).reproductions,
                root_cause_analyses=self.analyses, warnings=self.warnings,
                narrative=NarrativeResult(output_language=self.options.output_language))
            self.registry.set_report(self.run_id, report_init)

            if self.enable_hybrid and base.findings:
                await self._analyze_findings(base.findings, loop.evidence_store.get_all_certificates())
            else:
                await self._host_step(PhaseType.ROOT_CAUSE, code='reason.classic' if not self.enable_hybrid else 'reason.no_findings', status='skipped')
            
            # Re-persist with root cause analyses if hybrid
            if self.enable_hybrid:
                report = EnhancedAuditReport(run_id=self.run_id, output_language=self.options.output_language,
                    base_report=base, formal_spec=self.formal_spec, coverage_plan=self.coverage_plan,
                    coverage_result=getattr(loop, 'coverage_result', CoverageResult(reason_code='legacy')),
                    cases=self.cases, reproductions=getattr(loop, 'coverage_result', CoverageResult()).reproductions,
                    root_cause_analyses=self.analyses, warnings=self.warnings,
                    narrative=NarrativeResult(output_language=self.options.output_language))
                self.registry.set_report(self.run_id, report)
                report.narrative = await self._narrative(report)
            else:
                report = report_init
                await self._host_step(PhaseType.EVIDENCE, code='reason.classic', status='skipped')
            
            snapshot = self.registry.get(self.run_id)
            report.steps, report.workers = snapshot.steps, snapshot.workers
            self.registry.set_report(self.run_id, report)
            await self.registry.bus.publish(self._event(EventType.AUDIT_REPORT_EMITTED,
                PhaseType.EVIDENCE, report_run_id=self.run_id, summary=base.summary))
            self.registry.finish(self.run_id, 'completed', None)
            return report
        except asyncio.CancelledError:
            self.registry.finish(self.run_id, 'cancelled', 'cancelled')
            raise
        except Exception:
            self.registry.finish(self.run_id, 'failed', 'required_stage_failed')
            raise
