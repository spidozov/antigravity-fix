# Updating the index for a new Antigravity release

Antigravity ships a new `language_server.exe` every few weeks. The utility separates three concerns:

1. **Runtime lookup** uses anchors, so shifted offsets fix themselves.
2. **Bookkeeping** (`offset`, `length`, `sha256`, `generated_for`) lives in `index.json` and can be refreshed with `scan --write`.
3. **The block list itself** (which texts exist and how they start or end) lives in `SPECS` inside `tools/make_index.py`.

## Step 0: capture the unpatched binary

The generator must run against an **unpatched** exe. Either copy the fresh `language_server.exe` before applying the fix, or use the pre-patch backup that was saved automatically:

```bat
copy "%LOCALAPPDATA%\Programs\antigravity\resources\bin\language_server.exe" "%TEMP%\ls-unpatched.exe"
fix.cmd backups
```

The backup folder is `language_server.exe.fix-backups` next to the exe and stores `<sha256>.bin` files.

Record the new build details:

```bat
"%LOCALAPPDATA%\Programs\antigravity\resources\bin\language_server.exe" --stamp
certutil -hashfile "%TEMP%\ls-unpatched.exe" SHA256
```

## Step 1: see what changed

```bat
fix.cmd scan --exe "%TEMP%\ls-unpatched.exe"
```

Possible output lines:

- `OK` means the anchor, end marker and byte range still match the index.
- `CHANGED` means the block was found but its offset, length or hash differs. This is normal after a rebuild.
- `AMBIG` means a formerly unique anchor now appears several times. The tool suggests `anchor_mode=all`.
- `CUT` means the region is already blank (you passed a patched file, or a block was already removed).
- `MISSING` means the anchor was not found or the located range failed the text check. This requires editing `SPECS`.

## Step 2: only offsets or hashes changed

If there are no `MISSING` lines:

```bat
fix.cmd scan --exe "%TEMP%\ls-unpatched.exe" --write
```

This updates `offset`, `length`, `sha256`, `generated_at` and `generated_for` in `index.json` and keeps a copy of the previous file as `index.json.bak`. Then apply against the live exe and run the check:

```bat
fix.cmd apply
fix.cmd doctor
```

## Step 3: edit SPECS for missing or new blocks

Open `tools/make_index.py` and edit the `SPECS` list. Every entry is a dictionary:

```python
{
    'id': 'pg.example_block',
    'category': 'policyguardian',
    'title': 'Short human-readable title',
    'cut': True,
    'anchor': 'Exact first characters of the block, including line breaks',
    'anchor_offset': 0,
    'anchor_mode': 'unique',          # or 'all' for several copies
    'end_marker': 'Exact last characters of the block',
    'length': 1234,                   # hint; generator recomputes it
    'source': 'where it comes from in the Go binary',
    'note': 'one line description',
}
```

How to choose anchor and end marker:

- **Anchor** should be the first 40+ characters of the block, or a whole short block. It must be unique unless you deliberately set `anchor_mode` to `all`. Include exact punctuation and line breaks. Copy it from the binary, not from a rendered prompt.
- **End marker** should be the last stable characters of the block. Do not include trailing newlines that could belong to the next protobuf descriptor (see Step 5).
- **anchor_offset** is needed only when the anchor is a short internal marker that sits `N` bytes after the real start of the block (for example shared rule headers). Most blocks use 0.
- **anchor_mode=all** is for text duplicated in several places: the auditor prompts, JSON suffix A, the CAPTCHA sentence. All copies are cut; `code` that shares a prefix is filtered by near-length matching.
- **cut=False** marks an informational block that is only cut with `--all`, `--only` or `--category main_prompt`.

Searching the fresh binary for a block:

```bat
python -c "data=open(r'%TEMP%\ls-unpatched.exe','rb').read(); print(data.count(b'you are looking for'))"
```

Or use any hex/strings tool that can show offsets.

## Step 4: rebuild the index

```bat
python tools\make_index.py "%TEMP%\ls-unpatched.exe"
```

