"""Advisory prose from a closed, bounded server evidence manifest."""
from agent.llm.consumer import ProviderConsumer, owned_operation
from agent.llm.config import get_config
from agent.llm.providers import create_provider
from agent.llm.prompts import build_system_prompt
from agent.llm.safety import check_context, SafetyViolation
from agent.schemas.audit_narrative import AuditNarrative, EvidenceManifest


def manifest_prompt(manifest: EvidenceManifest) -> str:
    return check_context({'untrusted_data': {'manifest': manifest.model_dump(mode='json')}})


def build_manifest(snapshot, plan, result) -> EvidenceManifest:
    ids = ['run:' + snapshot.run_id]
    steps = []
    phase_counts = {}
    for step in snapshot.steps:
        if step.kind == 'deterministic' and step.status == 'completed':
            key = step.phase.value
            phase_counts[key] = phase_counts.get(key, 0) + 1
            continue
        ids.append(step.step_id)
        steps.append({'id': step.step_id, 'phase': step.phase, 'status': step.status,
                      'reason_code': step.reason_code})
    summary = {'run_id': snapshot.run_id, 'output_language': snapshot.output_language,
        'process_status': snapshot.status, 'coverage': result.model_dump(mode='json'),
        'catalog_version': plan.catalog_version if plan else None,
        'implementation_id': plan.implementation_id if plan else None,
        'seed': plan.seed if plan else snapshot.options.seed, 'config': plan.config if plan else {},
        'scope': ('Deterministic catalog only; AI proposals are not executed or certified; no global correctness guarantee.' if plan else
                  'Legacy deterministic checks only; no standard coverage established; AI proposals are not executed or certified; no global correctness guarantee.'),
        'steps': steps, 'completed_deterministic_steps_by_phase': phase_counts,
        'omissions': 'Full operations, observations and passing certificates remain in the canonical server report, not this synthesis input.',
        'warnings': snapshot.warnings}
    report = snapshot.report
    if report is not None:
        findings = [{'finding_id': f.finding_id, 'case_id': f.case_id,
            'checker_id': f.checker_id, 'violation_type': f.violation_type,
            'operation_index': f.operation_index, 'expected_behavior': f.expected_behavior,
            'observed_behavior': f.observed_behavior, 'replay': f.replay.model_dump(mode='json') if f.replay else None}
            for f in report.base_report.findings]
        for finding in report.base_report.findings:
            if finding.finding_id: ids.append(finding.finding_id)
        summary['findings'] = findings
        summary['ai_proposals'] = [{'id': p.id, 'statement': p.statement, 'executed': False, 'certified': False} for p in report.base_report.ai_proposals]
        ids.extend(p.id for p in report.base_report.ai_proposals)
        # References resolve in the report but full operations/observations are omitted.
        summary['cases'] = [{'id': c.definition.case_id, 'family_id': c.definition.family_id,
            'status': c.status, 'reason_code': c.reason_code, 'first_failed_index': c.first_failed_index,
            'checks': len(c.checks)} for c in report.cases]
        ids.extend(c.definition.case_id for c in report.cases)
        ids.extend(check.certificate_id for c in report.cases for check in c.checks if not check.passed and check.certificate_id)
        summary['counts'] = {'accepted': report.base_report.accepted_count, 'refuted': report.base_report.refuted_count,
                             'findings': len(report.base_report.findings)}
    manifest = EvidenceManifest(evidence_ids=list(dict.fromkeys(ids)), summary=summary)
    manifest_prompt(manifest)  # fail before inference; never truncate or synthesize twice
    return manifest


def validate_references(narrative: AuditNarrative, manifest: EvidenceManifest) -> AuditNarrative:
    allowed = set(manifest.evidence_ids)
    if any(reference not in allowed for item in narrative.observations + narrative.recommendations for reference in item.evidence_ids):
        raise SafetyViolation('unknown_evidence_reference', status_code=400)
    return narrative


class AuditReportWriter(ProviderConsumer):
    def __init__(self, config=None, *, provider=None, output_language='es'):
        self.config = config or get_config()
        self._set_provider(provider, output_language, create_provider)

    @owned_operation
    async def write(self, manifest: EvidenceManifest) -> AuditNarrative:
        prompt = manifest_prompt(manifest)
        narrative = await self._provider.generate_structured(prompt=prompt, schema=AuditNarrative,
            system_prompt=build_system_prompt('audit_report', self.output_language),
            model=self.config.get_task_model_override('audit_report'), temperature=self.config.temperature)
        return validate_references(narrative, manifest)
