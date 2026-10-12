import json
import sys
import pytest
import config
import core
from configure_claude import merge_settings


@pytest.mark.parametrize('url', ['http://chat.example.com', 'https://user:secret@chat.example.com',
                                  'https://chat.example.com/api', 'https://chat.example.com?token=x',
                                  'https://chat.example.com#fragment', 'https://chat.example.com:bad'])
def test_invalid_workspace_urls(url):
    with pytest.raises(ValueError):
        config.normalize_url(url)


def test_url_normalization():
    assert config.normalize_url('https://CHAT.EXAMPLE.COM:443/') == 'https://chat.example.com'


def test_credentials_are_isolated_between_workspaces(monkeypatch, tmp_path):
    monkeypatch.setattr(config, 'ROOT', tmp_path)
    monkeypatch.setenv('ROCKET_CHAT_URL', 'https://one.example.com')
    _, first = config.load_settings()
    monkeypatch.setenv('ROCKET_CHAT_URL', 'https://two.example.com')
    _, second = config.load_settings()
    assert first != second


def test_env_workspace_cannot_reuse_legacy_vault(monkeypatch, tmp_path):
    monkeypatch.setattr(config, 'ROOT', tmp_path)
    (tmp_path / 'config.local.json').write_text(json.dumps({
        'workspace_url': 'https://one.example.com', 'credential_service': 'legacy-test-service'
    }))
    monkeypatch.setenv('ROCKET_CHAT_URL', 'https://two.example.com')
    assert config.load_settings()[1] != 'legacy-test-service'


def test_claude_merge_preserves_other_entries_and_backs_up(tmp_path):
    settings = tmp_path / 'settings.json'
    previous = {'mcpServers': {'other': {'command': 'other-server'}}, 'theme': 'dark'}
    settings.write_text(json.dumps(previous))
    entry = {'command': sys.executable, 'args': ['somewhere/server.py']}
    merge_settings(settings, 'rocket-chat', entry)
    result = json.loads(settings.read_text())
    assert result['mcpServers']['other'] == previous['mcpServers']['other']
    assert result['theme'] == 'dark'
    assert result['mcpServers']['rocket-chat'] == entry
    assert json.loads(next(tmp_path.glob('settings.json.backup-*')).read_text()) == previous


def test_claude_relocation_requires_explicit_flag(tmp_path):
    settings = tmp_path / 'settings.json'
    settings.write_text(json.dumps({'mcpServers': {'rocket-chat': {'command': 'old'}}}))
    with pytest.raises(ValueError):
        merge_settings(settings, 'rocket-chat', {'command': 'new'})
    merge_settings(settings, 'rocket-chat', {'command': 'new'}, relocate=True)
    assert json.loads(settings.read_text())['mcpServers']['rocket-chat']['command'] == 'new'
