# CLI reference

`fix.cmd` is a thin batch wrapper: it sets UTF-8 console code page, finds Python (`py -3` first, then `python`) and calls `fix.py` with your arguments. Running `fix.cmd` without arguments on an interactive console opens the menu.

## Global syntax

```text
fix.cmd <command> [options]
fix.cmd --version
fix.cmd
```

`fix.cmd menu` and `fix.cmd` without arguments start the interactive menu.

## Menu

```text
[1]  Apply fix (recommended)              fix.cmd apply
[2]  Show plan without changes            fix.cmd apply --dry-run --verbose
[3]  Status and block check               fix.cmd status --verbose
[4]  Check for updates                    fix.cmd scan
[5]  Restore original                     fix.cmd restore
[6]  Enable auto-fix after updates        fix.cmd install-task
[7]  Disable auto-fix                     fix.cmd uninstall-task
[8]  Diagnostics and report               fix.cmd doctor
[9]  Backups and logs                     fix.cmd backups
[10] Set language_server.exe path         writes fix.config.json
[0]  Exit
```

The header shows the resolved exe path, current state (PATCHED, PRISTINE, RESTORED, UNKNOWN), SHA256 prefix, index size, and whether the scheduled task is installed.

## Commands

### list

Shows blocks stored in `index.json`.

| Option | Description |
|---|---|
| `--category a,b` | Filter by categories |
| `--cut-only` | Only blocks included in the `safety` profile |
| `--json` | Output the filtered block array as JSON |

### status

Checks the current exe against the index.

| Option | Description |
|---|---|
| `--verbose`, `-v` | Per-block table: id, state, offset, length, title |
| `--json` | Machine-readable result |

States: `intact` (block bytes match the index SHA256), `intact-changed` (found but bytes differ), `cut` (state.json marks this SHA as patched), `cut(blank)` (region is already spaces), `MISSING` (anchor not found and region is not blank).

Exit code 0 when no cuttable block is missing, 1 otherwise.

### apply

Builds and applies a patch plan.

| Option | Description |
|---|---|
| `--dry-run`, `-n` | Print the plan and exit without writing |
| `--only id1,id2` | Cut only listed block ids |
| `--category a,b` | Cut all blocks of listed categories |
| `--exclude id_or_cat,...` | Exclude ids or categories from the selection |
| `--all` | Select every block, including informational ones (`cut=false`) |
| `--force` | Continue even if some anchors fail (not recommended) |
| `--verbose`, `-v` | Print every placement with offset and length |
| `--no-verify` | Skip the `language_server.exe --stamp` check after writing |
| `--keep-backups N` | How many unreferenced stale backups to keep (default 3) |

The command refuses to touch the file if any selected block cannot be located (exit 3). It also skips blocks that are already blank. For each selected block it runs strict lookup and text validation, merges ranges, writes a backup, blanks ranges, checks the written file hash, runs `--stamp` when on Windows and `--no-verify` is not set, then writes `state.json` and appends to `fix.log`.

If the current SHA256 equals `state.patched_sha256`, the command prints `Already patched by fix` and returns 0 unless `--force` is given.

### scan

Validates anchors against the current exe and prints one line per block: `OK`, `CHANGED`, `AMBIG`, `CUT`, `MISSING`.

| Option | Description |
|---|---|
| `--write` | Save updated offsets, lengths, SHA256 and metadata into `index.json` (previous file copied to `index.json.bak`) |

Exit code 0 if nothing is missing, 3 otherwise. `AMBIG` entries switch the in-memory `anchor_mode` to `all` and are included in `--write`.

### restore

Restores the exe from a backup.

| Option | Description |
|---|---|
| `--backup <sha256>` | Restore a specific backup from `<exe>.fix-backups\<sha>.bin`; default is `state.source_sha256` |

Before replacing, the current exe is copied to `<current_sha>.pre-restore.bin`. If the file is in use, rename-replace is used. Exit code 0 on success.

### watch

Single idempotent pass used by Task Scheduler.

| Option | Description |
|---|---|
| `--quiet`, `-q` | Suppress console output, log only |

Hidden selection options are accepted so the scheduler can pass the same flags as `apply`.

### doctor

Runs the full diagnostic:

- Python version and platform;
- exe presence, size and SHA256;
- state from `state.json`;
- whether the index matches the exe build or tracked build;
- block state summary and missing cuttable blocks;
- `language_server.exe --stamp` exit code and first output line (Windows);
- whether the backup folder is writable;
- number and total size of backups, active restore point;
- scheduled task presence (Windows);
- last line of `fix.log`.

