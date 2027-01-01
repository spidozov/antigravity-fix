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

| Location | Contents |
| --- | --- |
| `%APPDATA%\agy-byom\config.json` | Provider settings and credentials |
| `%APPDATA%\agy-byom\config.json.bak-*` | Previous vault versions, including credentials |
| `%APPDATA%\agy-byom\data\relay-state.json` | Relay PID, runner and upstream state |
| `%APPDATA%\agy-byom\logs\relay.log` | Relay activity |
| `%APPDATA%\agy-byom\antigravity-relaunch.log` | Desktop restart activity |
| `%LOCALAPPDATA%\agy-byom\bin\agy-byom.exe` | Gateway executable |

`BYOM_VAULT`, `BYOM_AGY_EXE` and `BYOM_DATA_DIR` override the wrapper's vault, executable and data locations respectively. Overrides do not automatically change every path used by the external gateway.

## Windows background startup

The relay installer registers a per-user Run entry named `agy-byom-relay`. Its command invokes `fix.py api relay run` using the adjacent `pythonw.exe` when available. Background launches redirect standard streams to the null device; the relay can run without a console. Inspect the state file and log rather than expecting a visible window. Moving the repository can invalidate the registered script path; rerun `api relay install` from its new location.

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

```bat
fix.cmd api status --json
fix.cmd api verify --json
fix.cmd api relay status --json
```

For offline regression checks: `python -m unittest discover -s tests -v`.

## Removing integration

`fix.cmd api uninstall` removes relay integration but leaves the gateway and providers. `--purge` additionally clears providers from the vault after making a backup; backups still contain credentials. Review and securely manage those files separately.
