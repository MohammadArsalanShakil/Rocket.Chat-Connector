"""Run the official private OpenAI tunnel client; credentials are entered locally."""
import argparse
import getpass
import os
import subprocess
import sys
from pathlib import Path

parser = argparse.ArgumentParser(description='Connect this local MCP server through OpenAI Secure MCP Tunnel.')
parser.add_argument('--tunnel-id', required=True)
parser.add_argument('--client', default='tunnel-client', help='Path to the official tunnel-client executable.')
parser.add_argument('--profile', default='rocket-chat')
args = parser.parse_args()
if not args.tunnel_id.startswith('tunnel_'):
    raise SystemExit('Enter the tunnel ID from your OpenAI Platform tunnel settings.')
root = Path(__file__).resolve().parent
env = os.environ.copy()
if not env.get('CONTROL_PLANE_API_KEY'):
    env['CONTROL_PLANE_API_KEY'] = getpass.getpass('OpenAI tunnel runtime API key (hidden; used for this process only): ')
if not env['CONTROL_PLANE_API_KEY'].strip():
    raise SystemExit('A runtime API key is required.')
# Quoted forward-slash paths work with the tunnel client's command parser on Windows.
command = f'"{Path(sys.executable).as_posix()}" "{(root / "server.py").as_posix()}"'
try:
    subprocess.run([args.client, 'init', '--sample', 'sample_mcp_stdio_local', '--profile', args.profile,
                    '--tunnel-id', args.tunnel_id, '--mcp-command', command], env=env, check=True)
    subprocess.run([args.client, 'doctor', '--profile', args.profile, '--explain'], env=env, check=True)
    subprocess.run([args.client, 'run', '--profile', args.profile], env=env, check=True)
except FileNotFoundError:
    raise SystemExit('Official tunnel-client was not found. Install it or pass --client with its executable path.')
except subprocess.CalledProcessError:
    raise SystemExit('Tunnel setup/run failed. Check the client diagnostics and account permissions.')
finally:
    env.pop('CONTROL_PLANE_API_KEY', None)
