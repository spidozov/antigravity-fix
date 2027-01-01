# Changelog

All notable changes to Antigravity Fix are documented here. The format follows Keep a Changelog.

## [Unreleased]

### Added (API / BYOM)

- Self-contained `api` (BYOM) integration (`fix_api.py`, `api_byom/`, `presets/`), exposed via `fix.cmd api ...` CLI and interactive menu item `[11] API (BYOM)`. It uses stock `agy-byom` v1.6.0 and never patches Antigravity binaries for API routing.
- Dynamic loopback proxy relay (`127.0.0.1:24181`) with automatic SOCKS5/HTTP upstream detection and `direct` fallback: `fix.cmd api relay install|status|uninstall|run`.
- Atomic vault CRUD (`config.json`) with timestamped backups and strict API key masking across CLI and JSON output.
- Offline `unittest` suite (`tests/test_api.py`) covering vault backups, catalog normalization (`none -> off`), secret masking, the plusvibe preset, netstat/tasklist parsing, fake SOCKS5/HTTP protocol detection, relay subprocess startup, resolver revalidation, restart script validation and CLI integration.
- Detailed API (BYOM) guide: [docs/api.md](docs/api.md).
- Updated `README.md`, `README.ru.md`, `README.es.md`, `README.zh.md`, and `docs/cli.md`.

### Fixed (API / BYOM)

- Windows autostart for `fix.py api relay run` now skips console initialization when `pythonw.exe` supplies no standard output, preventing the relay from exiting before it binds.
- ClosedAI preset now points to the live OpenAI-compatible gateway `https://closedcode.topsecretvpn.online/v1` (API keys via `@closed_aibot`); the earlier placeholder is gone from presets, README and docs.
- `api_byom.relay.run_server` was missing, so `fix.cmd api relay run` (manual run, `api start`/`api setup` and the HKCU Run autostart entry) crashed with `AttributeError`. Added `run_server`, safe under `pythonw` (`sys.stdout is None`), plus a regression test that starts the relay through `fix.py api relay run`.
- `api verify` could fail with `handshake timed out` on a slow VPN upstream: the relay probe now makes two attempts with a 12 second timeout.
- `api restart`: replaced the fire-and-forget WMI Terminate with one elevated helper that closes the main window politely, waits, stops leftover Antigravity and language_server processes, waits until they exit and relaunches via `launch-antigravity.cmd` with `AG_LS_PROXY` set to the relay URL. A declined UAC prompt is reported; actions are logged to `%APPDATA%\agy-byom\antigravity-relaunch.log`.
- `api relay install` now detects a foreign or legacy relay on the port (for example the old `antigravity-byom` helper or an older copy of `fix.py`) and replaces it, so the live process and the autostart entry always match. `--restart` forces a restart of the standalone relay.
- The relay re-validates only the cached upstream every refresh cycle (cheap SOCKS5/HTTP probe) instead of running a full `netstat`/`tasklist` scan that blocked new tunnels for 2 to 4 seconds; a dead upstream triggers full discovery immediately.
- Documentation: merged duplicate Unreleased sections in this changelog.

### Legal and documentation

- Added `THIRD_PARTY_NOTICES.md`: bundled fonts (Onest under SIL OFL 1.1, proprietary ClosedAI Text), design-v2 vendored JavaScript (GSAP Standard License, MIT libraries), Python stdlib only, trademarks.
- Added `assets/fonts/OFL.txt` (full SIL OFL 1.1 text for Onest) and `assets/fonts/README.md`.
- Added `docs/legal.md`: license, no affiliation with Google, what the tool does and does not do, ToS and user responsibility, warranty and liability, copyright/DMCA contact.
- Expanded "License and disclaimer" in README.md, README.ru.md, README.es.md and README.zh.md; added third-party notices and legal pages to the docs list and repository layout.
- `LICENSE`: copyright line now reads `Copyright (c) 2026 ClosedAI (spidozov)`.
- `docs/faq.md`: added Legal and licensing section; clarified that region-unlock projects are independent and not affiliated.
- `design-v2`: cleaned personal local paths from README and template; documented the licenses of the fonts and vendored libraries used there.

## [2.0.0] - 2026-12-29

First public release. ClosedAI project.

