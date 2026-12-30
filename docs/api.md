# API (BYOM) guide

Antigravity Fix includes a self-contained API (BYOM) section that lets Antigravity use third-party
OpenAI-compatible or Anthropic-compatible providers through the stock `agy-byom` local gateway.
It does **not** patch Antigravity binaries for API routing; the existing `language_server.exe`
cleanup stays independent.

The section is available both as CLI commands (`fix.cmd api ...`) and as interactive menu item
`[11] API (BYOM)`.

## 1. How it works

```
Antigravity App (2.43.1)
  |  CLOUD_CODE_URL=http://127.0.0.1:24180   (user environment)
  v
agy-byom gateway 127.0.0.1:24180  --->  provider API (for example https://plusvibeapi.ru/v1)
  |  server.proxyUrl=http://127.0.0.1:24181
  |
  +--> dynamic relay 127.0.0.1:24181 --> live local VPN proxy (SOCKS5 / HTTP CONNECT)
  |                                   \-> direct connection when no VPN client is running

language_server.exe
  |  AG_LS_PROXY=http://127.0.0.1:24181
  +--> dynamic relay 127.0.0.1:24181
```

Three settings make Antigravity use the gateway:

| Variable | Value | Where it is stored |
|---|---|---|
| `CLOUD_CODE_URL` | `http://127.0.0.1:24180` | User environment (set by `agy-byom install`) |
| `GOOGLE_GEMINI_BASE_URL` | `http://127.0.0.1:24180` | User environment |
| `AICODE_ENDPOINT_URL` | `http://127.0.0.1:24180` | User environment |
| `GEMINI_API_KEY` | `agy-byom-local` | User environment |
| `SSL_CERT_FILE` | `%APPDATA%\agy-byom\certs\ca-bundle.pem` | User environment |
| `AG_LS_PROXY` | `http://127.0.0.1:24181` | User environment (set by `api relay install`) |
| `server.proxyUrl` | `http://127.0.0.1:24181` | `%APPDATA%\agy-byom\config.json` |

The model picker reads the catalog only at startup. After adding providers, changing models or
changing proxy settings, restart Antigravity (`fix.cmd api restart`).

## 2. Requirements

- Windows 10 or 11.
- Python 3.10 or newer (standard library only, no third-party packages).
- Antigravity desktop app (verified with 44.9.1, App 2.43.1).
- Node.js 18+ only if `agy-byom` has to be installed through `npx`.
- Internet access to the provider endpoint and to Google (or a working local VPN/proxy client).

`agy-byom` v1.6.0 is installed automatically by `api setup` when
`%LOCALAPPDATA%\agy-byom\bin\agy-byom.exe` is missing:

```
npx -y agy-byom@1.6.0 install --no-restart
```

## 3. Files and data locations

| Path | Purpose |
|---|---|
| `fix_api.py` | CLI and menu implementation of the `api` section |
| `api_byom/` | Independent copy of paths, vault, presets, catalog, gateway tools and relay |
| `presets/*.json` | Built-in provider presets (`plusvibe`, `closedai`, `openai`, `anthropic`, ...) |
| `tests/test_api.py` | Offline unit and integration tests for the API section |
| `%APPDATA%\agy-byom\config.json` | `agy-byom` vault: providers, models, routing, `server.proxyUrl` |
| `%APPDATA%\agy-byom\config.json.bak-YYYYmmdd-HHMMSS` | Automatic backup created before every vault write |
| `%APPDATA%\agy-byom\data\relay-state.json` | Relay pid, listener, runner script, current upstream, timestamp |
| `%APPDATA%\agy-byom\logs\relay.log` | Relay start and upstream change log (rotated at 512 KB) |
| `%APPDATA%\agy-byom\antigravity-relaunch.log` | Log of `api restart` actions |
| `%APPDATA%\agy-byom\launch-antigravity.cmd` | Launcher with the gateway environment variables |
| `%APPDATA%\antigravity-fix-api\` | Wrapper data directory (`BYOM_DATA_DIR` overrides it) |

Vault writes are atomic (`config.json.tmp` then replace) and always create a timestamped backup
first. API keys are stored in the vault because `agy-byom` keeps them there, but they are never
printed by `antigravity-fix`: `api status`, `api providers list` and all `--json` outputs mask
them (`sk-...` -> `sk-***...`).

## 4. Command reference

### `fix.cmd api status [--port N] [--json]`

Prints a summary of the whole chain:

- `agy-byom` binary path and presence;
- vault path, presence and validation error (if any);
- gateway port, online state and live model count;
- enabled/total providers and enabled models;
- relay URL, listening state, current upstream (`direct` or `scheme://127.0.0.1:port`);
- `AG_LS_PROXY` user environment value, `server.proxyUrl`, relay autostart command;
- presence of `launch-antigravity.cmd`.

