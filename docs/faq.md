# FAQ and notes

## General

### What exactly does Antigravity Fix change?

It replaces byte ranges of selected embedded text blocks in your local `language_server.exe` with `0x20` spaces. The block list and its boundaries live in `index.json`. Nothing else in the file changes: same size (256,059,616 bytes for build 44.9.1), same section offsets, same code.

### Does it need network access, VPN or an account?

No, not for the `language_server.exe` cleanup: those operations are local file reads and writes and never connect to the network. The optional `api` (BYOM) section is different: when you configure and use it, it talks to the local `agy-byom` gateway (`127.0.0.1:24180`), to the provider endpoint you choose, and through the local relay when Google is reached. It does not send telemetry and does not contact any ClosedAI server.

### Is it related to region-unlock tools such as antigravity-bypass-russia?

No. Those are independent projects with different technical and legal profiles: region-unlock tools configure DNS relaying and patch client-side country checks, while Antigravity Fix only manages embedded prompt text blocks in the local binary. Antigravity Fix does not configure DNS, VPN or proxies and is not affiliated with or endorsed by any such project. See the coexistence notes below; check the terms of any third-party tool before combining them.

### Why Python and not a compiled binary?

The whole engine is standard library Python 3.10+. It is easy to audit, has no build step and no hidden binary. Windows Task Scheduler launches it through `pythonw.exe` when auto-fix is enabled. If a single-file build is ever needed, PyInstaller can package it, but the source remains the reference implementation.

## Safety and rollback

### What happens if the patch breaks the binary?

`apply` runs `language_server.exe --stamp` immediately after writing. If the exit code is not 0, the original bytes are restored from memory, `state.json` is left untouched and the command exits with code 8. The file on disk never stays in a broken state after a regular `apply`.

### Where is the backup and how do I roll back?

`language_server.exe.fix-backups\<original_sha256>.bin` next to the exe. Run:

```bat
fix.cmd restore
```

The current file is copied to `<current_sha>.pre-restore.bin` first. The restored file is verified by SHA256.

### What if Antigravity is running?

If the exe is locked, the tool writes the new content to `language_server.exe.fixnew.tmp`, renames the running exe to `language_server.exe.fixold.<timestamp>.tmp`, then renames the temp file into place. The running process keeps using the old file image until Antigravity is restarted. Leftover `.fixold` files are removed automatically on later runs.

### Are backups deleted automatically?

Only stale `.pre-restore.bin` copies above the keep limit are pruned. Any `.bin` referenced by `state.json` or its history is preserved. You can delete backups manually, but then `restore` for that build becomes impossible.

### Why does the backup take 244 MB?

It is the complete unmodified exe. One backup per build gives a guaranteed byte-exact restore point.

## Antigravity updates

### Antigravity updated. What should I do?

Try the menu first: item 4 (`scan`) or just run `fix.cmd apply`. Because lookup uses anchors, most updates need no changes. For `CHANGED` blocks run `fix.cmd scan --write` to refresh offsets and hashes. For `MISSING` blocks edit `SPECS` in `tools/make_index.py`, rebuild with `tools/make_index.py` against an unpatched binary and verify with `--stamp`. Full guide: [updating.md](updating.md).

### I got "Startup failed: Language server exited unexpectedly (code=2, signal=null)"

This message means the Go runtime crashed during startup. For this utility the known cause is a block boundary that overwrote byte `0x0a` of a protobuf `FileDescriptorProto` right after a prompt text. The Go panic in the log looks like:

```text
panic: runtime error: slice bounds out of range [-4:]
.../filedesc.(*File).unmarshalSeed
```

Recovery:

```bat
fix.cmd restore
fix.cmd doctor
```

Version 2.0.0 prevents this for normal `apply` through the post-apply `--stamp` check and automatic rollback. If you see this error after 2.0.0, capture `fix.log`, `language_server.exe.fix-backups\state.json` and the output of `fix.cmd doctor`, then open an issue.

### Why do some blocks not exist in 44.9.1 anymore?

The index has a `retired_in_44_9_1` list of 31 identifiers that were present in older builds (25 Remy/Mango product policies, 4 agent monitoring configs, the old Policy Guardian system prompt, an old FS adjudicator paragraph). They were removed from the index because their texts no longer exist in the 44.9.1 binary.

### Can I keep watching for updates automatically?

Yes:

```bat
fix.cmd install-task
```

This creates the `AntigravityFixWatch` task: logon + every minute, hidden via `pythonw`. It skips work when SHA256 matches the patched or restored state. When another patcher rewrites the exe, the watcher re-applies the fix within a minute.

## Coexistence with other patchers

