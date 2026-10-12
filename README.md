# Rocket.Chat MCP Connector

A personal Python connector for Rocket.Chat, designed for local MCP clients such as Claude Desktop. It exposes 24 tools for reading and searching messages, threads, files, reactions, and channel management. Each change requires approval on your computer.

## Requirements

- Python 3.10 or newer.
- A Rocket.Chat workspace at an HTTPS origin and permission to use its API.
- Your Rocket.Chat user ID and an approved personal access token or session token.
- An interactive desktop session for approvals and file selection.
- An OS credential vault: Windows Credential Manager, macOS Keychain, or Linux Secret Service/KWallet.

Windows setup and MCP startup have been verified locally. macOS/Linux paths and desktop helpers are provided, but their native GUI and credential-vault integrations still need live testing. Claude Desktop registration is provided for Windows and macOS; Linux can use another compatible MCP client.

## Quick start on Windows

Clone or download this repository and open PowerShell in its folder:

```powershell
.\install.ps1 -WorkspaceUrl https://chat.example.com
.\connect.ps1 --manual
.\.venv\Scripts\python.exe configure_claude.py --install
```

Replace the example URL with your workspace. Enter the user ID and token in the local terminal; token input is hidden. Fully quit and reopen Claude Desktop, enable the connector in a chat, then ask **“Check my Rocket.Chat connection and list my joined rooms.”**

If script execution is restricted, run these Python commands directly using an installed Python:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe configure_workspace.py --url https://chat.example.com
.\.venv\Scripts\python.exe connect_account.py --manual
.\.venv\Scripts\python.exe configure_claude.py --install
```

`install.ps1 -Python C:\path\to\python.exe` lets you choose a specific installed interpreter. Installation generates a machine-local `claude-config.json`; you can also merge that fragment manually in Claude Desktop's Developer settings. Existing client settings are preserved and backed up before automatic registration.

## macOS and Linux

From a fresh clone:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python configure_workspace.py --url https://chat.example.com
.venv/bin/python connect_account.py --manual
.venv/bin/python configure_claude.py
```

On macOS, add `--install` to the last command to register with Claude Desktop. On Linux, merge the generated fragment into your chosen MCP client's settings.

The macOS/Linux approval helper requires Python's Tk support. Verify it with `python3 -m tkinter`; install the Tk package appropriate to your Python distribution if unavailable. Linux also needs a running, unlocked Secret Service or KWallet credential vault. If keyring selects an unsupported backend, configure an OS-backed backend through keyring's documented settings. Plaintext credential backends are refused. Headless machines cannot approve changes.

## Configuration

`configure_workspace.py` saves the workspace address in **config.local.json**, which Git ignores. `config.example.json` contains a safe example. You can alternatively set **ROCKET_CHAT_URL** in the environment of every connector/setup process; it takes precedence over the local file.

Only an HTTPS workspace origin is supported, such as `https://chat.example.com` or `https://chat.example.com:8443`. URLs containing credentials, query strings, fragments, or path prefixes are rejected.

Each workspace has a separate credential-vault entry. Tokens stay in the operating system vault and are absent from the repository and generated client configuration. The optional local `credential_service` setting exists for migration from earlier versions; fresh clones do not need it.

A clone does not carry your login to another computer. Install dependencies, configure the workspace, enter your token locally, and generate new client settings on each computer. Python virtual environments should be recreated, never copied between computers.

To remove the saved credential for the configured workspace:

```bash
python connect_account.py --forget
```

Use your environment's Python executable for this and other commands. Removing a local credential does not revoke the token on Rocket.Chat; revoke it through the workspace when necessary.

## Moving a checkout

After moving the folder, recreate `.venv` and regenerate the Claude entry:

```bash
python configure_claude.py --install --relocate
```

Use the new environment's Python. `--relocate` replaces only the selected connector entry, preserving other settings and creating a backup. `--name` selects the entry name; the default is `rocket-chat`. For a previous installation registered under another name, pass that name explicitly. `--settings-file` can specify an alternative settings location.

## Optional browser sign-in

Run `connect_account.py` without `--manual` to open a disposable Edge or Chrome profile. Complete workspace sign-in and any two-factor step yourself. The helper reads the resulting Rocket.Chat session, verifies it through the API, and saves it in the OS vault. It does not read an existing browser profile or your password.