Exit code is `0` for a status report, even when parts are missing; parse the JSON to check
individual flags.

### `fix.cmd api start [--port N]`

Starts the gateway (`agy-byom.exe serve --supervise`) if it is not answering and starts the relay
in the background if the port is not listening. It does not change the vault, the user
environment or the autostart entry. Exit code `0` when both are running.

### `fix.cmd api setup [--provider ID] [--key-env VAR] [--port N] [--no-restart]`

End-to-end setup:

1. installs `agy-byom` through `npx` when the binary is missing;
2. starts the gateway if needed;
3. with `--provider ID` (for example `plusvibe`): reads the API key from the environment variable
   named by `--key-env`, or asks interactively without echo when run in a TTY, fetches the
   provider catalog, normalizes models and saves the provider to the vault;
4. runs the relay install logic (autostart, environment, `server.proxyUrl`, gateway reload) and
   replaces a foreign or outdated relay on the port;
5. runs `agy-byom sync-antigravity`;
6. runs `api verify`.

In a TTY without `--no-restart` it offers to restart Antigravity immediately. Exit code equals the
verify result (`0` only when every check passes).

### `fix.cmd api providers list|add|remove|toggle`

- `providers list [--json]` - all providers with masked keys and model counts.
- `providers add <id> [--name N] [--api A] [--base-url URL] [--auth A] [--key-env VAR]` -
  add or replace a provider. Known preset ids (`plusvibe`, `openai`, `anthropic`, `deepseek`,
  `openrouter`, `groq`, `together`, `fireworks`, `mistral`, `xai`, `nvidia`, `ollama`, `lmstudio`,
  `gemini`, `closedai`) load their preset; any other id becomes a custom provider. The key is
  required unless auth is `none`; in a TTY it is requested with hidden input, in scripts use
  `--key-env`.
- `providers remove <id>` - delete a provider from the vault.
- `providers toggle <id>` - enable or disable a provider.

Every change validates the config, writes a backup, saves atomically and calls
`POST /api/v1/reload` on the gateway.

### `fix.cmd api models [--provider ID] [--json]`

Lists models with provider id, id, display name, enabled flag, reasoning flag, thinking efforts,
default level, context window and max output tokens. Non-reasoning models show `non-reasoning`.

### `fix.cmd api relay install|status|uninstall|run [--port N] [--json]`

- `relay install [--restart]`:
  - writes `HKCU\Software\Microsoft\Windows\CurrentVersion\Run\agy-byom-relay` =
    `"<pythonw>" "<repo>\fix.py" api relay run`;
  - if nothing listens on the port, starts the relay in the background and waits until it is
    managed by this repository (state file contains its pid and `runner` path);
  - if the listener is already the standalone relay from this repository, keeps it running;
  - if the listener is foreign (the legacy `antigravity-byom` helper, an older copy of `fix.py`,
    or another Python relay), stops it and starts the current standalone relay; `--restart`
    forces this even for a managed relay;
  - writes `AG_LS_PROXY=http://127.0.0.1:<port>` to the user environment (and broadcasts the
    environment change), writes `server.proxyUrl` to the vault and reloads the gateway;
  - reports `started`, `managed`, `restarted`, `env`, `gateway_proxy`, `reloaded`.
