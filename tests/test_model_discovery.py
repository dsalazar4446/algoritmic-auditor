"""The catalog API must report the upstream state, never invented models."""
import httpx
import pytest
from fastapi.testclient import TestClient

from agent.llm.providers import OmniRouteProvider, OllamaProvider
from gui.main import app


@pytest.fixture
def upstream(monkeypatch, tmp_path):
    monkeypatch.setattr('agent.llm.config.ENV_FILE', tmp_path / 'missing')
    for name in ('OMNIROUTE_BASE_URL', 'OMNIROUTE_API_KEY', 'OMNIROUTE_MODEL',
                 'OLLAMA_BASE_URL', 'DEFAULT_LLM_MODEL'):
        monkeypatch.delenv(name, raising=False)
    clients = []
    responses = {'omniroute': (200, {'data': [{'id': 'local-combo'}]}),
                 'ollama': (200, {'models': [{'name': 'local-coder'}]})}

    async def get_client(self):
        name = 'omniroute' if isinstance(self, OmniRouteProvider) else 'ollama'
        status, body = responses[name]
        client = httpx.AsyncClient(base_url='http://upstream.test', transport=httpx.MockTransport(
            lambda request: httpx.Response(status, json=body)))
        self._client = client
        clients.append(client)
        return client

    monkeypatch.setattr(OmniRouteProvider, '_get_client', get_client)
    monkeypatch.setattr(OllamaProvider, '_get_client', get_client)
    return responses, clients


def test_catalog_reports_real_models_and_closes_clients(upstream, monkeypatch):
    monkeypatch.setenv('OMNIROUTE_MODEL', 'local-combo')
    response = TestClient(app).get('/api/models')
    assert response.status_code == 200
    data = response.json()
    assert data['omniroute'] == ['local-combo']
    assert data['ollama'] == ['local-coder']
    assert data['status']['omniroute']['available'] is True
    assert data['defaults']['omniroute'] == 'local-combo'
    assert len(upstream[1]) == 2
    assert all(client.is_closed for client in upstream[1])


def test_failed_provider_is_not_a_successful_static_catalog(upstream, monkeypatch):
    monkeypatch.setenv('OMNIROUTE_API_KEY', 'private-test-key')
    upstream[0]['omniroute'] = (401, {'error': 'private-test-key upstream detail'})
    response = TestClient(app).get('/api/models?provider=omniroute')
    assert response.status_code == 200
    data = response.json()
    assert data['omniroute'] == []
    assert data['status']['omniroute']['available'] is False
    assert 'private-test-key' not in response.text
    assert len(upstream[1]) == 1, 'Only the selected upstream should be queried'
    assert upstream[1][0].is_closed


def test_invalid_provider_is_rejected_without_upstream_calls(upstream):
    assert TestClient(app).get('/api/models?provider=unknown').status_code == 422
    assert upstream[1] == []
