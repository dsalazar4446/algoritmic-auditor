"""Configuration precedence and per-provider model defaults."""
import pytest
from agent.llm.config import LLMConfig, ProviderType


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch, tmp_path):
    monkeypatch.setattr('agent.llm.config.ENV_FILE', tmp_path / '.env', raising=False)
    for name in ('OMNIROUTE_BASE_URL', 'OMNIROUTE_API_KEY', 'OMNIROUTE_MODEL',
                 'DEFAULT_LLM_MODEL', 'OLLAMA_BASE_URL'):
        monkeypatch.delenv(name, raising=False)


def test_dotenv_process_and_explicit_precedence(monkeypatch, tmp_path):
    path = tmp_path / '.env'
    path.write_text('OMNIROUTE_MODEL="file-combo"\nOMNIROUTE_API_KEY="private-test"\n')
    assert LLMConfig().omniroute_model == 'file-combo'
    monkeypatch.setenv('OMNIROUTE_MODEL', 'process-combo')
    assert LLMConfig().omniroute_model == 'process-combo'
    config = LLMConfig(omniroute_model='explicit')
    assert config.omniroute_model == 'explicit'
    assert config.omniroute_api_key.get_secret_value() == 'private-test'
    assert 'private-test' not in repr(config)
    assert 'omniroute_api_key' not in config.model_dump()
    assert 'private-test' not in config.model_dump_json()


def test_task_override_is_distinct_from_provider_default():
    config = LLMConfig(provider=ProviderType.AUTO, default_model='ollama-model',
                       omniroute_model='combo', root_cause_model='root-override')
    assert config.get_task_model_override('problem_engine') is None
    assert config.get_task_model_override('root_cause') == 'root-override'
    assert config.get_model_for_task('unknown') == 'ollama-model'


@pytest.mark.asyncio
@pytest.mark.parametrize('stage', ['problem_engine', 'hybrid_generator', 'root_cause'])
@pytest.mark.parametrize('override', [None, 'manual-combo'])
async def test_stages_resolve_omniroute_model_at_provider(monkeypatch, stage, override):
    """Task defaults must not replace the gateway model with an Ollama ID."""
    import json
    import httpx
    from agent.llm.providers import OmniRouteProvider
    from agent.llm.problem_engine import ProblemStatementEngine
    from agent.llm.hybrid_generator import LLMHypothesisAugmenter
    from agent.llm.root_cause_analyzer import RootCauseAnalyzer
    from agent.schemas.formal_spec import FormalSpec
    from agent.schemas.audit_report import AuditFinding

    requests = []
    spec = FormalSpec(algorithm_type='HASH_TABLE', problem_statement='Check hash table')
    outputs = {
        'problem_engine': spec.model_dump(mode='json'),
        'hybrid_generator': {'hypotheses': [{
            'statement': 'Check key retrieval', 'formal_invariant': 'get(k) == v',
            'test_strategy': 'Insert a key and retrieve it',
            'hypothesis_type': 'SEMANTIC_INVARIANT', 'priority': 5, 'confidence': 0.8,
        }]},
        'root_cause': {
            'finding_id': 'test', 'root_cause': 'Missing key',
            'violated_invariant': 'key retrieval', 'counterexample_explanation': 'Key absent',
            'suggested_fix': 'Preserve keys', 'fix_confidence': 0.8,
            'prevention_advice': 'Test key retrieval after deletion',
        },
    }

    def respond(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json={'choices': [{'message': {
            'content': json.dumps(outputs[stage])}}]})

    config = LLMConfig(provider=ProviderType.OMNIROUTE, enable_fallback=False,
        default_model='ollama-only', omniroute_model='gateway-combo',
        **{stage + '_model': override})
    provider = OmniRouteProvider(config, transport=httpx.MockTransport(respond))
    module = {'problem_engine': 'problem_engine', 'hybrid_generator': 'hybrid_generator',
              'root_cause': 'root_cause_analyzer'}[stage]
    monkeypatch.setattr('agent.llm.' + module + '.create_provider', lambda *args: provider)
    try:
        if stage == 'problem_engine':
            await ProblemStatementEngine(config).extract(problem_statement='Check hash table')
        elif stage == 'hybrid_generator':
            await LLMHypothesisAugmenter(config).generate(spec, '')
        else:
            finding = AuditFinding(mutant_id='test', expected_behavior='Key exists',
                observed_behavior='Key absent', classification='VP', counterexample={})
            await RootCauseAnalyzer(config).analyze(finding, spec, '', [])
        assert requests[0]['model'] == (override or 'gateway-combo')
    finally:
        await provider.close()


def test_gui_model_blank_and_explicit():
    from gui.services.audit_service import llm_config
    config = llm_config('omniroute', '')
    assert config.get_task_model_override('problem_engine') is None
    assert llm_config('omniroute', 'custom').get_task_model_override('root_cause') == 'custom'
