"""Generate or merge a local Claude config without publishing machine paths."""
import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def default_settings_path():
    if sys.platform == 'win32':
        appdata = os.environ.get('APPDATA')
        if not appdata:
            raise ValueError('APPDATA is missing; use --settings-file or merge the generated config manually.')
        return Path(appdata) / 'Claude' / 'claude_desktop_config.json'
    if sys.platform == 'darwin':
        return Path.home() / 'Library/Application Support/Claude/claude_desktop_config.json'
    raise ValueError('Automatic Claude registration supports Windows/macOS. Use the generated fragment in your MCP client.')


def merge_settings(settings: Path, name: str, entry: dict, relocate: bool = False):
    if not settings.parent.is_dir():
        raise ValueError('Claude settings folder was not found. Open Claude Desktop first, or merge the fragment manually.')
    existing = json.loads(settings.read_text(encoding='utf-8-sig')) if settings.exists() else {}
    servers = existing.setdefault('mcpServers', {})
    if name in servers and servers[name] != entry and not relocate:
        raise ValueError('This connector name already has different settings. Use --relocate only to replace that entry.')
    if settings.exists():
        backup = settings.with_name(settings.name + '.backup-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
        shutil.copy2(settings, backup)
    servers[name] = entry
    temporary = settings.with_name(settings.name + '.connector-tmp')
    temporary.write_text(json.dumps(existing, indent=2) + '\n', encoding='utf-8')
    temporary.replace(settings)


def main():
    parser = argparse.ArgumentParser(description='Generate machine-local Claude connector settings.')
    parser.add_argument('--install', action='store_true', help='Merge into Claude settings with a backup.')
    parser.add_argument('--relocate', action='store_true', help='Replace this named entry after moving the folder.')
    parser.add_argument('--name', default='rocket-chat', help='Name of the connector entry to generate or update.')
    parser.add_argument('--settings-file', type=Path, help='Optional explicit Claude settings path.')
    args = parser.parse_args()
    entry = {'command': sys.executable, 'args': [str(ROOT / 'server.py')]}
    target = ROOT / 'claude-config.json'
    target.write_text(json.dumps({'mcpServers': {args.name: entry}}, indent=2) + '\n', encoding='utf-8')
    if args.install:
        try:
            merge_settings(args.settings_file or default_settings_path(), args.name, entry, args.relocate)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        print('Connector registered. Fully quit and reopen Claude Desktop.')
    else:
        print('Created ' + str(target) + '. Merge this fragment into your MCP client settings.')


if __name__ == '__main__':
    main()
