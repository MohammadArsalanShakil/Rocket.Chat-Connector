"""Save a non-secret local workspace URL; never accepts a token."""
import argparse
import json
from config import ROOT, normalize_url

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', required=True, help='HTTPS origin of your Rocket.Chat workspace')
    args = parser.parse_args()
    try:
        workspace = normalize_url(args.url)
    except ValueError as exc:
        parser.error(str(exc))
    target = ROOT / 'config.local.json'
    previous = json.loads(target.read_text(encoding='utf-8-sig')) if target.exists() else {}
    result = {'workspace_url': workspace}
    if previous.get('workspace_url') == workspace and previous.get('credential_service'):
        result['credential_service'] = previous['credential_service']
    target.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print('Workspace configured locally: ' + workspace)

if __name__ == '__main__':
    main()
