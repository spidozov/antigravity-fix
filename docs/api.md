# API (BYOM) guide

Use the local `agy-byom` gateway to configure compatible model providers. The wrapper manages configuration and a loopback relay; API routing does not patch Antigravity binaries.

> [!IMPORTANT]
> Provider keys are stored in the vault and its backups. Restrict access to these files and never commit or share them. The relay is local and unauthenticated; do not expose it to other interfaces.

## Quick reference

| Goal | Command |
| --- | --- |
| Inspect components | `fix.cmd api status --json` |
| Configure gateway and relay | `fix.cmd api setup --no-restart` |
| Inspect providers / models | `fix.cmd api providers list` / `fix.cmd api models` |
| Check connectivity | `fix.cmd api verify --json` |
| Reload the desktop session | `fix.cmd api restart` |

Run commands from the repository directory. Setup can install `agy-byom` via `npx` if missing (Node.js 18+ required for that step). Windows and Python 3.10+ are required for the Windows workflow. Setup changes local configuration and relay autostart; review the commands before running them.

The same status, setup, provider and model lists, relay controls, verification and restart actions are available from the interactive API (BYOM) menu. Use the CLI for provider edits and explicit options.

## Architecture

```mermaid
flowchart LR
    A[Antigravity] -->|gateway URL| G[agy-byom :24180]
    A -->|AG_LS_PROXY| R[Loopback relay :24181]
    G -->|when server.proxyUrl points here| R
    R --> U[Detected local upstream or direct connection]
    U --> P[Remote destination]
    G -.->|no relay configured| P
```

The gateway exposes the model catalog locally. The relay accepts proxy requests and selects an available local upstream or a direct connection. The two ports serve different roles: `--port` on the wrapper commands selects the **relay** port, while the gateway port comes from the vault (default 24180). Keep the relay port consistent across commands.

## Configure and inspect

```bat
fix.cmd api setup --provider openai --key-env OPENAI_API_KEY --no-restart
fix.cmd api models --provider openai
fix.cmd api verify
fix.cmd api restart
```

Set the named environment variable before running setup, or omit `--key-env` in an interactive terminal to enter the key at the hidden prompt. Passing `--provider` starts with a built-in preset and saves it before setup calls `sync-antigravity`. For a custom endpoint, use `providers add ID --base-url URL --key-env VAR` first, then run `api setup --no-restart` to sync. Provider additions replace an existing entry with the same ID.

### Provider examples

```bat
fix.cmd api providers add example --name "Example API" --api openai-compatible --base-url https://example.com/v1 --auth bearer --key-env EXAMPLE_API_KEY
fix.cmd api providers add local --api openai-compatible --base-url http://127.0.0.1:1234/v1 --auth none
fix.cmd api providers list --json
fix.cmd api models --provider example --json
fix.cmd api providers toggle example
fix.cmd api providers remove example
```

These are illustrative endpoints; replace them with your own. Set `EXAMPLE_API_KEY` in the command environment before adding the provider. `providers add` uses a matching preset if one exists; otherwise it builds a custom entry. IDs must start with a lowercase letter or digit and contain only lowercase letters, digits, `_` or `-`, up to 32 characters. Re-adding an ID replaces its entry, including its model list and enabled state. `toggle` changes only the provider's enabled state. Remove and toggle return a nonzero exit code when the ID is not found.

For Anthropic Messages, use `--api anthropic-messages --auth apiKey` with the service base URL. The catalog client appends `/v1/models` unless the base already ends in `/v1`; OpenAI-compatible and OpenAI Responses catalogs use `<base-url>/models`. The CLI accepts `--auth none` for endpoints that require no key. For a preset with no key requirement, explicitly pass `--auth none` when adding it noninteractively.

| Operation | Effect |
| --- | --- |
| `api start` | Ensures gateway and relay are running; does not install autostart. |
| `api providers toggle ID` | Switches provider enabled state. |
| `api providers remove ID` | Removes a provider from the vault. |
| `api relay install` | Configures relay autostart and proxy settings; starts the managed relay. |
| `api relay status --json` | Reports listener, state and configuration. |
| `api relay uninstall` | Removes relay integration. |
| `api uninstall` | Removes relay integration without deleting providers. |

## Configuration lifecycle

