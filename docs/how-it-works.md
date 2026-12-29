# How Antigravity Fix works

This document explains the internals: what is stored in `index.json`, how blocks are located, how bytes are rewritten, which checks protect the file, and why block boundaries must respect protobuf descriptors.

## 1. What lives inside language_server.exe

`language_server.exe` is a Go binary. Prompt texts and policy messages are embedded as plain UTF-8 string literals in the read-only data section. They sit close to other static data, including raw protobuf `FileDescriptorProto` blobs.

The utility never disassembles code and never changes the PE layout. It works on raw file bytes:

- finds a block by its `anchor` and `end_marker`;
- verifies that the located range is printable UTF-8 text;
- replaces that byte range with `0x20` spaces.

The file size stays identical, so every virtual address, section offset and relative reference remains valid. Code that points at the text now reads a run of spaces.

## 2. Block model in index.json

Top-level fields:

| Field | Meaning |
|---|---|
| `schema` | Index format version, currently `1` |
| `name` | Human-readable index name |
| `generated_at` | UTC timestamp of the last rebuild |
| `generated_for` | `{ path, size, sha256 }` of the unpatched binary the index was built from |
| `default_profile` | `safety` |
| `profiles` | Profile descriptions (`safety`, `all`) |
| `retired_in_44_9_1` | Identifiers that existed in older builds and are gone from 44.9.1 |
| `blocks` | Array of block descriptors |

Per-block fields:

| Field | Meaning |
|---|---|
| `id` | Stable identifier such as `pg.destruction_auditor` |
| `category` | `policyguardian`, `proctor`, `autorun`, `enforcement`, `pacing`, `agent_monitoring`, `main_prompt` |
| `title` | Short human-readable title |
| `offset` | Byte offset in the unpatched build (informational, refreshed by `scan --write`) |
| `length` | Length hint in bytes; the located length can differ slightly if `end_marker` moved |
| `sha256` | SHA256 of the original block bytes |
| `anchor` | Exact UTF-8 substring where the block starts (or sits inside, see `anchor_offset`) |
| `anchor_offset` | Bytes between the anchor start and the block start (0 for most blocks) |
| `anchor_mode` | `unique` (error if more than one match) or `all` (every match is a placement) |
| `end_marker` | Exact UTF-8 substring that ends the block |
| `cut` | Included in the default `safety` profile |
| `source` | Where in the Go binary the string comes from (for maintainers) |
| `note` | Short description |

The index intentionally contains no `preview` field and no local absolute paths.

## 3. Locating a block

`locate_block(data, block, strict=True)` in `fix.py` does the following:

1. Encodes `anchor`, `end_marker` as UTF-8 and finds all anchor positions with `bytes.find`.
2. For each anchor position, computes `start = pos - anchor_offset`. Negative starts are skipped.
3. Full-block case: if `anchor_offset == 0` and `len(anchor) >= length`, it checks whether the region `data[start:start+len(anchor)]` ends with `end_marker` and is plain text. Used for short unique strings.
4. General case: searches for `end_marker` starting at `pos + len(anchor)` and up to `start + 2*length + 65536`. The block ends right after the marker. If the marker is missing and `strict` is off, the old `length` is tried as a fallback.
5. Validates the range with `is_text_block`: no NUL bytes, valid UTF-8, at least 95 percent printable characters (newlines, tabs and carriage returns allowed).
6. Applies `anchor_mode`:
   - `unique`: more than one anchor match raises `LocateError("anchor is ambiguous: N occurrences")`;
   - `all`: every match becomes a placement, and if several differ wildly in length, copies within a tolerance of `max(64, length/20)` bytes are preferred. This handles shared prefixes where a short prompt and a longer prompt start with the same sentence.

Because offsets are recomputed on every run, an Antigravity update that only shifts bytes requires no index change. Only moved text changes the saved `offset`/`sha256`, which `scan --write` refreshes.

## 4. Building and merging ranges

Selected blocks are located in the original bytes. Placements whose range is already all spaces are skipped. The rest are sorted by offset and merged when the next start is less than or equal to the current end. In build 44.9.1:

- 53 blocks in the `safety` profile;
- 64 placements (some blocks appear in several copies);
- 55 merged ranges;
- 144,324 bytes replaced with spaces.

Before writing, every merged range must pass `is_text_block` again. If a range contains binary data, `apply` aborts with exit code 4.

## 5. Backup, state and log

