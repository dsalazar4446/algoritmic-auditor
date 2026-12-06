import sys
from pathlib import Path
import pytest
from pydantic import ValidationError


@pytest.mark.asyncio
@pytest.mark.parametrize('options', [dict(output_language='fr'),dict(coverage_profile='invented'),dict(seed=-1),dict(seed=2**64),dict(seed=True)])
async def test_invalid_options_fail_before_factory_or_workers(options, monkeypatch):
    import audit_runner_enhanced as runner
    def forbidden(): pytest.fail('factory invoked for invalid options')
    with pytest.raises((ValueError, ValidationError)):
        await runner.run_enhanced_audit('HASH_TABLE', instance_factory=forbidden, enable_hybrid=False, **options)


@pytest.mark.asyncio
async def test_default_runner_uses_standard_and_effective_seed(monkeypatch, tmp_path):
    import audit_runner_enhanced as runner
    monkeypatch.chdir(tmp_path)
    report = await runner.run_enhanced_audit('HASH_TABLE', enable_hybrid=False, seed=42, output_language='en')
    assert report.coverage_plan.seed == 42
    assert report.coverage_result.status == 'complete'
    assert report.output_language == 'en'
    assert 'no global' in report.base_report.summary.lower() or 'does not guarantee' in report.base_report.summary.lower()


@pytest.mark.parametrize('branch', ['single','mutant','full'])
def test_cli_all_branches_forward_validated_options_and_model(monkeypatch, branch):
    import audit_runner_enhanced as runner
    captured = []
    async def receive(**kwargs): captured.append(kwargs)
    monkeypatch.setattr(runner, 'run_enhanced_audit', receive)
    monkeypatch.setattr(runner, 'run_full_enhanced_audit', receive)
    argv = ['audit', '--output-language','en','--coverage-profile','standard','--seed','42','--provider','omniroute','--model','selected-model']
    argv += ['--full'] if branch == 'full' else ['--target','HASH_TABLE'] + (['--mutant','M1'] if branch == 'mutant' else [])
    monkeypatch.setattr(sys, 'argv', argv)
    assert runner.main() == 0
    assert len(captured) == 1
    options = captured[0]
    assert (options['output_language'], options['coverage_profile'], options['seed']) == ('en','standard',42)
    config = options['llm_config']
    assert all(config.get_task_model_override(stage) == 'selected-model' for stage in ['problem_engine','hybrid_generator','root_cause','audit_report'])
    if branch == 'mutant': assert options['is_mutant'] and options['mutant_id'] == 'M1'


@pytest.mark.parametrize('seed', ['-1',str(2**64),'1.5'])
def test_cli_rejects_invalid_seed_before_config(monkeypatch, seed):
    import audit_runner_enhanced as runner
    monkeypatch.setattr(sys, 'argv', ['audit','--target','BST','--seed',seed])
    with pytest.raises(SystemExit) as exc: runner.main()
    assert exc.value.code == 2