### Added

- Interactive `cmd` menu (`fix.cmd` without arguments) with status header, colored output, ten actions and a 0 exit item.
- `doctor` command: Python, exe presence, state, index/build match, block summary, `language_server.exe --stamp`, backup folder writability, backups, scheduled task and last log line.
- Automatic exe path detection (`%LOCALAPPDATA%\Programs\antigravity\resources\bin\language_server.exe` and common variants), `AG_FIX_EXE` / `ANTIGRAVITY_LS_EXE` environment variables, and `fix.config.json` saved by menu item 10.
- Post-apply verification: after writing, `language_server.exe --stamp` runs and a non-zero exit code triggers an automatic rollback from memory (exit code 8). `--no-verify` skips it.
- `restore` fallback to rename-replace when the exe is locked by a running Antigravity instance.
- `watch` skips work when the current SHA256 equals `state.restored_sha256`, so a manual restore is respected until the next update.
- Index rebuilt for Antigravity 44.9.1 (build 1051944599, 2026-12-24): 55 blocks, 53 in the default `safety` profile (122,285 bytes of text), 64 placements, 55 merged ranges, 144,324 bytes blanked.
- New 44.9.1 blocks in the index: `pg.runtime_policy_guardian`, `pg.policy_guardian_actions`, `pg.scaled_communication_rubric`, `pg.fs_adj_judging_single_turn`, `pg.sensitive_file_access_guard`, `pg.destruction_auditor` (2 copies), `pg.destruction_auditor_output`, `pg.irreversible_action_auditor` (2 copies), `pg.irreversible_action_auditor_output`, `pr.rules_shared_full`, updated Proctor prompts with nonce-based verdict fences.
- `retired_in_44_9_1` list with 31 identifiers removed from the binary.
- `tools/render_infographics.py` with ClosedAI branding: Onest (400 to 700) for text, ClosedAI Text Bold Italic 1.004 for headings, Consolas for terminal fragments, ClosedAI graphite and amber palette, footer with the ClosedAI project mark, Telegram channel `@closedai_news` and bot `@closed_aibot`.
- Five 1600x900 infographics (`assets/cover.png`, `pipeline.png`, `categories.png`, `cli.png`, `safety.png`) plus `assets/icon.png`.
- Documentation in four languages: English, Russian, Spanish, Chinese, plus `docs/how-it-works.md`, `docs/cli.md`, `docs/updating.md`, `docs/faq.md`.
- Issue templates for bug reports and update reports.

### Changed

- Backup pruning now deletes only stale unreferenced copies; backups referenced by `state.json` or history are never removed.
- `apply` keeps the original pre-patch `source_sha256` when re-applying over an already patched build.
- Console decoding of external tool output is binary safe on Windows (fixes a `UnicodeDecodeError` in `doctor` when `language_server --stamp` emits non-UTF-8 bytes).
- `index.json` no longer stores `preview` excerpts or absolute local paths; `generated_for.path` is just `language_server.exe`.
- `tools/make_index.py` resolves the default exe through `fix.resolve_exe()` instead of a hardcoded user path.

### Fixed

- Block boundaries that previously overran into protobuf `FileDescriptorProto` tag bytes (`0x0a`). The overrun caused `panic: slice bounds out of range [-4:]` in `filedesc.(*File).unmarshalSeed` at startup. Affected blocks: `pg.destruction_auditor` copies, `pg.irreversible_action_auditor` copies, `pg.destruction_auditor_output`, `pg.irreversible_action_auditor_output`, `pg.runtime_policy_guardian`, `pg.policy_guardian_actions`, `pg.scaled_communication_rubric`, `pg.fs_adj_judging_single_turn`, `pg.sensitive_file_access_guard`. End markers now stop at the last printable character.
- `pg.destruction_auditor_output` anchor now includes the leading blank lines so its offset and length are stable.

### Known limitations

- Task Scheduler integration and automatic `--stamp` check are Windows-only.
- The shipped index targets exactly one Antigravity build (44.9.1).
- The menu UI is Russian; CLI output is English.

## [1.x] - internal builds

- 1.x versions were used locally before the public release: block index, anchor lookup, `apply`, `restore`, `watch`, Task Scheduler task and basic tests. Not published.