- `relay status` - listening state, upstream, `AG_LS_PROXY`, `server.proxyUrl`, autostart command.
- `relay uninstall` - stops the relay process, removes the Run value and `AG_LS_PROXY`, clears
  `server.proxyUrl` and reloads the gateway.
- `relay run` - foreground relay (used by the autostart entry; works under `pythonw` without a
  console and without `sys.stdout`).

### `fix.cmd api verify [--port N] [--json]`

Checks:

1. gateway is alive on its port;
2. the gateway reports at least one model;
3. relay is listening on the relay port;
4. a real `CONNECT oauth2.googleapis.com:443` through the relay completes a TLS handshake and
   gets an HTTP response (400/404/405 are fine; two attempts with a 12 second timeout each);
5. user `AG_LS_PROXY` equals `http://127.0.0.1:<port>`;
6. `server.proxyUrl` equals `http://127.0.0.1:<port>`.

Exit code `0` only if all six checks pass.

### `fix.cmd api restart [--yes] [--port N]`

Restarts Antigravity so it reloads the catalog and environment:

1. With confirmation (`--yes` skips the question in a TTY). Because Antigravity has the
   `RUNASADMIN` compatibility flag, a non-elevated run asks for one UAC confirmation and performs
   the work in an elevated PowerShell helper.
2. The helper sets `AG_LS_PROXY` to the relay URL from the vault (or the default relay URL),
   sends `CloseMainWindow()` to Antigravity windows, waits up to 10 seconds, stops leftover
   `Antigravity` and `language_server` processes, and waits up to 10 more seconds until none
   remain. This matters because Electron allows only one instance: launching while the old one
   is still closing would hand over to the old process with the old environment.
3. It launches `%APPDATA%\agy-byom\launch-antigravity.cmd` hidden; the launcher starts
   `Antigravity.exe` with `CLOUD_CODE_URL` and the other gateway variables.
4. `fix.cmd` waits up to 15 seconds for an `Antigravity.exe` process and reports the result.
   A declined UAC prompt is reported as cancelled. Details go to
   `%APPDATA%\agy-byom\antigravity-relaunch.log`.

### `fix.cmd api uninstall [--purge] [--yes] [--port N]`

Stops the relay, removes `agy-byom-relay` from the Run key, deletes `AG_LS_PROXY`, clears
`server.proxyUrl` and reloads the gateway. `--purge` also clears providers in the vault (a backup
is written first; asks for confirmation in a TTY unless `--yes`). It does not uninstall
`agy-byom` itself and does not touch providers' keys in the backup files.

## 5. Provider presets and model normalization

Presets are JSON files in `presets/`. A preset may define a curated `fallbackModels` list; the
`plusvibe` preset ships ten models so that the picker content is stable even before `/models` is
fetched:

| Model id | Display name | Reasoning | Efforts (default) |
|---|---|---|---|
| `deepseek-v4.1-flash-1214` | DeepSeek V4.1 Flash 1214 | yes | `off, minimal, low, medium, high, max` (`high`) |
| `deepseek-v4.1-flash-1214-fast` | DeepSeek V4.1 Flash 1214 Fast | no | - |
| `deepseek-v4.1-flash-1214-uncensored` | DeepSeek V4.1 Flash 1214 Uncensored | no | - |
| `deepseek-v4-flash-0731:free` | DeepSeek V4 Flash 0731 (Free) | no | - |
| `glm-5.3-flash:free` | GLM-5.3 Flash (Free) | no | - |
| `gpt-6-luna` | GPT-6 Luna | yes | `minimal, low, medium, high, xhigh, max` (`high`) |
| `gpt-6-sol` | GPT-6 Sol | yes | `minimal, low, medium, high, xhigh, max` (`high`) |
| `gpt-6.2-sol` | GPT-6.2 Sol | yes | `low, medium, high, xhigh, max` (`high`) |
| `claude-haiku-5.5` | Claude Haiku 5.5 | yes | `low, medium, high, xhigh, max` (`high`) |
| `claude-sonnet-5.6` | Claude Sonnet 5.6 | yes | `low, medium, high, xhigh, max` (`high`) |