Paths default to `language_server.exe.fix-backups\` next to the exe.

- `<sha256_before>.bin`: full copy of the file before patching. Created once per SHA and verified against the original hash by reading the copy back.
- `state.json`: written atomically through a `.tmp` file. Important fields:

```json
{
  "schema": 1,
  "tool": "antigravity-fix",
  "tool_version": "2.0.0",
  "exe": "C:\\...\\language_server.exe",
  "index_sha256": "...",
  "source_sha256": "816aca...",
  "patched_sha256": "46385a...",
  "backup": "816aca....bin",
  "method": "in-place",
  "bytes_blanked": 144324,
  "applied": [{"id": "am.monitor_prompt", "ranges": [{"offset": 85435256, "length": 745}]}],
  "history": []
}
```

- `fix.log`: append-only lines with UTC timestamps: `APPLIED blocks=... ranges=... bytes=... <before> -> <after>`, `RESTORED ...`, watcher events, refusal reasons.
- `<sha256>.pre-restore.bin`: copies of the current file created before `restore` and before a rename-replace rollback. Stale copies are pruned; backups referenced by `state.json` or `history` are never removed.

## 6. Writing the patched file

Two paths are used:

**In-place.** The file is opened with `r+b`, each merged range is overwritten with spaces, then flushed and fsynced. Works when no process holds the exe open for writing.

**Rename-replace.** If `open(..., "r+b")` fails with `PermissionError`, the expected patched bytes are built in memory:

1. Written to `language_server.exe.fixnew.tmp` and fsynced.
2. The temp file hash is checked against the expected SHA256.
3. The current `language_server.exe` is renamed to `language_server.exe.fixold.<unix_ts>.tmp`.
4. The temp file is renamed to `language_server.exe`.
5. If step 4 fails, the old file is renamed back.
6. The old image cannot be deleted while the running process maps it; it is removed on a later run by `cleanup_stale()`.

A process that is already running keeps executing the old image; the next Antigravity launch loads the patched one.

After either path, the written file is hashed and compared with the expected SHA256. Mismatch triggers a rollback and exit code 7.

## 7. Post-apply check and automatic rollback

Version 2.0.0 runs:

```bat
language_server.exe --stamp
```

`--stamp` initializes the Go runtime and unmarshals embedded protobuf descriptors, then prints the build date and changelist. It is a fast end-to-end integrity check of everything that shares `.rdata` with the cut blocks.

- Exit code 0: the patch is accepted, `state.json` is written, `fix.log` gets `APPLIED`.
- Any other code (including a crash with a panic in `filedesc.(*File).unmarshalSeed`): the original bytes are restored from memory, `state.json` is not updated, the command returns exit code 8. The check can be skipped with `--no-verify`, but that is not recommended.

## 8. The protobuf boundary problem

Prompt strings are stored immediately before raw `FileDescriptorProto` data. A descriptor starts with tag byte `0x0a` (field 1, `name`, wire type 2), then a length byte, then an ASCII name such as `privacy/data_governance/att...`.

If an `end_marker` includes the trailing `\n` that directly precedes such a descriptor, the patch overwrites `0x0a` with a space. At startup the Go protobuf runtime reads a wrong tag and panics:

```text
panic: runtime error: slice bounds out of range [-4:]
google3/.../filedesc.(*File).unmarshalSeed
```

Antigravity then reports `Startup failed: Language server exited unexpectedly (code=2, signal=null)`.

Rules that keep boundaries safe:

- an `end_marker` must end at the last printable character of the prompt, never include a newline that belongs to the next descriptor;
- a block must not be anchored on a string that appears inside another block unless `anchor_mode` and length filtering are intentional;
- every index or generator change must be checked with `language_server.exe --stamp`, which `doctor` does;
- `apply` itself refuses to finish when `--stamp` fails.

`tools/make_index.py` builds all 53 cut blocks from `SPECS`, and the shipped index was validated this way: 55 blocks, 64 placements, 55 ranges, 144,324 bytes, `--stamp` exit 0.

## 9. Watcher flow

`fix.py watch --exe <path> --quiet` is a single idempotent pass:

1. If the exe is missing, log and stop.
2. Clean stale `.fixold.*` leftovers.
3. Compute the current SHA256.
4. If it equals `state.patched_sha256`, exit 0.
5. If it equals `state.restored_sha256`, exit 0 (the user intentionally restored this build; wait for an update).
6. Otherwise log `watch: change detected` and run `apply` with the same arguments.
7. On success log `watch: applied OK`; on failure log `watch: apply failed rc=N`. Results 3, 6 and 8 are returned to the scheduler for visibility, other errors are logged and swallowed so a scheduler pass never shows a crash dialog.

`install-task` registers a Windows Task Scheduler job that runs `pythonw.exe fix.py watch --exe <path> --quiet` at logon (20 second delay) and every N minutes. `pythonw` keeps the window hidden.

## 10. Restore

`restore` reads `state.source_sha256` (or `--backup <sha256>`), checks that the backup file hash matches, saves the current file as `<current>.pre-restore.bin`, then copies the backup over the exe. If the exe is locked by a running Antigravity, the copy is done through rename-replace. State is updated with `restored_sha256`, so the watcher leaves this build alone until a new one appears.

---

ClosedAI project. Telegram channel: [@closedai_news](https://t.me/closedai_news). Bot: [@closed_aibot](https://t.me/closed_aibot).
