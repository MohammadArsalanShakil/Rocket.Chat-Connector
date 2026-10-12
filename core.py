"""Rocket.Chat client. Credentials never leave this module in tool responses."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

import httpx
import keyring
from config import ROOT, BASE_URL, SERVICE

MAX_FILE_BYTES = 25 * 1024 * 1024
_dialog_lock = threading.Lock()


class ConnectorError(RuntimeError):
    pass


def credential_backend():
    """Accept only OS-backed vaults, never a plaintext or unknown fallback."""
    if os.name == 'nt':
        from keyring.backends.Windows import WinVaultKeyring
        return WinVaultKeyring()
    elif sys.platform == 'darwin':
        from keyring.backends.macOS import Keyring
        return Keyring()
    else:
        backend = keyring.get_keyring()
        if type(backend).__module__ not in ('keyring.backends.SecretService', 'keyring.backends.kwallet'):
            raise ConnectorError('Enable an OS-backed Secret Service or KWallet keyring before connecting. Plaintext storage is refused.')
        return backend


def read_session() -> dict:
    backend = credential_backend()
    saved = backend.get_password(SERVICE, 'session')
    if not saved:
        raise ConnectorError('Connect your account first: run connect_account.py locally.')
    try:
        data = json.loads(saved)
        if data.get('workspace', BASE_URL) != BASE_URL:
            raise ValueError()
        if not isinstance(data['user_id'], str) or not data['user_id']:
            raise ValueError()
        if not isinstance(data['auth_token'], str) or not data['auth_token']:
            raise ValueError()
        return data
    except (KeyError, ValueError, TypeError):
        raise ConnectorError('Saved session is invalid; reconnect locally.') from None


def save_session(user_id: str, auth_token: str) -> dict:
    client = RocketChat({'user_id': user_id, 'auth_token': auth_token})
    me = client.request('GET', 'me')
    if me.get('_id') != user_id:
        raise ConnectorError('The authenticated account does not match this user ID.')
    credential_backend().set_password(SERVICE, 'session', json.dumps({
        'user_id': user_id, 'auth_token': auth_token, 'workspace': BASE_URL,
    }))
    return {'username': me.get('username'), 'name': me.get('name')}


def dialog(mode: str, details: str = '') -> str:
    script = ROOT / 'desktop_dialog.ps1'
    exe = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    command = ([str(exe), '-NoProfile', '-STA', '-ExecutionPolicy', 'Bypass', '-File', str(script), '-Mode', mode]
               if os.name == 'nt' else [sys.executable, str(ROOT / 'desktop_dialog.py'), '--mode', mode])
    try:
        with _dialog_lock:
            result = subprocess.run(
                command,
                input=details, capture_output=True, text=True, encoding='utf-8',
                timeout=100, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
            )
        if result.returncode:
            raise ConnectorError('The desktop dialog could not open. No action was approved.')
        return result.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        raise ConnectorError('Desktop approval was unavailable or timed out; no action was approved.') from None


def approve(action: str, payload: dict) -> bool:
    # Payload is data on stdin, never interpolated into PowerShell code.
    details = json.dumps({'workspace': BASE_URL, 'action': action, 'details': payload}, ensure_ascii=True, indent=2)
    return dialog('approve', details) == 'APPROVED'


def identifier(value: str) -> str:
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,200}', value):
        raise ConnectorError('Invalid Rocket.Chat ID.')
    return value


def page(count: int, offset: int) -> dict:
    if not 1 <= count <= 100 or offset < 0:
        raise ConnectorError('count must be 1–100; offset must be nonnegative.')
    return {'count': count, 'offset': offset}


def sanitize(data, session: dict):
    """Remove credential fields from tool-facing API results, including old-server metadata."""
    sensitive = {'authtoken', 'accesstoken', 'idtoken', 'refreshtoken', 'password', 'logintokens', 'services', 'token'}
    if isinstance(data, dict):
        return {key: sanitize(value, session) for key, value in data.items()
                if re.sub(r'[^a-z]', '', key.lower()) not in sensitive}
    if isinstance(data, list):
        return [sanitize(value, session) for value in data]
    if isinstance(data, str):
        token = session.get('auth_token')
        return data.replace(token, '[redacted]') if token else data
    return data


class RocketChat:
    def __init__(self, session: dict | None = None, transport=None, approval=None):
        self._session = session
        self._transport = transport
        self._approval = approval or approve

    @property
    def session(self):
        if self._session is None:
            self._session = read_session()
        return self._session

    def http(self):
        return httpx.Client(
            base_url=BASE_URL,
            headers={'X-User-Id': self.session['user_id'], 'X-Auth-Token': self.session['auth_token']},
            timeout=30, follow_redirects=False, transport=self._transport,
        )

    def check(self, response: httpx.Response):
        if response.status_code == 401:
            raise ConnectorError('Your session expired or was revoked. Reconnect locally.')
        if response.status_code == 403:
            raise ConnectorError('Your Rocket.Chat account does not have permission for this operation.')
        if response.status_code == 429:
            raise ConnectorError('Rocket.Chat rate limit reached. Wait before trying again.')
        if 300 <= response.status_code < 400:
            raise ConnectorError('Redirect refused to keep credentials on the Rocket.Chat origin.')
        if response.is_error:
            # Do not echo arbitrary responses that might contain credentials.
            raise ConnectorError(f'Rocket.Chat returned HTTP {response.status_code}; verify workspace support and permissions.')

    def request(self, method: str, endpoint: str, params=None, body=None):
        if not re.fullmatch(r'[A-Za-z0-9._/-]+', endpoint) or '..' in endpoint:
            raise ConnectorError('Invalid API endpoint.')
        with self.http() as client:
            try:
                response = client.request(method, '/api/v1/' + endpoint, params=params, json=body)
            except httpx.HTTPError:
                raise ConnectorError('Rocket.Chat could not be reached; check your connection.') from None
        self.check(response)
        try:
            data = response.json()
        except ValueError:
            raise ConnectorError('Rocket.Chat returned a non-JSON API response.') from None
        if not isinstance(data, dict):
            raise ConnectorError('Unexpected Rocket.Chat API response.')
        if data.get('success') is False:
            raise ConnectorError('Rocket.Chat rejected the operation; check your account permissions and inputs.')
        return sanitize(data, self.session)

    def write(self, endpoint: str, body: dict, action: str, context: dict | None = None):
        details = {'context': context, 'request': body} if context else body
        if not self._approval(action, details):
            return {'success': False, 'cancelled': True, 'message': 'You declined the action. Nothing changed.'}
        # Never retry writes automatically: the first request may have succeeded.
        return self.request('POST', endpoint, body=body)

    def own_message(self, room_id: str, message_id: str) -> dict:
        message = self.request('GET', 'chat.getMessage', {'msgId': identifier(message_id)}).get('message', {})
        if message.get('rid') != identifier(room_id):
            raise ConnectorError('The message does not belong to this room.')
        if message.get('u', {}).get('_id') != self.session['user_id']:
            raise ConnectorError('Editing and deleting are limited to your own messages.')
        return message

    def upload(self, room_id: str, message: str, thread_id: str = ''):
        identifier(room_id)
        if thread_id:
            identifier(thread_id)
        room = self.request('GET', 'rooms.info', {'roomId': room_id}).get('room', {})
        chosen = dialog('pick')
        if not chosen:
            return {'cancelled': True, 'success': False}
        path = Path(chosen)
        if not path.is_file() or path.stat().st_size > MAX_FILE_BYTES:
            raise ConnectorError('Choose a regular file no larger than 25 MB.')
        # Freeze the bytes before approval so the uploaded file cannot change afterward.
        data = path.read_bytes()
        if len(data) > MAX_FILE_BYTES:
            raise ConnectorError('File exceeds 25 MB.')
        payload = {'room_id': room_id, 'room_name': room.get('name', room.get('fname', room.get('usernames'))),
                   'file': str(path), 'bytes': len(data),
                   'sha256': hashlib.sha256(data).hexdigest(), 'message': message, 'thread_id': thread_id}
        if not self._approval('Upload and send file', payload):
            return {'cancelled': True, 'success': False}
        with self.http() as client:
            try:
                response = client.post('/api/v1/rooms.media/' + room_id, files={'file': (path.name, data)})
            except httpx.HTTPError:
                raise ConnectorError('Upload connection failed. Do not retry without checking the room first.') from None
        self.check(response)
        try:
            file_id = identifier(response.json()['file']['_id'])
        except (ValueError, KeyError, TypeError):
            raise ConnectorError('Upload returned an unexpected file response.') from None
        body = {'msg': message}
        if thread_id:
            body['tmid'] = thread_id
        try:
            return self.request('POST', f'rooms.mediaConfirm/{room_id}/{file_id}', body=body)
        except ConnectorError:
            raise ConnectorError('File uploaded, but sending it could not be confirmed. Check the room before retrying.') from None

    def download(self, attachment_url: str):
        target = urljoin(BASE_URL + '/', attachment_url)
        parsed = urlsplit(target)
        decoded = unquote(parsed.path)
        if (parsed.scheme != 'https' or parsed.netloc != urlsplit(BASE_URL).netloc
                or not decoded.startswith('/file-upload/') or '\\' in decoded
                or any(p in ('.', '..') for p in decoded.split('/'))):
            raise ConnectorError('Only Rocket.Chat file-upload URLs from this workspace are supported.')
        destination = ROOT / 'files' / 'Downloads'
        safe_name = re.sub(r'[^A-Za-z0-9._-]', '_', decoded.rsplit('/', 1)[-1])[:100] or 'attachment'
        if not self._approval('Download attachment to this computer', {'url': target, 'folder': str(destination)}):
            return {'cancelled': True, 'success': False}
        # Stream with a hard cap; no credentials sent to redirects or external URLs.
        with self.http() as client:
            try:
                with client.stream('GET', target) as response:
                    self.check(response)
                    content = bytearray()
                    for chunk in response.iter_bytes():
                        content.extend(chunk)
                        if len(content) > MAX_FILE_BYTES:
                            raise ConnectorError('Attachment exceeds the 25 MB download limit.')
            except httpx.HTTPError:
                raise ConnectorError('Attachment download failed.') from None
        destination.mkdir(parents=True, exist_ok=True)
        import uuid
        path = destination / (uuid.uuid4().hex[:12] + '-' + safe_name)
        with path.open('xb') as file:
            file.write(content)
        return {'success': True, 'path': str(path), 'bytes': len(content)}
