"""Non-secret workspace configuration, read consistently by every entry point."""
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent


def normalize_url(value: str) -> str:
    parsed = urlsplit(value.strip())
    try:
        port = parsed.port
    except ValueError:
        raise ValueError('Workspace URL has an invalid port.') from None
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password
            or parsed.query or parsed.fragment or parsed.path not in ('', '/')
            or any(c.isspace() for c in value)):
        raise ValueError('Use the HTTPS workspace origin, such as https://chat.example.com, without credentials or a path.')
    hostname = parsed.hostname.lower()
    if ':' in hostname:
        hostname = '[' + hostname + ']'
    return 'https://' + hostname + (':' + str(port) if port and port != 443 else '')


def load_settings():
    local_path = ROOT / 'config.local.json'
    local = json.loads(local_path.read_text(encoding='utf-8-sig')) if local_path.exists() else {}
    workspace = normalize_url(os.environ.get('ROCKET_CHAT_URL') or local.get('workspace_url') or 'https://chat.example.com')
    service = 'rocket-chat-mcp:' + hashlib.sha256(workspace.encode()).hexdigest()[:24]
    # A locally specified service supports migration of previously saved credentials.
    if local.get('workspace_url') and workspace == normalize_url(local['workspace_url']):
        service = local.get('credential_service') or service
    return workspace, service


BASE_URL, SERVICE = load_settings()