Exit code 0 if all checks pass, 1 on failures.

### install-task / uninstall-task

`install-task` creates the Windows Task Scheduler task `AntigravityFixWatch`.

| Option | Description |
|---|---|
| `--interval N` | Repeat every N minutes (minimum 1, default 1) |

The task runs at logon with a 20 second delay and repeats with the given interval, hidden via `pythonw.exe`, action `fix.py watch --exe <exe> --quiet`, working directory is the repository folder, execution limit 5 minutes, multiple instances ignored.

`uninstall-task` removes it. On non-Windows systems both return code 2.

### backups

Lists files in the backup folder with size and mtime, newest first.

### --version

Prints `fix.cmd 2.0.0`.

## Common options

All subcommands accept:

| Option | Default | Description |
|---|---|---|
| `--exe <path>` | autodetect | Path to `language_server.exe` |
| `--index <path>` | `<repo>/index.json` | Path to the block index |
| `--backup-dir <dir>` | `<exe>.fix-backups` | Backup directory |
| `--json` | off | Machine-readable output (status, list) |
| `--no-color` | off | Disable ANSI colors |

## Path resolution order

1. `--exe` argument.
2. `AG_FIX_EXE` or `ANTIGRAVITY_LS_EXE` environment variable.
3. `exe` key in `fix.config.json` next to `fix.py`.
4. Autodetect: `%LOCALAPPDATA%\Programs\antigravity\resources\bin\language_server.exe`, `%LOCALAPPDATA%\Programs\Antigravity\...`, `%PROGRAMFILES%\Antigravity\...`, plus `/Applications/Antigravity.app/...` and `~/.local/share/antigravity/...` on other systems.

## Environment variables

| Variable | Effect |
|---|---|
| `AG_FIX_EXE` | Overrides exe path |
| `ANTIGRAVITY_LS_EXE` | Alias for `AG_FIX_EXE` |
| `NO_COLOR` | Disables colors when set to any value |
| `AG_FIX_NOPAUSE` | Used by `fix.cmd`: when set, the wrapper never pauses on error |

## Exit codes

| Code | Meaning |
|---:|---|
| 0 | Success |
| 1 | Status or doctor found missing cuttable blocks or failed checks |
| 2 | Exe, index or backup not found |
| 3 | Apply refused to build a plan (anchors missing or ambiguous); scan found missing blocks |
| 4 | A planned range is not plain UTF-8 text |
| 5 | Backup or temporary file hash mismatch |
| 6 | Write or replace denied (file locked, permissions) |
| 7 | Written file hash does not match expected value; rollback attempted |
| 8 | Post-apply `--stamp` failed; original restored automatically |
| 9009 | Python not found by `fix.cmd` |

## JSON output

`fix.cmd status --json`:

```json
{
  "exe": "C:\\...\\language_server.exe",
  "size": 256059616,
  "sha256": "46385ad7...",
  "overall": "PATCHED by fix",
  "counts": {"cut": 53, "intact": 2},
  "blocks": [
    {"id": "am.monitor_prompt", "category": "agent_monitoring", "state": "cut", "offset": null, "length": null, "cut": true}
  ]
}
```

`fix.cmd list --json` returns the block descriptors from `index.json` after filters.

## Examples

```bat
:: First run
fix.cmd status
fix.cmd apply --dry-run
fix.cmd apply

:: Diagnose after an update
fix.cmd scan
fix.cmd scan --write
fix.cmd apply

:: Selective profiles
fix.cmd apply --category policyguardian
fix.cmd apply --only pg.irreversible_action_auditor
fix.cmd apply --all --exclude main_prompt

:: Full rollback and verification
fix.cmd restore
fix.cmd status -v
fix.cmd doctor

:: Automation
fix.cmd --index custom.json status --json
fix.cmd apply --exe D:\AG\language_server.exe --backup-dir D:\AG\backups
fix.cmd install-task --interval 5
```

---