```mermaid
flowchart TD
    A[Provider change] --> B[Normalize and validate]
    B --> C[Back up existing vault if present]
    C --> D[Write temporary file and replace vault]
    D --> E[Request gateway reload]
    E --> F[Verify and restart desktop if needed]
    B -->|invalid| X[Report error; no vault write]
```

`vault.save` validates before backing up and replacing the file. A reload can be skipped when the gateway is offline; a successful save alone does not prove the running gateway has loaded it. Setup also calls `sync-antigravity`. Restart the desktop after catalog or environment changes so the new process sees them.

### Setup and reload boundaries

`api setup` installs the gateway if absent, ensures it is running, optionally saves a preset provider, installs the relay integration, requests a gateway reload, runs `sync-antigravity`, then runs wrapper verification. Its exit code is the verification result. In a terminal it offers a desktop restart unless `--no-restart` is set; `--no-restart` does not skip sync or verification.

`api start` only ensures the gateway and relay processes are running. It does not install autostart, change proxy settings or sync the desktop. Provider add, remove and toggle save the vault and request `POST /api/v1/reload`, but a successful provider command does not guarantee the reload succeeded. After editing providers, run setup without `--provider` to sync the catalog, then restart the desktop when appropriate.

### Model metadata

The catalog client accepts a list or an object containing `data` or `models`. It removes a leading `models/` from IDs, prefers a supplied display name and otherwise formats one from the ID. It reads context and output limits and input modalities when present. Missing inputs default to text. Reasoning levels are normalized to `off`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max`, `ultra`; `none` maps to `off`. A reasoning model without usable levels defaults to `low`, `medium`, `high`.

Presets in `presets/*.json` can supply `fallbackModels`. If present, the provider addition uses that curated list rather than adding every fetched model; a catalog failure can still leave those entries available. Without a curated list, a failed or empty catalog can leave a provider with no models. Check the saved list with `api models` before relying on it. The vault validates unique, single-segment aliases across providers and normalizes token limits and thinking settings.

### Component boundaries

| Component | Responsibility |
| --- | --- |
| `fix_api.py` | CLI and menu dispatch, setup sequence, provider commands and verification. |
| `api_byom/paths.py` | Default locations and environment overrides. |
| `api_byom/vault.py` | Validation, normalization, backups, atomic saves and key masking. |
| `api_byom/presets.py` | Loads preset JSON and formats model names. |
| `api_byom/catalog.py` | Fetches and normalizes provider model lists. |
| `api_byom/tools.py` | Runs gateway commands and queries the local gateway. |
| `api_byom/relay.py` | Loopback listener, upstream detection, relay state and Windows startup integration. |

The wrapper's `api verify` is not the gateway CLI's own `verify` command. The wrapper checks the local chain and selected proxy settings; it does not issue a model completion. The gateway process owns its live model endpoint, while the vault is the persisted configuration.

### Data locations

| Location | Contents |
| --- | --- |
| `%APPDATA%\agy-byom\config.json` | Provider settings and credentials |
| `%APPDATA%\agy-byom\config.json.bak-*` | Previous vault versions, including credentials |
| `%APPDATA%\agy-byom\data\relay-state.json` | Relay PID, runner and upstream state |
| `%APPDATA%\agy-byom\logs\relay.log` | Relay activity |
| `%APPDATA%\agy-byom\antigravity-relaunch.log` | Desktop restart activity |
| `%APPDATA%\agy-byom\launch-antigravity.cmd` | Launcher used by the restart command |
| `%APPDATA%\antigravity-fix-api\` | Wrapper data directory, including `providers.d` |
| `%LOCALAPPDATA%\agy-byom\bin\agy-byom.exe` | Gateway executable |

`BYOM_VAULT`, `BYOM_AGY_EXE` and `BYOM_DATA_DIR` override the wrapper's vault, executable and data locations respectively. Overrides do not automatically change every path used by the external gateway.

## Windows background startup

The relay installer registers a per-user Run entry named `agy-byom-relay`. Its command invokes `fix.py api relay run` using the adjacent `pythonw.exe` when available. Background launches redirect standard streams to the null device; the relay can run without a console. Inspect the state file and log rather than expecting a visible window. Moving the repository can invalidate the registered script path; rerun `api relay install` from its new location.

Use `fix.cmd api relay install --restart` to request a relay restart even if one is already managed. Installation reports whether the listener is managed and whether the gateway reload succeeded. If the chosen port belongs to an unrelated application, select a free relay port and use the same `--port N` with subsequent commands. `relay run` runs in the foreground; it is also the entry point used by autostart.

The relay accepts HTTP CONNECT and absolute-form HTTP requests. It selects a live local SOCKS5 or HTTP proxy from discovered candidates, or connects directly when none is available. It rechecks a cached upstream periodically and rediscovers candidates after failure. Loopback destinations are handled directly. The state file records the PID, listener, runner path, upstream and update time; a null upstream means direct routing. A listening port alone does not establish that the current repository owns the relay.

## Verification and troubleshooting

`api verify` checks gateway availability, a nonempty model list, relay listening, an HTTPS request through the relay, and matching user `AG_LS_PROXY` and vault `server.proxyUrl`. It exits 0 only when all pass; `api status` returns 0 even if components are missing. The HTTPS probe treats an HTTP error response as evidence of connectivity, not provider authorization.

### Reading the state

| Observed state | Interpretation |
| --- | --- |
| `gateway_alive: false` | The local model endpoint did not return a usable response. |
| `gateway_models_count: 0` | No models were returned; check enabled providers and their models. |
| `relay_listening: true`, `relay_tunnel_ok: false` | A listener exists, but the outbound connectivity probe failed. |
| `user_env_matches_relay: false` | The persisted user proxy setting differs from the selected relay URL. |
| `server_proxy_matches_relay: false` | The vault proxy setting differs from the selected relay URL. |
| `ok: true` | All wrapper checks passed; this does not test a completion with a provider. |

| Symptom | Check / next step |
| --- | --- |
| Gateway offline | Run `fix.cmd api start`; inspect the status report. |
| No models | Inspect `api providers list` and `api models`; check enabled entries and restart the desktop after sync. |
| Relay not listening | Inspect `api relay status --json` and `relay.log`; check for a port conflict. |
| Proxy settings mismatch | Review `api verify`; use `api relay install` to align relay settings, then restart the desktop. |
| Restart cancelled | Check the Windows administrator confirmation and the relaunch log. |
| Relay install reports a managed-state problem | Compare the runner in `relay-state.json` with the current repository path and inspect `relay.log`. Use `api relay install --restart` if the port is intended for this relay. |
| Catalog fetch warning | Check the provider base URL and connectivity. OpenAI-style and Anthropic catalog paths differ; without a curated fallback, the saved model list may be empty. |
| Desktop picker is stale after a save | Check `api models` and the live gateway count separately. Sync with setup and restart the desktop after the catalog or environment changes. |

```bat
fix.cmd api status --json
fix.cmd api verify --json
fix.cmd api relay status --json
```

For local inspection, read the state and log files listed above. Do not include the vault or its backups in a diagnostic report. `status --json` is a report, not a health check: use the exit code and `ok` field from `verify --json` for the wrapper checks. The relay probe requests `https://oauth2.googleapis.com/token` through the relay, with up to two attempts and a 12 second timeout per attempt. Its `relay_tunnel_detail` reports the HTTP status or the connection error.

For offline regression checks: `python -m unittest discover -s tests -v`.

## Removing integration

`fix.cmd api uninstall` removes relay integration but leaves the gateway and providers. `--purge` additionally clears providers from the vault after making a backup; backups still contain credentials. Review and securely manage those files separately.

## CLI contract

All forms below follow `fix.cmd api`. Options belong to the indicated subcommand, not the `api` prefix. `N` is the relay port (default 24181), not the gateway port (default 24180).

| Form | Result and exit status |
| --- | --- |
| `status [--port N] [--json]` | Local component report; 0 even when components are missing. |
| `start [--port N]` | Ensures gateway and relay are listening; 0 if both start or are already available, otherwise 1. A listener alone does not prove relay ownership. |
| `setup [--provider ID] [--key-env VAR] [--port N] [--no-restart]` | Installs missing gateway, optionally replaces a preset provider, installs relay integration, reloads, syncs and verifies. Normally returns verification status (0 or 1); unknown preset or missing required key returns 2, installation failure returns the installer status. |
| `verify [--port N] [--json]` | 0 only when all checks pass, otherwise 1. JSON includes `ok` and individual check fields. |
| `restart [--yes] [--port N]` | Windows desktop restart; 0 on relaunch or interactive cancellation, 1 on failure. `--yes` skips the terminal question, not UAC. The vault proxy URL takes precedence over the port fallback. |
| `models [--provider ID] [--json]` | Lists persisted models, not the live gateway catalog; 0 for a list including an empty one, 1 on vault load failure. |
| `providers list [--json]` | Lists providers with masked keys; 0 on success, 1 on vault load failure. |
| `providers add ID [--name N] [--api A] [--base-url URL] [--auth A] [--key-env VAR]` | Adds or replaces a provider; 0 after save, 2 for invalid ID or missing required key. Catalog failure can produce an empty list or use curated models. `--name` applies to custom entries. |
| `providers remove ID` / `providers toggle ID` | 0 after save, 1 if ID is absent. Reload is requested but its success is not the command's exit condition. |
| `relay install [--port N] [--json] [--restart]` | Registers startup, starts or reuses the managed relay, sets proxy settings and requests reload. 0 if managed relay started, otherwise 1; inspect individual result fields for partial failures. |
| `relay status [--port N] [--json]` | Reports listener, state and settings; 0 regardless of listener state. |
| `relay uninstall [--port N] [--json]` | Removes startup and proxy integration and attempts to stop the relay; returns 0 after the operation returns. Inspect reported fields for partial failures. |
| `relay run [--port N] [--json]` | Runs the foreground server, also used by startup. `--json` is accepted by the parser but does not change server output. Normal return is 0. |
| `uninstall [--port N] [--purge] [--yes]` | Removes relay integration; optional purge clears providers with a backup. Returns 0 on normal completion, including cancelled purge. |

Argparse reports invalid syntax with exit 2. File, validation and OS errors can also interrupt commands; the table describes explicit handler return paths. For purge, confirmation is requested only in a terminal unless `--yes` is supplied. Noninteractive purge does not prompt. The separate `login` parser accepts `--api-url`, `--timeout` and `--no-browser`; it contacts an external authorization service and is not part of local standard API setup.

## Startup effects and safe rollback

The external gateway's install and `sync-antigravity` manage desktop gateway settings. The historical configuration includes user variables `CLOUD_CODE_URL`, `GOOGLE_GEMINI_BASE_URL`, `AICODE_ENDPOINT_URL`, `GEMINI_API_KEY` and `SSL_CERT_FILE`. Inspect their actual values before changing them. The desktop reads its catalog and environment at startup; a gateway reload alone does not refresh an already running desktop. Restart first requests window closure, then stops remaining Antigravity and language server processes before relaunching. Save open work first. The per-user Run entry is `HKCU\Software\Microsoft\Windows\CurrentVersion\Run\agy-byom-relay`; it points to this checkout's `fix.py api relay run`.

1. Save work and inspect status and relay status. Securely retain the current vault and any needed backup outside the repository.
2. Run `fix.cmd api uninstall` to remove relay integration without removing providers. Read `stopped`, `env_removed` and `autostart_removed`, then run `fix.cmd api relay status --json` to check the remaining listener and vault proxy setting. Uninstall clears the user `AG_LS_PROXY` and vault proxy setting rather than restoring previous values.
3. Use `--purge` only if provider removal is intended. Backups still contain keys. To restore a previous provider list, stop relevant processes before restoring a trusted vault backup; review proxy settings before restarting.
4. If retiring the gateway too, review its own uninstall procedure and restore only user environment values you know were changed. The wrapper does not uninstall the external gateway or restore its desktop settings automatically.

## Source and offline checks

The [CLI parser and dispatch](../fix_api.py#L808), [setup and verification](../fix_api.py#L447), [relay lifecycle](../api_byom/relay.py#L1066), [gateway bridge](../api_byom/tools.py), [vault](../api_byom/vault.py), [catalog](../api_byom/catalog.py), [presets](../api_byom/presets.py) and [path overrides](../api_byom/paths.py) are the implementation references. The [API tests](../tests/test_api.py) cover normalization, vault backups and masking, preset content, proxy protocol detection and caching, managed relay state, startup and restart handling, and CLI output. Run `python -m unittest discover -s tests -v` for the offline suite. Some tests start local listeners or subprocesses; review the suite before running on a shared machine.