Browser sign-in is optional and less predictable than a personal access token: Google may block automation-controlled browsers, and workspace policy may prohibit session reuse. The helper does not bypass those restrictions. Request an approved personal access token from your administrator if necessary. See [Rocket.Chat authentication](https://developer.rocket.chat/apidocs/authentication-api).

## Tools and approvals

The tools cover account status; joined/public rooms; room information; message history/search; individual messages; threads; members; user discovery; file metadata; sending messages/thread replies; direct conversations; editing/deleting your own messages; reactions; pins/stars; channel creation/settings/archive/delete; membership/room roles; file upload/download.

Read operations are automatic. Every Rocket.Chat change and local file download opens a separate approval window. Cancellation, closing the window, or timeout refuses the action. Uploads require a local file selection and approval of the selected contents. There is no automatic write retry or headless approval bypass.

The assistant summarizes the messages it retrieves; this connector does not require its own model API key. Search is per room and results are paginated. The assistant should identify the rooms, date ranges, and retrieval limits used in a summary.

Example requests:

- “Summarize yesterday's messages in #engineering, including thread replies.”
- “Find deployment discussions in my project channels.”
- “Draft a reply to this thread, then send it after approval.”
- “Upload a file to this channel.”
- “Change the channel topic to Release planning.”

## Optional OpenAI Secure MCP Tunnel

The connector can run through an authenticated OpenAI Secure MCP Tunnel while remaining on your computer. ChatGPT account/workspace eligibility and desktop availability must be checked separately; this repository does not guarantee plan compatibility or create a tunnel automatically.

Follow the [official tunnel documentation](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) to obtain a tunnel ID, runtime API key, required permissions, and the official `tunnel-client` executable. The included helper follows the documented local stdio profile:

```bash
python start_tunnel.py --tunnel-id YOUR_TUNNEL_ID --client /path/to/tunnel-client
```

Windows also provides `start_tunnel.ps1 -TunnelId YOUR_TUNNEL_ID -Client C:\path\to\tunnel-client.exe`. The helper requests the runtime API key in a hidden local prompt or uses `CONTROL_PLANE_API_KEY` from its process environment. That credential is separate from Rocket.Chat and is not saved in this repository.

Keep the tunnel running, and follow [OpenAI's custom MCP setup](https://developers.openai.com/api/docs/guides/custom-mcp-server). Local approvals still apply to every change. The alternative HTTP transport starts with `python server.py --transport streamable-http` and listens only on `http://127.0.0.1:8765/mcp`. It has no public authentication layer: do not expose it through an unauthenticated public tunnel or a public port.

## Limits

- Your existing Rocket.Chat permissions apply; the connector cannot grant admin access.
- End-to-end encrypted message bodies cannot be decrypted here.
- File transfers have a 25 MB local cap; your workspace may impose a lower limit.
- Uploads use Rocket.Chat's two-step media API, which the workspace must support.
- Downloads accept only the configured workspace's `/file-upload/` URLs; external redirects are refused.
- Downloaded files are stored under `files/Downloads`, never automatically opened or executed.
- Returned messages are shared with the AI service hosting your chat. Treat retrieved content as untrusted data.

## Development and tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Tests use a neutral mock workspace, require no credentials, and make no live workspace changes. They cover approvals, token filtering, redirect refusal, file bounds/integrity, ownership checks, tool metadata, workspace configuration, credential isolation, and client-settings preservation. GitHub Actions runs the offline suite on Windows, macOS, and Linux with Python 3.10 and 3.12. Native desktop/vault integrations require separate interactive testing.

`requirements.txt` is the portable dependency list used for installation. `requirements.lock.txt` records the previously tested Windows dependency versions; it is optional and includes Windows-specific platform markers.

## Upload to GitHub

Create an empty GitHub repository. Upload the **contents** of the provided clean source ZIP, or use Git from this folder. A local repository has been initialized without creating a commit; generated settings, environments, credentials, browser profiles, downloads, and output archives are ignored.

```bash
git add .
git status
git commit -m "Initial Rocket.Chat MCP connector"
git remote add origin YOUR_GITHUB_REPOSITORY_URL
git push -u origin main
```

Review `git status` before committing. For GitHub's browser upload, use the clean ZIP contents; dragging an entire working folder into the browser does not apply `.gitignore`. No GitHub repository has been created or published by this setup.

## License

MIT. See [LICENSE](LICENSE).