ClosedAI project. Telegram channel: [@closedai_news](https://t.me/closedai_news). Bot: [@closed_aibot](https://t.me/closed_aibot).


## API (BYOM) subcommands

Full guide: [api.md](api.md). The `api` section is self-contained (`fix_api.py`, `api_byom/`,
`presets/`), uses stock `agy-byom` v1.6.0 and never patches Antigravity binaries for API routing.

| Command | Description |
|---|---|
| `fix.cmd api status [--port N] [--json]` | Summary of `agy-byom` binary, vault, gateway (`127.0.0.1:24180`) and model count, providers, models, relay listener, current upstream (`direct` or `scheme://127.0.0.1:port`), `AG_LS_PROXY`, `server.proxyUrl`, autostart command and launcher presence. Never prints keys. |
| `fix.cmd api start [--port N]` | Start the gateway (`agy-byom.exe serve --supervise`) if it is not answering and start the relay in the background if the port is not listening. Does not edit the vault, user environment or autostart. |
| `fix.cmd api setup [--provider ID] [--key-env VAR] [--port N] [--no-restart]` | Bootstrap `agy-byom` through `npx` when missing, start the gateway, optionally add a provider preset (key from `--key-env` or hidden TTY prompt), fetch and normalize models, install the relay (replacing a foreign or outdated relay on the port), run `agy-byom sync-antigravity`, run `api verify` and offer an Antigravity restart in a TTY. Exit code equals the verify result. |
| `fix.cmd api providers list [--json]` | List providers with masked keys, API dialect, base URL and model counts. |
| `fix.cmd api providers add <id> [--name N] [--api A] [--base-url URL] [--auth A] [--key-env VAR]` | Add or replace a provider. Known preset ids load `presets/<id>.json`; other ids become custom providers. Key is required unless auth is `none`. |
| `fix.cmd api providers remove <id>` / `toggle <id>` | Remove a provider or enable/disable it. Every change creates a `config.json.bak-YYYYmmdd-HHMMSS` backup, saves atomically and reloads the gateway (`POST /api/v1/reload`). |
| `fix.cmd api models [--provider ID] [--json]` | List configured models: provider, id, display name, enabled, reasoning, thinking efforts, default level, context window, max output tokens. |
| `fix.cmd api relay install [--port N] [--restart] [--json]` | Run autostart `HKCU\...\Run\agy-byom-relay` = `pythonw fix.py api relay run`, start the relay in the background if needed, keep an already running relay from this repository, or replace a foreign/legacy relay (for example the old `antigravity-byom` helper); `--restart` forces a restart. Writes `AG_LS_PROXY` (user environment + broadcast), `server.proxyUrl` (vault) and reloads the gateway. Reports `started`, `managed`, `restarted`, `env`, `gateway_proxy`, `reloaded`. |
| `fix.cmd api relay status [--port N] [--json]` | Relay listening state, upstream, `AG_LS_PROXY`, `server.proxyUrl`, autostart command. |
| `fix.cmd api relay uninstall [--port N] [--json]` | Stop the relay process, remove the Run value and `AG_LS_PROXY`, clear `server.proxyUrl`, reload the gateway. |
| `fix.cmd api relay run [--port N]` | Run the relay in the foreground (used by the autostart entry; works under `pythonw` without `sys.stdout`). |
| `fix.cmd api verify [--port N] [--json]` | Six checks: gateway alive, at least one gateway model, relay listening, real `CONNECT oauth2.googleapis.com:443` through the relay reaches an HTTP response (two attempts, 12 s timeout each), `AG_LS_PROXY` matches the relay URL, `server.proxyUrl` matches the relay URL. Exit 1 when any check fails. |
| `fix.cmd api restart [--yes] [--port N]` | Restart Antigravity so the picker reloads: sends `CloseMainWindow()`, waits, stops leftover `Antigravity` and `language_server` processes, waits until they are gone, then launches `%APPDATA%\agy-byom\launch-antigravity.cmd` with `AG_LS_PROXY` set to the relay URL. Asks for one UAC confirmation when `fix.cmd` is not elevated; a declined prompt is reported as cancelled. Log: `%APPDATA%\agy-byom\antigravity-relaunch.log`. |
| `fix.cmd api uninstall [--purge] [--yes] [--port N]` | Stop relay, remove autostart and `AG_LS_PROXY`, clear `server.proxyUrl`; `--purge` also clears providers in the vault after a backup (asks in a TTY unless `--yes`). Does not uninstall `agy-byom` itself. |

Relay details: listens on `127.0.0.1:24181`; candidates are listening ports of known proxy
clients, listening common VPN ports and listening v2rayN `LocalPort` values; SOCKS5 is probed
before HTTP `CONNECT`; `direct` fallback when no VPN client is running; the cached upstream is
re-validated every 8 seconds without a full process scan, and replaced immediately when it dies.
State: `%APPDATA%\agy-byom\data\relay-state.json` (`pid`, `listen`, `runner`, `upstream`,
`updated`); log: `%APPDATA%\agy-byom\logs\relay.log`.
