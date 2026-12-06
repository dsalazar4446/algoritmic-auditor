"""Localized host text must preserve technical identities and parameters."""
import pytest


def test_server_messages_localized_and_invalid_language_rejected():
    from agent.i18n import message
    assert message('phase.execution', 'es') == 'Ejecución'
    assert message('phase.execution', 'en') == 'Execution'
    assert '42' in message('case.seeded', 'en', seed=42)
    with pytest.raises(ValueError):
        message('phase.execution', 'fr')
    with pytest.raises(KeyError):
        message('unknown.code', 'en')