`google/gemini-4-hydrogen` is intentionally excluded.

Normalization rules when a catalog is fetched from `GET {baseUrl}/models`:

- model id prefixes such as `models/` are stripped;
- display name is human-readable (`DeepSeek V4.1 Flash 1214`, `GPT-6.2 Sol`, ...), never the raw
  id;
- reasoning support and levels come from `reasoning_effort` (or equivalent nested fields);
  the value `none` is stored as `off`;
- reasoning models store `thinking = {mode: "enabled", efforts: [...], defaultLevel: "..."}`;
- non-reasoning models store `reasoning: false`, `thinking.mode` empty or `off`, no efforts;
- context window, max output tokens, input modalities (`text`, `image`) and tool support are
  copied from the catalog when available;
- aliases stay unique across providers.

`closedai` points to the live ClosedAI API gateway (`https://closedcode.topsecretvpn.online/v1`).
Get an API key via `@closed_aibot` (available on Pro, Ultra and Max plans).

## 6. Dynamic proxy relay

The Antigravity language server reads `AG_LS_PROXY`, and the gateway uses `server.proxyUrl`.
Hard-coding a VPN client port (for example `127.0.0.1:10809`) breaks as soon as that client is
closed, restarts or listens on another port, which shows up as
`Error Loading Models ... proxyconnect tcp ... connection refused` and an empty model picker.

The relay (`api_byom/relay.py`) avoids that:

- listens on one stable loopback port, `127.0.0.1:24181` (configurable with `--port`);
- accepts HTTP `CONNECT` tunnels and absolute-form HTTP requests;
- loopback targets always bypass the upstream and go direct;
- detects candidate upstreams from:
  - listening TCP ports owned by known proxy client processes (`v2rayN`, `xray`, `mihomo`,
    `sing-box`, `clash`, `verge`, `nekoray`, `nekobox`, `hiddify`, `v2RayTun`, `shadowsocks`,
    `trojan`, `hysteria`, `tun2socks`, ...);
  - listening common VPN ports (`10808`, `10809`, `7890`, `7891`, `7897`, `2080`, `2081`,
    `20170`, `20171`, `8889`, `8118`, `1087`);
  - listening `LocalPort` values from v2rayN `guiConfigs\guiNConfig.json`;
- probes SOCKS5 first (greeting `05 01 00`), then HTTP `CONNECT`; dead ports are skipped by a
  fast liveness check because closed loopback ports on Windows take about two seconds to refuse;
- every new tunnel uses the cached live upstream; refreshing every 8 seconds re-validates only
  the cached upstream, without a full `netstat`/`tasklist` scan. A dead upstream triggers full
  discovery immediately, and if no proxy is found the tunnel goes direct;
- if an upstream fails while opening a tunnel, it is invalidated and the relay retries with the
  next live upstream, then falls back to direct.

State and logs:

- `%APPDATA%\agy-byom\data\relay-state.json`:
  `{ "pid": ..., "listen": "127.0.0.1:24181", "runner": "...\\fix.py", "upstream": {"scheme": "socks5", "port": 10808} | null, "updated": "..." }`.
  The `runner` field identifies the standalone relay from this repository; `api relay install`
  uses it to replace a legacy or foreign relay automatically.
- `%APPDATA%\agy-byom\logs\relay.log`: `listening on ...`, `upstream -> socks5://...` and
  `upstream -> direct` transitions.

## 7. Environment overrides

| Variable | Effect |
|---|---|
| `AG_LS_PROXY` | Proxy URL for `language_server.exe`; managed by `api relay install/uninstall` |
| `BYOM_VAULT` | Alternative path to `config.json` (tests, portable setups) |
| `BYOM_AGY_EXE` | Alternative path to `agy-byom.exe` |
| `BYOM_DATA_DIR` | Alternative wrapper data directory |
| `NO_COLOR` | Disable ANSI colors where applicable |