The script loads `fix.py` from the repository root, locates every spec with strict lookup, recomputes `offset`, `length`, `sha256` from the first placement, stores `generated_for` with size and SHA256, and writes `index.json`. Duplicate ids raise an error. Any missing anchor raises `ValueError: <id>: anchor not found on this binary` and the file is not written.

The output ends with a line similar to:

```text
wrote D:\Projects\antigravity-fix\index.json: 55 blocks, cuttable=53 (122285 bytes), info=2
exe sha256: 816aca186560fe70c63ede66c4625794b1168f1ceef58578b6e3fa6124174b0a
```

Sanity checks before publishing:

```bat
fix.cmd list --cut-only
fix.cmd status --exe "%TEMP%\ls-unpatched.exe"
```

`status` on the unpatched file should show every block as `intact`.

## Step 5: protobuf boundary audit

Text blocks are packed next to raw `FileDescriptorProto` data. A descriptor begins with `0x0a` (tag for field `name`), followed by a length byte and the `.proto` name. An `end_marker` that includes the newline before that tag will cause the patch to overwrite `0x0a` with a space, which breaks descriptor parsing at runtime:

```text
panic: runtime error: slice bounds out of range [-4:]
.../filedesc.(*File).unmarshalSeed
```

Run a quick audit after rebuilding. It checks every cut block's tail and the bytes that follow:

```python
import json, re, sys
sys.path.insert(0, r"D:\Projects\antigravity-fix")
import fix

exe = r"path\to\unpatched\language_server.exe"
data = open(exe, "rb").read()
index = json.load(open(r"D:\Projects\antigravity-fix\index.json", encoding="utf-8"))
pat = re.compile(rb"([A-Za-z0-9_./-]+\.proto)")
bad = []
for block in index["blocks"]:
    if not block.get("cut"):
        continue
    for loc in fix.locate_block(data, block, strict=True):
        end = loc.start + loc.length
        nxt = data[end:end + 200]
        m = pat.match(nxt, 1)
        # next bytes look like: <length><name>.proto
        if m and 8 <= nxt[0] <= 100 and m.start(1) == 1 and len(m.group(1)) == nxt[0]:
            bad.append((block["id"], hex(loc.start), nxt[:48]))
print("suspect boundaries:", bad)
assert not bad
```

If a suspect appears, trim the trailing `\n` from that block's `end_marker`, rebuild the index and run the audit again. An intact boundary starts with `0x0a` followed by the name length and name, so the check above stays silent.

The real end-to-end test is always the binary itself:

```bat
copy "%TEMP%\ls-unpatched.exe" "%TEMP%\ls-test.exe"
fix.cmd apply --exe "%TEMP%\ls-test.exe"
"%TEMP%\ls-test.exe" --stamp
echo exit code: %errorlevel%
```

Do not patch the live file until `--stamp` prints the build date and exits with code 0 on the test copy.

## Step 6: apply and verify on the live installation

```bat
fix.cmd apply --dry-run
fix.cmd apply
fix.cmd status
fix.cmd doctor
```

`apply` repeats the `--stamp` check itself and rolls back automatically if it fails (exit code 8). `doctor` additionally checks the index build hash, backups, scheduled task and logs.

If the file is locked by running Antigravity, `apply` uses rename-replace. Restart Antigravity completely so the new process loads the new file.

## Step 7: commit and release

1. Update the version table in all README files (`README.md`, `README.ru.md`, `README.es.md`, `README.zh.md`) and the "Current build" section.
2. Add an entry to `CHANGELOG.md`.
3. Commit `index.json`, `tools/make_index.py` and docs.
4. Tag the release. No Antigravity binaries are added to the repository; backups, logs, `state.json` and `fix.config.json` are ignored by `.gitignore`.

## Rollback during development

If a new index does not work and you already applied it:

```bat
fix.cmd restore
git checkout -- index.json tools/make_index.py
fix.cmd status
```

`restore` returns the pre-patch binary from `.fix-backups`. If Antigravity is currently open, close it before or restart it after the restore so the old process does not keep the broken image mapped.

---

ClosedAI project. Telegram channel: [@closedai_news](https://t.me/closedai_news). Bot: [@closed_aibot](https://t.me/closed_aibot).