`language_server.exe.ag-backups\` is used by another patcher that restores the original exe from its own backup and applies a code patch. That flow overwrites all blanked text ranges. Antigravity Fix notices the SHA256 change and re-applies its ranges. Order of operations:

1. External patcher restores the original binary and applies its code change.
2. Watcher runs `watch`, sees an unknown SHA256.
3. `apply` locates blocks by anchors and blanks them again.
4. `state.json` records the new patched hash.

You can also run `fix.cmd apply` manually right after the external patcher.

## Compatibility

### Other Windows versions or architectures

Windows 10 and 11 x64 are supported. ARM64 and older Windows are untested. The index is built for build 44.9.1 of Antigravity.

### Linux and macOS

`fix.py` itself is cross-platform Python and accepts `--exe` and `--backup-dir`, so the patch and restore logic works. Windows-specific parts are Task Scheduler integration (`install-task`, `uninstall-task`) and automatic `--stamp` post-check; on other systems pass `--no-verify` or run the stamp command manually. The shipped index targets a Windows build and its SHA256; for other binaries run `make_index.py`.

### Multiple Antigravity installations

Pass `--exe` explicitly or save the path in `fix.config.json` via menu item 10. Each exe gets its own `.fix-backups` folder and its own `state.json`.

## Privacy and security

### Does the tool read tokens, browser data or chat history?

No. It opens only the exe path, the index file and the backup folder files it creates. `doctor` additionally runs the exe with `--stamp` and queries Task Scheduler.

### Is it open source?

Yes, MIT (Copyright (c) 2026 ClosedAI (spidozov)). All project code is in `fix.py`, `fix_api.py`, `api_byom/`, `tools/make_index.py`, `tools/render_infographics.py` and `tests/`. The repository contains no Antigravity binaries and no API keys. Bundled fonts and the design-v2 vendored JavaScript are covered by their own terms in [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

### Why is the exe not re-signed after patching?

Modifying a signed binary invalidates its Authenticode signature. The utility does not re-sign anything and does not bypass code signing. Windows may show a warning from SmartScreen when launching patched software; if that matters for your setup, use `fix.cmd restore` to return the official signed binary.

## API (BYOM)

### Does the API section patch Antigravity binaries?

No. It uses the stock `agy-byom` v1.6.0 gateway (`127.0.0.1:24180`), the standard Antigravity
environment variables (`CLOUD_CODE_URL`, `GOOGLE_GEMINI_BASE_URL`, `AICODE_ENDPOINT_URL`,
`GEMINI_API_KEY`, `SSL_CERT_FILE`) and the stock language server proxy variable `AG_LS_PROXY`.
The `language_server.exe` text-block cleanup remains a separate feature.

### Where are API keys stored?

In `%APPDATA%\agy-byom\config.json`, in plain text, because that is how `agy-byom` stores provider
credentials. `antigravity-fix` masks keys in `api status`, `api providers list` and every `--json`
output, and never logs them. Backups (`config.json.bak-*`) contain the same keys; protect the
folder with NTFS permissions and do not commit it.

### Why is the model picker empty or showing "Error Loading Models"?

Most often `AG_LS_PROXY` or `server.proxyUrl` points to a VPN port that is no longer listening
(for example a closed v2rayN on `10809`). Run `fix.cmd api relay install` and then
`fix.cmd api restart`. The relay on `127.0.0.1:24181` picks a live SOCKS5/HTTP VPN upstream or
goes direct, so a closed or moved VPN client no longer breaks the picker.

### Why a relay on port 24181 instead of using the VPN port directly?

Hard-coding a VPN port breaks whenever the client is closed, restarted or picks another port.
The relay listens on one stable loopback port and re-detects the live upstream dynamically
(known proxy client processes, common VPN ports, v2rayN `LocalPort` values). The cached upstream
is re-validated every 8 seconds without a full process scan, and a dead upstream is replaced
immediately. State is in `%APPDATA%\agy-byom\data\relay-state.json`, log in
`%APPDATA%\agy-byom\logs\relay.log`.

### How do I reload the models in Antigravity?

The picker reads the catalog at startup. After adding a provider, changing models or changing
proxy settings run `fix.cmd api restart` (or `fix.cmd api restart --yes`). Antigravity runs
elevated because of the `RUNASADMIN` compatibility flag, so `fix.cmd` asks for one UAC
confirmation, closes the main window politely, waits for `Antigravity` and `language_server` to
exit, then relaunches through `launch-antigravity.cmd`. Actions are logged to
`%APPDATA%\agy-byom\antigravity-relaunch.log`.

### Where is the full API documentation?

See [api.md](api.md): architecture, command reference, provider presets and model normalization,
relay internals, troubleshooting table and security notes.

## Legal and licensing

### Is Antigravity Fix legal to use?

The code is open source under MIT and the utility runs entirely locally. However, modifying a third-party application can breach its terms of service or license terms, and depending on your jurisdiction anti-circumvention laws (for example 17 U.S.C. § 1201 or local equivalents) may apply to changing or bypassing technical restrictions of protected software. The project is published for research, interoperability and compatibility purposes, does not unlock paid features, and does not distribute modified binaries. You use it at your own risk and are responsible for compliance with the terms of service and the laws of your jurisdiction. Full notice: [legal.md](legal.md).

### What third-party components are bundled?

- **Onest** font: SIL Open Font License 1.1, Copyright 2021 The Onest Project Authors; full text in `assets/fonts/OFL.txt`.
- **ClosedAI Text** font: proprietary ClosedAI brand asset, not covered by MIT.
- **design-v2 vendored JavaScript**: GSAP and its plugins under the GSAP Standard "No Charge" License, other libraries under MIT. Details: [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).
- Python standard library only; no third-party Python packages and no Google binaries are bundled.

### Who do I contact about copyright or trademark issues?

Open an issue in this repository or write to the project channel [@closedai_news](https://t.me/closedai_news). Formal GitHub DMCA notices are handled under GitHub's copyright policy; see [legal.md](legal.md).

---

ClosedAI project. Telegram channel: [@closedai_news](https://t.me/closedai_news). Bot: [@closed_aibot](https://t.me/closed_aibot).
