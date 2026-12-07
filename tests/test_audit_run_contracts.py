"""Host-owned run contracts: invalid options cannot start work."""
import pytest
from pydantic import ValidationError


def test_options_reject_invalid_seed_and_language():
    from agent.schemas.audit_run import AuditRunOptions
    for seed in (-1, 2**64, True, 1.5, '12'):
        with pytest.raises(ValidationError):
            AuditRunOptions(seed=seed)
    for language in ('fr', '', None):
        with pytest.raises(ValidationError):
            AuditRunOptions(output_language=language)
    for seed in (0, 2**64 - 1):
        options = AuditRunOptions(seed=seed)
        with pytest.raises(ValidationError):
            options.seed = 12
        assert options.seed == seed


def test_partial_zero_findings_is_not_acceptance():
    from agent.schemas.audit_run import AuditRunSnapshot, AuditRunOptions
    from agent.schemas.coverage import CoverageResult
    from agent.i18n import message
    snapshot = AuditRunSnapshot(run_id='r', session_id='s', options=AuditRunOptions(), status='completed')
    coverage = CoverageResult(status='partial', outcome='inconclusive', reason_code='budget_exhausted')
    assert snapshot.report is None
    assert coverage.outcome == 'inconclusive'
    assert 'ACEPTADO' not in message('result.inconclusive', 'es')
    with pytest.raises(ValidationError):
        CoverageResult(status='partial', outcome='no_violation_observed')
    assert AuditRunSnapshot.model_validate_json(snapshot.model_dump_json()) == snapshot


def test_narrative_rejects_authority_and_unbounded_references():
    from agent.schemas.audit_narrative import AuditNarrative
    payload = dict(executive_summary='a', methodology='b', observations=[], recommendations=[], limitations=[])
    for field in ('verdict', 'counts', 'certificate'):
        with pytest.raises(ValidationError):
            AuditNarrative(**payload, **{field: 'fake'})
    for refs in ([], ['x'] * 101):
        with pytest.raises(ValidationError):
            AuditNarrative(**{**payload, 'observations': [{'text': 'a', 'evidence_ids': refs}]})
    AuditNarrative(**{**payload, 'executive_summary': 'é' * 4096})
    with pytest.raises(ValidationError):
        AuditNarrative(**{**payload, 'executive_summary': 'é' * 4096 + 'x'})
    with pytest.raises(ValidationError):
        AuditNarrative(**{**payload, 'limitations': ['a'] * 51})
