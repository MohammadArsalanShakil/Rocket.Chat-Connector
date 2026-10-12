"""Offline contract/security checks: no live workspace changes."""
import asyncio
import json
import sys
from pathlib import Path

import httpx
import pytest

from core import ConnectorError, RocketChat, identifier, page
import core
import server

SESSION = {'user_id': 'user1', 'auth_token': 'test-token-never-real'}


def client(handler, approved=True):
    return RocketChat(SESSION.copy(), transport=httpx.MockTransport(handler), approval=lambda *_: approved)


def test_declined_write_makes_no_network_request():
    calls = []
    rc = client(lambda r: calls.append(r), approved=False)
    result = rc.write('chat.sendMessage', {'message': {'rid': 'room1', 'msg': 'hello'}}, 'Send message')
    assert result['cancelled'] and calls == []


def test_approved_write_preserves_exact_text_and_auth_headers():
    calls = []
    body = {'message': {'rid': 'room1', 'msg': 'Hello\n$(anything) `literal` 😀'}}
    def handle(request):
        calls.append(request)
        assert request.url.host == 'chat.example.com'
        assert request.headers['X-Auth-Token'] == SESSION['auth_token']
        assert json.loads(request.content) == body
        return httpx.Response(200, json={'success': True})
    assert client(handle).write('chat.sendMessage', body, 'Send')['success']
    assert len(calls) == 1


def test_redirect_does_not_forward_credentials():
    calls = []
    def handle(request):
        calls.append(request)
        return httpx.Response(302, headers={'location': 'https://example.com/steal'})
    with pytest.raises(ConnectorError, match='Redirect refused'):
        client(handle).request('GET', 'me')
    assert len(calls) == 1


@pytest.mark.parametrize('status,message', [(401, 'expired'), (403, 'permission'), (429, 'rate limit'), (500, 'HTTP 500')])
def test_errors_do_not_echo_secrets(status, message):
    rc = client(lambda r: httpx.Response(status, text=SESSION['auth_token']))
    with pytest.raises(ConnectorError, match=message) as exc:
        rc.request('GET', 'me')
    assert SESSION['auth_token'] not in str(exc.value)


def test_response_credential_fields_are_removed():
    rc = client(lambda r: httpx.Response(200, json={
        'success': True, 'token': 'upload-secret', 'services': {'google': {'accessToken': 'google-secret'}},
        'files': [{'name': 'report', 'token': 'upload-secret'}],
        'message': {'msg': 'echo ' + SESSION['auth_token']},
    }))
    result = rc.request('GET', 'channels.files')
    assert 'token' not in result and 'services' not in result
    assert result['files'] == [{'name': 'report'}]
    assert result['message']['msg'] == 'echo [redacted]'


def test_cannot_edit_another_users_message():
    rc = client(lambda r: httpx.Response(200, json={'message': {'rid': 'room1', 'u': {'_id': 'other'}}}))
    with pytest.raises(ConnectorError, match='your own'):
        rc.own_message('room1', 'message1')


def test_cannot_edit_message_from_wrong_room():
    rc = client(lambda r: httpx.Response(200, json={'message': {'rid': 'room2', 'u': {'_id': 'user1'}}}))
    with pytest.raises(ConnectorError, match='this room'):
        rc.own_message('room1', 'message1')


@pytest.mark.parametrize('url', [
    'https://example.com/file-upload/x/a.txt', '//example.com/file-upload/x/a.txt',
    'http://chat.example.com/file-upload/x/a.txt', '/api/v1/users.list',
    '/file-upload/%2e%2e/private.txt', '/file-upload/x/%5csecret',
])
def test_external_and_traversal_downloads_refused(url):
    with pytest.raises(ConnectorError, match='Only Rocket.Chat'):
        client(lambda r: pytest.fail('Network must not be called')).download(url)


def test_download_is_bounded_and_approved(tmp_path, monkeypatch):
    monkeypatch.setattr(core, 'ROOT', tmp_path)
    rc = client(lambda r: httpx.Response(200, content=b'file-content'))
    result = rc.download('/file-upload/file1/report.txt')
    assert Path(result['path']).read_bytes() == b'file-content'
    assert Path(result['path']).parent == tmp_path / 'files' / 'Downloads'


def test_download_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(core, 'ROOT', tmp_path)
    monkeypatch.setattr(core, 'MAX_FILE_BYTES', 5)
    with pytest.raises(ConnectorError, match='25 MB'):
        client(lambda r: httpx.Response(200, content=b'too-large')).download('/file-upload/x/a.txt')
    assert not (tmp_path / 'files').exists()


def test_upload_cancel_sends_nothing(monkeypatch):
    monkeypatch.setattr(core, 'dialog', lambda *_: '')
    def handle(request):
        assert request.method == 'GET' and request.url.path == '/api/v1/rooms.info'
        return httpx.Response(200, json={'room': {'name': 'engineering'}})
    assert client(handle).upload('room1', '')['cancelled']


def test_upload_two_steps_use_approved_bytes(tmp_path, monkeypatch):
    path = tmp_path / 'hello.txt'
    path.write_bytes(b'original bytes')
    monkeypatch.setattr(core, 'dialog', lambda *_: str(path))
    calls = []
    def approval(action, payload):
        assert payload['bytes'] == 14
        path.write_bytes(b'changed after approval')
        return True
    def handle(request):
        if request.method == 'GET':
            return httpx.Response(200, json={'room': {'name': 'engineering'}})
        calls.append(request)
        if 'mediaConfirm' in request.url.path:
            assert json.loads(request.content) == {'msg': 'caption', 'tmid': 'thread1'}
            return httpx.Response(200, json={'success': True})
        assert b'original bytes' in request.content
        assert b'changed after approval' not in request.content
        return httpx.Response(200, json={'file': {'_id': 'file1'}, 'success': True})
    rc = RocketChat(SESSION.copy(), transport=httpx.MockTransport(handle), approval=approval)
    assert rc.upload('room1', 'caption', 'thread1')['success']
    assert [r.url.path for r in calls] == ['/api/v1/rooms.media/room1', '/api/v1/rooms.mediaConfirm/room1/file1']


def test_pagination_and_identifiers():
    with pytest.raises(ConnectorError):
        page(101, 0)
    with pytest.raises(ConnectorError):
        page(10, -1)
    with pytest.raises(ConnectorError):
        identifier('../outside')


def test_room_info_and_threads_routes(monkeypatch):
    requests = []
    def handle(request):
        requests.append(request)
        return httpx.Response(200, json={'success': True})
    monkeypatch.setattr(server, 'rc', client(handle))
    server.room_info('room1', 'direct')
    server.list_threads('room1')
    assert requests[0].url.path == '/api/v1/rooms.info'
    assert 'type' not in requests[1].url.params


def test_tool_schemas_and_write_annotations():
    tools = asyncio.run(server.mcp.list_tools())
    by_name = {tool.name: tool for tool in tools}
    assert len(tools) >= 24
    assert by_name['send_message'].annotations.readOnlyHint is False
    assert by_name['read_messages'].annotations.readOnlyHint is True
    assert 'auth_token' not in json.dumps([t.inputSchema for t in tools])
    assert 'manual' not in by_name and 'connect_account' not in by_name
