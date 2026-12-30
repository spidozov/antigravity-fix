<div align="center">

<img src="assets/icon.png" width="112" height="112" alt="Antigravity Fix" />

# Antigravity Fix

### Local cmd utility for managing embedded prompt text blocks inside `language_server.exe`

[![Version](https://img.shields.io/badge/version-2.0.0-e6b86a?style=flat-square)](CHANGELOG.md)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](#requirements)
[![Platform](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D4?style=flat-square)](#compatibility)
[![Antigravity](https://img.shields.io/badge/Antigravity-44.9.1-22c55e?style=flat-square)](#current-build)
[![License](https://img.shields.io/badge/license-MIT-3b82f6?style=flat-square)](LICENSE)
[![ClosedAI](https://img.shields.io/badge/by_ClosedAI-@closedai__news-d48f3a?style=flat-square&logo=telegram&logoColor=white)](https://t.me/closedai_news)

**Language:** English | [Русский](README.ru.md) | [Español](README.es.md) | [中文](README.zh.md)

<a href="#what-is-it">What is it</a> •
<a href="#quick-start">Quick start</a> •
<a href="#menu-items">Menu</a> •
<a href="#cli-commands">Commands</a> •
<a href="#how-it-works">How it works</a> •
<a href="#what-gets-cut">What gets cut</a> •
<a href="#rollback-and-checks">Rollback</a> •
<a href="#auto-fix-after-updates">Auto-fix</a> •
<a href="#faq">FAQ</a>

</div>

---

## What is it

**Antigravity Fix** works with `language_server.exe` shipped with Google Antigravity. The binary embeds large text blocks: prompts for safety monitors, auditors, shadow judges, command auto-run rules and denial messages. The utility locates these blocks by ASCII anchors, replaces the selected byte ranges with spaces (`0x20`) and keeps the file size unchanged.

Why this approach:

- **Same file size, same offsets.** Only bytes inside text blocks change. PE headers, import tables and executable code are untouched.
- **Backup before any write.** The original is stored next to the exe at `language_server.exe.fix-backups\<sha256>.bin`.
- **Post-write check.** The tool runs `language_server.exe --stamp`. If the Go runtime cannot parse the protobuf descriptors, the patch is rolled back automatically.
- **One-command rollback.** `fix.cmd restore` brings the original file back from the backup.
- **Survives updates.** The index stores anchors instead of hard-coded offsets. The `AntigravityFixWatch` scheduled task checks SHA256 once a minute and re-applies the fix when Antigravity updates.

<br/>

<div align="center">
  <img src="assets/cover_en.png" width="920" alt="Antigravity Fix overview" />
</div>

> [!IMPORTANT]
> This project is not affiliated with Google and does not distribute Antigravity binaries. The utility modifies only your local copy. You are responsible for complying with the service terms and the laws of your jurisdiction. See [License and disclaimer](#license-and-disclaimer).

---

## Requirements

| Component | Requirement |
|---|---|
| OS | Windows 10 or Windows 11 (x64). Other systems can use manual commands with `--exe` |
| Python | 3.10 or newer, available as `py -3` or `python` in `PATH` |
| Antigravity | version 44.9.1 (build 1051944599), `language_server.exe` 256,059,616 bytes |
| Privileges | regular user account. No installer and no administrator rights needed |

No third-party Python packages: standard library only. Nothing else to download.

---

## Quick start

### 1. Get the files

```bat
git clone https://github.com/spidozov/antigravity-fix.git
cd antigravity-fix
```

Or download the ZIP archive (`Code` → `Download ZIP`) and unpack it to a folder without spaces, for example `D:\Tools\antigravity-fix`.

### 2. Run

Double-click **`fix.cmd`**, or from a command prompt:

```bat
fix.cmd
```

The interactive menu opens. For the first run just press **`1`** (Apply fix) and `Enter`.

```text
  --------------------------------------------------------------
   ANTIGRAVITY FIX  v2.0.0  | language_server.exe cleanup
  --------------------------------------------------------------
  File   : C:\Users\<you>\AppData\Local\Programs\antigravity\resources\bin\language_server.exe
  Status : PRISTINE/UNKNOWN   sha256 816aca186560...
  Blocks : 55 indexed, 53 in the safety profile  |  Auto-fix: off
  --------------------------------------------------------------

    [1]  Apply fix (recommended)
    [2]  Show plan without changes (dry-run)
    [3]  Status and block check
    ...
    [0]  Exit
```

### 3. Restart Antigravity

If Antigravity was running during the patch, close it completely (including the tray icon) and start it again. The old `language_server.exe` process keeps using the old file image; the next launch picks up the patched one.

That is it. Optionally enable item **`6`** (auto-fix after updates) to avoid manual runs in the future.

---

## Menu items

| Item | Action | What happens |
|:---:|---|---|
| **1** | Apply fix | Finds every block in the `safety` profile, creates a backup, blanks ranges, runs the `--stamp` check, writes `state.json` and `fix.log` |
| **2** | Plan without changes | `apply --dry-run --verbose`: prints 64 placements and 55 ranges, touches nothing |
| **3** | Status and check | `status --verbose`: state of every block (`intact`, `cut`, `missing`), SHA256, backup presence |
| **4** | Check for updates | `scan`: looks up blocks on the current exe by anchors, reports moved or missing blocks |
| **5** | Restore original | `restore`: brings the file back from `.fix-backups`, keeps a copy of the current file first |
| **6** | Enable auto-fix | Creates the `AntigravityFixWatch` task: run at logon and every minute |
| **7** | Disable auto-fix | Removes the `AntigravityFixWatch` task |
| **8** | Diagnostics and report | `doctor`: Python, exe, index, `--stamp`, backup folder permissions, task, last log line |
| **9** | Backups and logs | Lists backup folder files with sizes and dates |
| **10** | Set language_server path | Saves a custom path to `fix.config.json` if Antigravity lives elsewhere |
| **0** | Exit | Closes the menu |

The menu labels are in Russian, matching the primary audience. Every menu action maps to a CLI command below, so scripts can call the same logic directly.

The path to `language_server.exe` is detected automatically: `%LOCALAPPDATA%\Programs\antigravity\resources\bin\language_server.exe` plus a few common variants. If nothing is found, item 10 lets you point to the file manually.

---

## CLI commands

The menu calls the same commands that are available from a terminal. Useful for scripts and CI.

| Command | Purpose |
|---|---|
| `fix.cmd menu` | Interactive menu (same as running without arguments) |
| `fix.cmd status` | State of the exe and blocks. `--verbose` prints a per-block table, `--json` gives machine-readable output |
| `fix.cmd list` | Index listing: id, category, length, `cut` flag, title |
| `fix.cmd apply` | Cut blocks of the `safety` profile (or a selection via `--only`, `--category`, `--exclude`, `--all`) |
| `fix.cmd apply --dry-run` | Show the plan and exit without writing |
| `fix.cmd scan` | Verify anchors on the current exe. With `--write` updates `index.json` |
| `fix.cmd restore` | Restore the original from the latest pre-patch backup. `--backup <sha256>` picks a specific one |
| `fix.cmd watch` | Single scheduler check: SHA changed? Apply the fix. `--quiet` logs only |
| `fix.cmd doctor` | Full diagnostic: state, exit codes, `--stamp` run |
| `fix.cmd install-task` | Install the auto-fix task. `--interval N` sets minutes (default 1) |
| `fix.cmd uninstall-task` | Remove the auto-fix task |
| `fix.cmd backups` | List the backup folder |
| `fix.cmd --version` | Utility version |

### Examples

```bat
:: Inspect the plan for the current exe
fix.cmd apply --dry-run

:: Apply and list every placement
fix.cmd apply --verbose

:: Cut only selected categories
fix.cmd apply --category policyguardian,proctor

:: Cut a single block
fix.cmd apply --only pg.irreversible_action_auditor

:: Roll back and verify
fix.cmd restore
fix.cmd status -v
fix.cmd doctor
```

### Common options

| Option | Description |
|---|---|
| `--exe <path>` | Path to `language_server.exe` (default: autodetect) |
| `--index <path>` | Path to `index.json` (default: next to `fix.py`) |
| `--backup-dir <dir>` | Backup folder (default: `<exe>.fix-backups`) |
| `--json` | Machine-readable output for `status` and `list` |
| `--no-color` | Disable ANSI colors |

### Exit codes

| Code | Meaning |
|:---:|---|
| `0` | Success, or nothing to change |
| `1` | `status` or `doctor` found problem blocks or a diagnostic error |
| `2` | Exe, index or backup not found |
| `3` | `apply` refused to build a plan because anchors are missing (or `scan` found missing blocks) |
| `4` | A planned range is not plain UTF-8 text, write aborted |
| `5` | Backup or temp file SHA256 mismatch |
| `6` | Write access denied, file locked and replace failed |
| `7` | Post-write hash mismatch, rollback attempted |
| `8` | `--stamp` after the write returned non-zero, file restored from memory automatically |

---

## How it works

<br/>

<div align="center">
  <img src="assets/pipeline_en.png" width="920" alt="Antigravity Fix: six-step pipeline" />
</div>

<br/>

1. **Anchor lookup.** For every block `index.json` stores `anchor` (start), optional `anchor_offset`, `anchor_mode` (`unique` or `all` for multiple copies) and `end_marker` (end). `locate_block()` finds the anchor in the file bytes, then the end marker after it, checks that the range is printable UTF-8 text and computes exact `start` and `length`. No offset assumptions: after an update blocks are found wherever they currently sit.
2. **Plan and range merge.** Placements are sorted and merged into non-overlapping intervals. In build 44.9.1, 64 placements from 53 blocks produce 55 merged ranges. `--dry-run` prints the plan and stops.
3. **Backup.** Before writing, the whole current file is saved to `language_server.exe.fix-backups\<sha256_before>.bin` and the copy hash is verified. If a backup for this SHA already exists, it is not duplicated.
4. **Write.** Spaces `0x20` are written in place within the merged ranges. If the exe is locked by a running process, **rename-replace** kicks in: the new file is written to a temp name, the old exe is renamed to `.fixold.*.tmp`, the new file takes its place, and the old one is removed on a later run once the process exits.
5. **`--stamp` check.** After writing, `language_server.exe --stamp` runs. It is the same Go binary that parses protobuf descriptors at startup. Exit code 0 means descriptors are intact. Any other code: file contents are restored from memory, `state.json` is untouched, the command returns 8.
6. **State and log.** `state.json` gets `source_sha256`, `patched_sha256`, `backup`, `applied` (blocks and ranges), `method`, `bytes_blanked`, and up to 50 history entries. `fix.log` gets a line like `APPLIED blocks=53 ranges=55 bytes=144324 ...`.

For the full algorithm, index format and the protobuf boundary story see [docs/how-it-works.md](docs/how-it-works.md).

---

## What gets cut

The default profile is called `safety`. It contains 53 blocks with 122,285 bytes of text in total. Two more blocks are marked `cut=false` and are informational: they are only cut with explicit `--all`, `--only` or `--category main_prompt`.

<br/>

<div align="center">
  <img src="assets/categories_en.png" width="920" alt="Antigravity Fix: block categories" />
</div>

<br/>

| Category | Blocks | Bytes of text | Contents |
|---|---:|---:|---|
| `policyguardian` | 17 | 60,101 | Runtime Policy Guardian, Destruction and Irreversible-Action auditors (2 copies each), action and scaled-communication rubrics, FS judge, sensitive file access, vet content |
| `proctor` | 11 | 38,980 | Proctor shadow judges (tainted session, external egress, protected write, quarantine, sensitivity leak, exploration alignment), shared rules in two variants, JSON verdict suffixes |
| `autorun` | 1 | 10,891 | Command safety adjudicator deciding whether a shell command outside the sandbox can run without approval |
| `enforcement` | 20 | 7,309 | Rules and denial messages: CAPTCHA, anti-bot, core safety principles, policy denial, vet_destruction and vet_irreversible |
| `pacing` | 1 | 2,945 | Runtime pacing supervisor |
| `agent_monitoring` | 3 | 2,059 | Safety rater for Jetski trajectories and the monitor block message |
| **Total** | **53** | **122,285** | **64 placements → 55 ranges → 144,324 bytes blanked** |

The index also keeps 2 informational blocks (`en.host_facts_boundary`, `en.identity_prompt`) and the `retired_in_44_9_1` list of 31 identifiers: blocks from earlier builds that disappeared from the 44.9.1 binary (25 Remy/Mango product policies, 4 monitoring configs, the old Policy Guardian system prompt and the old FS-adjudicator paragraph).

---

## Rollback and checks

<br/>

<div align="center">
  <img src="assets/safety_en.png" width="920" alt="Antigravity Fix: backup, dry-run, --stamp, restore" />
</div>

<br/>

- **`--dry-run`** prints every placement (`id`, offset, length) and never opens the file for writing.
- **Backup** is created before the first write and verified by SHA256. Backups referenced by `state.json` or history are never deleted; pruning only removes stale `.pre-restore.bin` copies.
- **Automatic rollback.** If `--stamp` returns non-zero after writing, or the file hash does not match the expected value, the original is restored from memory and the command exits with code 7 or 8.
- **`restore`** works even while Antigravity is open: if the file is busy, rename-replace is used. The current file is saved as `<sha>.pre-restore.bin` before replacing.
- **`doctor`** checks Python, exe presence, index build match, block state, `--stamp`, backup folder writability, the scheduled task and the last log line.

---

## Auto-fix after updates

Menu item **6** or `fix.cmd install-task` creates the **`AntigravityFixWatch`** scheduled task:

- runs at logon with a 20 second delay and repeats every **N minutes** (default 1);
- runs hidden via `pythonw.exe`, no console window;
- action: `fix.py watch --exe <path> --quiet`;
- if SHA256 equals the patched hash, it exits immediately;
- if the file changed (Antigravity update or another patcher rewrote it), `apply` runs with the `safety` profile;
- if Antigravity is running and the file is locked, rename-replace is used: the live process keeps the old image, the next launch loads the new one;
- if some anchors are missing (Google changed the text), nothing is written, `fix.log` records `apply refused: ...`, and the task retries in a minute;
- after a manual `restore`, the watcher leaves that build alone until a new build arrives or you run `apply` manually.

Control:

```bat
fix.cmd install-task
fix.cmd install-task --interval 5
fix.cmd uninstall-task
```

Log: `language_server.exe.fix-backups\fix.log`.

State: `language_server.exe.fix-backups\state.json`.

---

## Updating the index for a new Antigravity release

When Google ships a new Antigravity build, there are three scenarios.

**1. Texts are the same, only moved.** Regular `apply` already finds blocks by anchors. To refresh stored offsets and SHA in `index.json`:

```bat
fix.cmd scan --write
```

**2. Some blocks disappeared or were added.** Edit `SPECS` in `tools/make_index.py`: each block has `id`, `category`, `title`, `cut`, `anchor`, `anchor_offset`, `anchor_mode`, `end_marker`, `length` (hint), `source`, `note`. Then rebuild the index against an **unpatched** exe (fresh after update or a pre-patch backup):

```bat
python tools\make_index.py language_server.exe
python tools\make_index.py "%LOCALAPPDATA%\Programs\antigravity\resources\bin\language_server.exe.fix-backups\<sha>.bin"
```

**3. Boundaries changed next to protobuf descriptors.** Prompt texts sit in `.rdata` right next to raw protobuf descriptors that start with byte `0x0a` (the `name` field tag of `FileDescriptorProto`). If an `end_marker` swallows that byte, the Go runtime panics at startup with `panic: slice bounds out of range` in `filedesc.(*File).unmarshalSeed`, and Antigravity shows `Startup failed: Language server exited unexpectedly`. Version 2.0.0 runs `--stamp` after every `apply`, so such an error is rolled back immediately and never stays on disk. When editing the index by hand, verify with:

```bat
fix.cmd doctor
```

Step-by-step guide: [docs/updating.md](docs/updating.md).

---

## Settings and environment

| What | Where | Notes |
|---|---|---|
| Exe path | `--exe`, `AG_FIX_EXE`, `ANTIGRAVITY_LS_EXE`, `fix.config.json`, autodetect | Priority in that order |
| `fix.config.json` | next to `fix.py` | Created by menu item 10, not tracked in git |
| Backup folder | `--backup-dir` | Default: `<exe>.fix-backups` next to the binary |
| Index | `--index` | Default: `index.json` next to `fix.py` |
| Colors | `NO_COLOR=1`, `--no-color` | Disabled automatically when output is redirected |
| Auto-fix | `fix.cmd install-task`, `uninstall-task` | Windows Task Scheduler task |

---

## Current build

| Parameter | Value |
|---|---|
| Antigravity version | 44.9.1, changelist 1051944599 |
| Build date | 2026-12-24 04:44:10 +0300 MSK |
| `language_server.exe` (original) | 256,059,616 bytes |
| Original SHA256 | `816aca186560fe70c63ede66c4625794b1168f1ceef58578b6e3fa6124174b0a` |
| Patched SHA256 | `46385ad74cfe1f3aa2032e0820684ff80e501e4994e9f5242c8490025ceea18f` |
| Index | 55 blocks (53 `cut=true`, 2 info), 122,285 bytes of text |
| Plan | 64 placements → 55 ranges, 144,324 bytes blanked |
| Check | `language_server.exe --stamp` exits with code 0 |

Verify your file against these values:

```bat
fix.cmd status
fix.cmd doctor
```

---

## Compatibility

- **Windows 10 / 11 x64:** full support, including Task Scheduler and `--stamp`.
- **Other OS:** the core (`fix.py`) is cross-platform Python and accepts `--exe` and `--backup-dir`, but `install-task` and automatic `--stamp` are Windows-only. Linux and macOS paths are present in the candidate list; those systems will need their own index built with `make_index.py`.
- **Antigravity versions:** the repository index targets 44.9.1. For other versions run `fix.cmd scan` and inspect the blocks reported as missing.

---

## FAQ

<details>
<summary><b>Is it safe for my computer and account?</b></summary>
<p>
The utility makes no network calls, downloads no third-party binaries, does not read tokens and sends no data. It opens one local file, saves a copy and replaces text ranges with spaces. All Python code is in this repository and can be read line by line. It does not touch your Google account. Keep in mind that modifying client files may conflict with the service terms, so the decision to use it is yours.
</p>
</details>

<details>
<summary><b>Do I need a VPN or server access?</b></summary>
<p>
No. The utility works fully offline. It does not lift regional restrictions (separate projects exist for that) and does not change network settings.
</p>
</details>

<details>
<summary><b>Which Python version should I install?</b></summary>
<p>
Python 3.10 or newer from python.org is fine. During installation tick "Add python.exe to PATH". No third-party packages are needed.
</p>
</details>

<details>
<summary><b>Antigravity is installed elsewhere, autodetect cannot find the exe.</b></summary>
<p>
Run <code>fix.cmd</code>, choose item <b>10</b> and point to <code>language_server.exe</code> (the <code>resources\bin</code> folder also works). The path is stored in <code>fix.config.json</code>. For one-off runs use <code>--exe</code> or the <code>AG_FIX_EXE</code> environment variable.
</p>
</details>

<details>
<summary><b>After applying, Antigravity says: Startup failed: Language server exited unexpectedly.</b></summary>
<p>
That symptom means protobuf descriptors were damaged: the patch swallowed a 0x0a byte beyond the prompt text. In version 2.0.0 a regular <code>apply</code> cannot leave the file in that state, because <code>--stamp</code> runs after writing and rolls back automatically. If the error still appears, run <code>fix.cmd restore</code>, then <code>fix.cmd doctor</code> and paste the output into an issue.
</p>
</details>

<details>
<summary><b>Antigravity updated and the fix stopped working.</b></summary>
<p>
Run <code>fix.cmd scan</code>. If all blocks are reported as <code>OK</code> or <code>CHANGED</code>, run <code>fix.cmd scan --write</code> and then <code>apply</code>. If <code>MISSING</code> entries appear, the texts changed in the new build: update <code>SPECS</code> in <code>tools/make_index.py</code> and rebuild the index.
</p>
</details>

<details>
<summary><b>How is it different from antigravity-bypass-russia and similar projects?</b></summary>
<p>
Those projects solve a network problem: they bypass regional restrictions with a DNS relay and a country-check patch. Antigravity Fix does something else: it removes embedded text instructions from <code>language_server.exe</code>. They can coexist. When an external patcher rewrites the exe, the watcher notices the SHA256 change and re-applies the cut blocks within a minute. See <a href="docs/faq.md">docs/faq.md</a> for coexistence details.
</p>
</details>

<details>
<summary><b>Why Python and not Rust or a standalone exe?</b></summary>
<p>
A Python script can be audited without decompilation, needs no compiler and works on any Windows with Python 3.10+. The anchor lookup and range writing logic is a few hundred lines. If a single-file build without dependencies is needed later, PyInstaller can produce one, but source auditability makes this layout preferable today.
</p>
</details>

<details>
<summary><b>Where are backups stored and can I delete them?</b></summary>
<p>
In <code>language_server.exe.fix-backups</code> next to the exe: <code>&lt;sha256&gt;.bin</code> files around 256 MB each, <code>state.json</code>, <code>fix.log</code>. You may delete them manually, but then <code>restore</code> is no longer possible for that build. The tool itself prunes only stale <code>.pre-restore.bin</code> copies and never removes backups referenced by state.
</p>
</details>

<details>
<summary><b>Can I cut only some blocks?</b></summary>
<p>
Yes: <code>fix.cmd apply --category proctor</code>, <code>--only id1,id2</code> or <code>--exclude id|category</code>. Full identifier list: <code>fix.cmd list</code> or <code>docs/cli.md</code>.
</p>
</details>

---

## Repository layout

```text
antigravity-fix/
├─ fix.cmd                     launcher for cmd.exe (menu + commands)
├─ fix.py                      engine and CLI (Python 3.10+, stdlib only)
├─ fix_api.py                  API (BYOM) CLI and interactive section
├─ api_byom/                   self-contained vault, presets, catalog, gateway tools and relay
├─ presets/                    provider presets (plusvibe, closedai placeholder, openai, ...)
├─ tests/                      offline unittest suites (core and API)
├─ index.json                  index of 55 blocks for build 44.9.1
├─ fix.config.json             created locally, not tracked in git
├─ tools/
│  ├─ make_index.py            builds index.json from SPECS (anchors, end markers, cut)
│  └─ render_infographics.py   renders infographics with Pillow (Onest + ClosedAI Text 1.004 + Consolas)
├─ assets/                     icon.png, 1600x900 infographics (RU + *_en English set), Onest and ClosedAI Text fonts, ClosedAI logo
├─ docs/                       detailed articles and CHANGELOG
├─ .github/ISSUE_TEMPLATE/     issue forms
├─ README.md                   English
├─ README.ru.md                Russian
├─ README.es.md                Spanish
├─ README.zh.md                Chinese
├─ CHANGELOG.md
├─ LICENSE                     MIT (Copyright (c) 2026 ClosedAI (spidozov))
├─ THIRD_PARTY_NOTICES.md      fonts, vendored JS and trademark notices
├─ docs/legal.md               legal notice: ToS, liability, takedown contact
└─ .gitignore                  backups, logs and state are never committed
```

---

## Documentation

- [docs/how-it-works.md](docs/how-it-works.md): lookup algorithm, index format, range merging, protobuf boundaries, rename-replace.
- [docs/cli.md](docs/cli.md): every command and option with examples, exit codes, JSON output.
- [docs/api.md](docs/api.md): API (BYOM) guide: architecture, vault, providers and models, dynamic relay, restart helper, troubleshooting and security.
- [docs/updating.md](docs/updating.md): what to do after an Antigravity update, how to add or remove a block in `SPECS`.
- [docs/faq.md](docs/faq.md): common questions, coexistence with other patchers, safety notes.
- [docs/legal.md](docs/legal.md): license, third-party components, ToS and compliance notes, takedown contact.
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md): fonts (Onest OFL 1.1, ClosedAI Text), design-v2 vendored libraries, trademarks.
- [CHANGELOG.md](CHANGELOG.md): version history.

---

---

<div align="center">

<img src="assets/closedai-mark-colorful.png" width="56" height="56" alt="ClosedAI" />

### A ClosedAI project

Telegram channel: [@closedai_news](https://t.me/closedai_news) · Bot: [@closed_aibot](https://t.me/closed_aibot)

</div>

## License and disclaimer

- Code is released under the **[MIT License](LICENSE)**, Copyright (c) 2026 ClosedAI (spidozov).
- This project is not affiliated with or endorsed by Google. Google, Antigravity, Gemini and any other trademarks belong to their respective owners.
- Antigravity binaries are not distributed in this repository. The utility modifies only the local copy on your machine.
- Third-party components (Onest font under SIL OFL 1.1, the proprietary ClosedAI Text brand font, and vendored JavaScript libraries in `design-v2/`) are listed in **[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)**. The full notice, including compliance and takedown contact, is in **[docs/legal.md](docs/legal.md)**.
- The project is provided for research, debugging and compatibility purposes. Modifying third-party software may violate its terms of service or local law (including anti-circumvention rules); you use it at your own risk and are responsible for complying with the service terms and the laws of your jurisdiction.
- The author is not liable for account restrictions, data loss, failures after updates or any other consequences. Keep backups before applying (the utility does this automatically).


## API (BYOM)

Antigravity Fix includes a built-in, self-contained `api` section powered by stock `agy-byom` (`127.0.0.1:24180`) and a dynamic loopback proxy relay (`127.0.0.1:24181`). It does not patch Antigravity binaries for API routing.

```bat
fix.cmd api status --json
fix.cmd api setup --provider plusvibe --key-env PLUSVIBE_API_KEY
fix.cmd api providers list
fix.cmd api models --provider plusvibe
fix.cmd api relay install
fix.cmd api relay status
fix.cmd api verify
fix.cmd api restart
fix.cmd api uninstall
```

- Dynamic relay (`127.0.0.1:24181`) auto-detects live local SOCKS5/HTTP VPN upstreams and falls back to `direct` when no VPN client is running. `api relay install` keeps a managed relay running and automatically replaces a legacy or foreign relay on the port; add `--restart` to force a restart of a running standalone relay.
- `api restart` closes Antigravity politely, waits until `Antigravity` and `language_server` have exited, then reopens it through `launch-antigravity.cmd` with `AG_LS_PROXY` pointing at the relay. It asks for one UAC confirmation when `fix.cmd` is not elevated.
- Vault writes (`config.json`) are atomic and always create `config.json.bak-YYYYmmdd-HHMMSS` backups; API keys are always masked in CLI and JSON output.
- Interactive menu item `[11] API (BYOM)` exposes all actions from `fix.cmd`.
- Full reference, architecture, troubleshooting and security notes: [docs/api.md](docs/api.md).

A ClosedAI project. MIT © 2026 ClosedAI (spidozov).
