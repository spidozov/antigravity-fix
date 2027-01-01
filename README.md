<!-- closedai-family -->
<div align="center">

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/docs/closedai-white.png"><img src="assets/docs/closedai-black.png" width="34" alt="ClosedAI"></picture>

# Antigravity Fix

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/docs/closedai-title-dark.png"><img src="assets/docs/closedai-title-light.png" width="362" alt="Antigravity Fix"></picture>

**ClosedAI · Local model gateway toolkit**

[![License: MIT](https://img.shields.io/badge/license-MIT-3b82f6?style=flat-square)](LICENSE) [![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square)](#requirements) [![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D4?style=flat-square)](#requirements)

[Русский](README.ru.md) | **English** | [Español](README.es.md) | [中文](README.zh.md)

[Overview](#overview) · [Quick start](#quick-start) · [Architecture](#architecture) · [Diagnostics](#diagnostics) · [Legal](#legal)

</div>

<a href="#architecture"><img src="assets/docs/closedai-en-1.png" height="54" alt="Gateway and relay"></a>
<a href="#diagnostics"><img src="assets/docs/closedai-en-2.png" height="54" alt="Check the ports"></a>

## Overview

Antigravity Fix includes a local API (BYOM, bring your own model) workflow for compatible providers. The stock `agy-byom` gateway serves the model catalog on `127.0.0.1:24180`; a separate loopback relay on `127.0.0.1:24181` handles proxy traffic. API routing does not patch Antigravity binaries.

The repository also contains an older workflow for the local `language_server.exe`. It depends on the Antigravity build and is not required to connect models. See the [changelog](CHANGELOG.md) for what changed in Fix itself.

### Find the part you need

| Goal | Start here |
|---|---|
| Add a provider and inspect its models | [Connect a provider](#quick-start) |
| Understand what setup writes and starts | [API configuration and lifecycle](docs/api.md#configuration-lifecycle) |
| Diagnose a missing listener on `24181` after sign-in | [Windows relay startup](docs/api.md#windows-background-startup) |
| Check a specific project version | [Changelog](CHANGELOG.md) |

## Requirements

Windows 10/11 and Python 3.10+ for the Windows workflow. Node.js 18+ is needed if setup must install `agy-byom` through `npx`. Have a compatible provider and its API credentials available. Network access depends on your provider.

The repository, the Antigravity installation and the user configuration directory are separate. Replacing the checkout does not delete `%APPDATA%\agy-byom\config.json`, but the relay's startup entry can still point to the old `fix.py` path. After updating Antigravity, check the local integration separately from the version of Fix.

## Quick start

From the repository directory in a Windows terminal:

```bat
fix.cmd api status --json
fix.cmd api setup --provider openai --key-env OPENAI_API_KEY --no-restart
fix.cmd api models --provider openai
fix.cmd api verify --json
```

Set `OPENAI_API_KEY` securely in the environment beforehand, or omit `--key-env` for hidden interactive input. Setup can change local configuration and relay autostart. After configuration, `fix.cmd api restart` reloads the desktop session; review the prompt before proceeding. See the [API guide](docs/api.md) for options and removal.

### Choose the command by what should change

| Situation | Command | Effect |
|---|---|---|
| Inspect first | `fix.cmd api status --json` | Reports local state without changing configuration. It can return `0` with a missing component. |
| The gateway is installed, but its processes are down | `fix.cmd api start` | Starts the required processes without installing autostart or syncing the model list. |
| A provider is saved but the app needs an updated list | `fix.cmd api setup --no-restart` | Configures the integration, requests sync and verifies it without relaunching the editor. |
| Inspect one provider's models | `fix.cmd api models --provider openai --json` | Reads saved model entries without requesting a completion. |
| Remove relay integration | `fix.cmd api uninstall` | Removes relay settings without deleting providers or the gateway. |

Run `fix.cmd api --help` or `fix.cmd api setup --help` to see the switches accepted by your checkout.

### Connect a local provider you already run

For an OpenAI-compatible service on your own loopback interface that does not require a key, use its API root in place of the example address:

```bat
fix.cmd api providers add local --api openai-compatible --base-url http://127.0.0.1:1234/v1 --auth none
fix.cmd api models --provider local --json
```

This saves a provider record, not a guarantee of discovery. An empty response from a model catalog and a failure to sync the editor are different problems. See the [provider examples and model fields](docs/api.md#provider-examples).

## Architecture

```mermaid
flowchart LR
    A[Antigravity] -->|model catalog| G[agy-byom :24180]
    A -->|proxy traffic| R[Loopback relay :24181]
    G -->|server.proxyUrl| R
    R --> U[Available local upstream or direct]
    U --> P[Remote destination]
    G -.->|no relay configured| P
```

The gateway and relay are different listeners. The wrapper's `--port` selects the relay port; the gateway port is stored in the vault. Keep the relay port consistent across commands. The relay is unauthenticated: keep it on loopback.

### From provider settings to the model picker

```mermaid
flowchart TD
    A[Choose provider] --> B[Validate and save vault]
    B --> C[Gateway reload if available]
    C --> D[Check gateway and relay]
    D --> E[Restart desktop if needed]
    B -->|invalid settings| X[Review input; no vault write]
```

Saving configuration alone does not prove a running gateway has reloaded it. The vault and its backups contain credentials; restrict access and never commit or share them.

<details>
<summary>Files to inspect after setup</summary>

| Under `%APPDATA%\agy-byom` | Why it matters |
|---|---|
| `config.json`, `config.json.bak-*` | Compare provider, model and proxy settings before and after a change. Both contain credentials. |
| `data\relay-state.json` | Compare the running relay PID and script path with this checkout. |
| `logs\relay.log` | Find when the listener started and when its upstream changed. |
| `antigravity-relaunch.log` | Find which step of a desktop relaunch stopped. |

</details>

## Diagnostics

```bat
fix.cmd api status --json
fix.cmd api verify --json
fix.cmd api relay status --json
```

| Signal | What to check |
|---|---|
| Gateway offline | Check gateway availability; `fix.cmd api start` ensures the services are running. |
| No models | Inspect `fix.cmd api providers list` and `fix.cmd api models`; check enabled providers. |
| Relay listening, tunnel failed | Inspect relay status and log; check upstream connectivity and port conflicts. |
| Proxy mismatch | Review verification and relay settings; see the [API guide](docs/api.md) before changing configuration. |
| Verification passes | Local checks passed, not a provider completion or authorization test. |

`api verify` returns 0 only when all wrapper checks pass; `api status` can return 0 even with missing components. For offline regression checks run `python -m unittest discover -s tests -v`.

### When `127.0.0.1:24181` refuses the connection

Start with `fix.cmd api relay status --json`. A refused connection to this local address occurs before any remote certificate can be checked. Compare the recorded runner path with the current checkout. If there is a listener but `relay_tunnel_ok` is `false`, read `relay_tunnel_detail` instead: the outbound probe may have timed out or failed during TLS. Receiving an HTTP response is connectivity evidence, not proof of provider authentication.

## Further reading

- [API (BYOM) guide](docs/api.md): configuration, lifecycle, security and troubleshooting.
- [FAQ](docs/faq.md) · [Changelog](CHANGELOG.md)

## Legal

Code: [MIT](LICENSE), © 2026 ClosedAI (spidozov). See [legal notice](docs/legal.md) and [third-party notices](THIRD_PARTY_NOTICES.md). This project is not affiliated with or endorsed by Google; trademarks belong to their owners. No Antigravity binaries are distributed. Follow applicable terms and laws.

---

<div align="center">

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/docs/closedai-white.png"><img src="assets/docs/closedai-black.png" width="25" alt="ClosedAI"></picture>

<strong>ClosedAI</strong> · <a href="https://t.me/closedai_news">Project news</a> · <a href="https://t.me/closed_aibot">AI bot</a>

</div>
