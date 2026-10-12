"""Interactive setup only. Never expose this script as an MCP tool."""
from __future__ import annotations

import argparse
import getpass
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

from core import BASE_URL, ROOT, SERVICE, ConnectorError, save_session, credential_backend


def unwrap(value):
    if not value:
        return None
    try:
        decoded = json.loads(value)
        return decoded if isinstance(decoded, str) else value
    except ValueError:
        return value


def browser_connect():
    from playwright.sync_api import sync_playwright
    # Isolated, disposable browser profile. Does not access your existing browser profile.
    profile_parent = ROOT / 'work'
    profile_parent.mkdir(exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix='rocket-chat-login-', dir=profile_parent))
    try:
        with sync_playwright() as pw:
            context = None
            for channel in ('msedge', 'chrome'):
                try:
                    context = pw.chromium.launch_persistent_context(
                        str(profile), channel=channel, headless=False,
                        viewport=None, args=['--start-maximized'],
                    )
                    break
                except Exception:
                    continue
            if context is None:
                raise ConnectorError('Install Edge or Chrome, or use the manual session option.')
            try:
                tab = context.pages[0] if context.pages else context.new_page()
                tab.goto(BASE_URL, wait_until='domcontentloaded', timeout=60000)
                print('Sign into Rocket.Chat using Google in the opened browser. Complete any 2FA yourself.', flush=True)
                print('Only the Rocket.Chat session is saved in your OS credential vault. No Google password is read.', flush=True)
                deadline = time.monotonic() + 600
                while time.monotonic() < deadline:
                    if not context.pages:
                        raise ConnectorError('The sign-in browser was closed before connection completed.')
                    for current in context.pages:
                        if urlsplit(current.url).netloc != urlsplit(BASE_URL).netloc:
                            continue
                        try:
                            stored = current.evaluate('''() => ({
                              uid: localStorage.getItem('Meteor.userId'),
                              token: localStorage.getItem('Meteor.loginToken')
                            })''')
                        except Exception:
                            continue
                        uid, token = unwrap(stored.get('uid')), unwrap(stored.get('token'))
                        if uid and token:
                            me = save_session(uid, token)
                            print('Connected as ' + str(me.get('username') or me.get('name') or 'your account'), flush=True)
                            return
                    time.sleep(1)
                raise ConnectorError('Sign-in timed out. Try again or use a supported session token.')
            finally:
                context.close()
    finally:
        shutil.rmtree(profile, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description='Connect your Rocket.Chat account locally.')
    parser.add_argument('--manual', action='store_true', help='Enter a user ID/session token locally without displaying the token.')
    parser.add_argument('--forget', action='store_true', help='Remove this workspace credential from the OS vault.')
    args = parser.parse_args()
    try:
        if args.forget:
            try:
                credential_backend().delete_password(SERVICE, 'session')
            except Exception:
                print('No saved session was removed. It may already be absent.')
                return
            print('Saved connector session removed. This does not log out other Rocket.Chat sessions.')
        elif args.manual:
            print('Enter these values only here, never in an AI chat. This also supports an approved personal access token.')
            uid = input('Rocket.Chat user ID: ').strip()
            token = getpass.getpass('Rocket.Chat session/access token (hidden): ').strip()
            me = save_session(uid, token)
            print('Connected as ' + str(me.get('username') or me.get('name') or 'your account'))
        else:
            browser_connect()
    except ConnectorError as exc:
        print('Connection incomplete: ' + str(exc), file=sys.stderr)
        sys.exit(1)
    except Exception:
        # Never emit browser state, headers, tokens, or credential-bearing traces.
        print('Connection incomplete. Check network/workspace login settings. Google may block automation-controlled browsers; '
              'use --manual with an approved Rocket.Chat session or ask an administrator for API access.', file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