## 8. Verification and troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `Error Loading Models ... proxyconnect tcp ... refused` | `AG_LS_PROXY` or `server.proxyUrl` points to a dead VPN port | `fix.cmd api relay install`, then restart Antigravity |
| Picker is empty, gateway is alive | Antigravity started without `CLOUD_CODE_URL` or was not restarted after sync | check `CLOUD_CODE_URL` in user environment, run `fix.cmd api restart` |
| `api verify` fails on the relay CONNECT step | VPN upstream is slow or blocking Google | check `relay.log`/`relay-state.json` for the chosen upstream, switch or disable the VPN client; `api verify` retries twice with a 12 second timeout |
| `api relay install` reports `port ... is held by a process that is not the Python relay` | another application listens on the relay port | use `--port` with another free port consistently, or stop the other application |
| `api relay install` exits 1 though the relay listens | listener is not managed by this repository (legacy process) | rerun `fix.cmd api relay install --restart` |
| `api restart` reports cancelled | UAC prompt was declined | run again and confirm the prompt, or launch Antigravity manually |
| Gateway offline | `agy-byom serve --supervise` is not running | `fix.cmd api start` or `fix.cmd api setup` |
| Model name shows as id | provider has no catalog entry and no curated preset | edit `presets/*.json` or rename the model in the vault (with a backup) |

Useful diagnostics:

```bat
fix.cmd api status --json
fix.cmd api verify --json
fix.cmd api relay status --json
type %APPDATA%\agy-byom\data\relay-state.json
type %APPDATA%\agy-byom\logs\relay.log
type %APPDATA%\agy-byom\antigravity-relaunch.log
```

## 9. Security notes

- The relay listens on `127.0.0.1` only and has no authentication; do not expose the port on
  other interfaces.
- API keys live in `%APPDATA%\agy-byom\config.json` in plain text because that is how `agy-byom`
  stores provider credentials. Protect the file with NTFS permissions and do not commit it.
- `antigravity-fix` keeps its own data in `%APPDATA%\antigravity-fix-api` (if used) and never
  copies the vault into the repository.
- Backups created next to `config.json` contain the same keys as the vault
  (`config.json.bak-*`); delete old backups if you rotate keys.
- `api uninstall --purge` clears providers in the vault but keeps backup files.

## 10. Tests

```
python -m unittest discover -s tests -v
```

The suite is offline: no network calls and no real API keys. It covers vault backups and atomic
writes, secret masking, catalog normalization (`none -> off`), the plusvibe preset (10 models,
no `google/gemini-4-hydrogen`, `deepseek-v4.1-flash-1214-uncensored` present), netstat/tasklist
parsing, fake SOCKS5 and HTTP upstream detection, the relay subprocess started through
`fix.py api relay run`, cached upstream revalidation, relay managed-state detection, restart
script generation and validation through the PowerShell parser, declined UAC and success paths,
and CLI status/providers/models output.

## 11. Uninstall and rollback

1. `fix.cmd api uninstall` - stop relay, remove `AG_LS_PROXY` and the `agy-byom-relay` Run value,
   clear `server.proxyUrl` in the vault and reload the gateway.
2. Optionally `fix.cmd api uninstall --purge` - clear providers in the vault (backup is kept).
3. Optionally run `agy-byom uninstall` and remove the user environment variables
   (`CLOUD_CODE_URL`, `GOOGLE_GEMINI_BASE_URL`, `AICODE_ENDPOINT_URL`, `GEMINI_API_KEY`,
   `SSL_CERT_FILE`) if the gateway is no longer needed.
4. Restore `%APPDATA%\agy-byom\config.json` from a `config.json.bak-*` backup if you need the
   previous provider list.

A ClosedAI project. MIT (c) 2026 ClosedAI (spidozov).
