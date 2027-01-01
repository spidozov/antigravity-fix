# -*- coding: utf-8 -*-
"""Antigravity Fix: language_server.exe instruction-block cleanup utility.

Finds embedded prompt/policy text blocks in language_server.exe by anchors,
blanks their byte ranges with spaces (0x20), keeps a verified backup, supports
restore and automatic re-apply after Antigravity updates.

Run without arguments (or `fix.cmd menu`) for the interactive menu.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

VERSION = "2.0.0"
TOOL_NAME = "Antigravity Fix"
HERE = Path(__file__).resolve().parent
DEFAULT_INDEX = HERE / "index.json"
CONFIG_PATH = HERE / "fix.config.json"
TASK_NAME = "AntigravityFixWatch"
SPACE = 0x20
IS_WINDOWS = os.name == "nt"


# ----------------------------------------------------------------------------- console / colors
COLOR_CODES = {
    "reset": "\033[0m", "bold": "\033[1m", "dim": "\033[2m",
    "red": "\033[31m", "green": "\033[32m", "yellow": "\033[33m",
    "blue": "\033[34m", "magenta": "\033[35m", "cyan": "\033[36m",
    "white": "\033[97m", "gray": "\033[90m",
}


class _Style:
    enabled = False


S = _Style()


def c(text: str, *names: str) -> str:
    if not S.enabled or not names:
        return text
    pre = "".join(COLOR_CODES.get(n, "") for n in names)
    return pre + text + COLOR_CODES["reset"]


def setup_console():
    for stream in (sys.stdout, sys.stderr):
        try:
            if not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors="replace")
            else:
                stream.reconfigure(errors="replace")
        except Exception:
            pass
    if IS_WINDOWS and sys.stdout.isatty():
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
            mode = ctypes.c_uint32()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                kernel32.SetConsoleMode(handle, mode.value | 0x0004)
        except Exception:
            pass


def color_enabled(args=None) -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if args is not None and getattr(args, "no_color", False):
        return False
    try:
        return bool(sys.stdout.isatty())
    except Exception:
        return False


# ----------------------------------------------------------------------------- io helpers
def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(8 * 1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def emit(msg="", quiet=False):
    if not quiet:
        print(msg, flush=True)


def log_line(backup_dir: Path, msg: str):
    try:
        backup_dir.mkdir(parents=True, exist_ok=True)
        with open(backup_dir / "fix.log", "a", encoding="utf-8") as f:
            f.write(f"[{now_iso()}] {msg}\n")
    except Exception:
        pass


def backup_dir_for(exe: Path, override) -> Path:
    if override:
        return Path(override)
    return exe.with_name(exe.name + ".fix-backups")


def load_state(backup_dir: Path) -> dict | None:
    p = backup_dir / "state.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def save_state(backup_dir: Path, state: dict):
    backup_dir.mkdir(parents=True, exist_ok=True)
    p = backup_dir / "state.json"
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def load_index(path: Path) -> dict:
    if not path.exists():
        raise SystemExit(f"index not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def is_text_block(buf: bytes) -> bool:
    if not buf or b"\x00" in buf:
        return False
    try:
        t = buf.decode("utf-8")
    except UnicodeDecodeError:
        return False
    good = sum(1 for ch in t if ch.isprintable() or ch in "\n\r\t")
    return good / len(t) >= 0.95


# ----------------------------------------------------------------------------- exe / config discovery
def _candidate_exes():
    env = os.environ.get("AG_FIX_EXE") or os.environ.get("ANTIGRAVITY_LS_EXE")
    if env:
        yield Path(env).expanduser()
    local = os.environ.get("LOCALAPPDATA") or ""
    home = Path.home()
    bases = []
    if local:
        bases.append(Path(local) / "Programs")
    bases.append(home / "AppData" / "Local" / "Programs")
    for base in bases:
        for app in ("antigravity", "Antigravity"):
            yield base / app / "resources" / "bin" / "language_server.exe"
            yield base / app / "resources" / "bin" / "language_server"
    prog = os.environ.get("PROGRAMFILES") or ""
    if prog:
        yield Path(prog) / "Antigravity" / "resources" / "bin" / "language_server.exe"
    yield Path("/Applications/Antigravity.app/Contents/Resources/bin/language_server")
    yield home / ".local" / "share" / "antigravity" / "resources" / "bin" / "language_server"


def load_config() -> dict:
    try:
        if CONFIG_PATH.exists():
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def save_config(cfg: dict):
    try:
        CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    except Exception:
        pass


def resolve_exe(explicit=None) -> Path:
    """Pick the language_server path: --exe > $AG_FIX_EXE > fix.config.json > autodetect."""
    if explicit:
        return Path(explicit).expanduser()
    cfg = load_config()
    if cfg.get("exe"):
        return Path(cfg["exe"]).expanduser()
    cands = list(_candidate_exes())
    for cand in cands:
        try:
            if cand.exists():
                return cand
        except OSError:
            continue
    return cands[0] if cands else Path("language_server.exe")


# ----------------------------------------------------------------------------- block location
class Located:
    __slots__ = ("start", "length", "marker_found", "exact")

    def __init__(self, start, length, marker_found, exact=False):
        self.start = start
        self.length = length
        self.marker_found = marker_found
        self.exact = exact

    def __repr__(self):
        return f"Located({self.start:#x},{self.length},marker={self.marker_found},exact={self.exact})"


class LocateError(Exception):
    pass


def _find_all(data: bytes, needle: bytes) -> list[int]:
    out = []
    i = data.find(needle)
    while i != -1:
        out.append(i)
        i = data.find(needle, i + 1)
    return out


def locate_block(data: bytes, blk: dict, strict: bool = True) -> list[Located]:
    """Return placements of a block in data. May raise LocateError on ambiguity."""
    anchor = blk["anchor"].encode("utf-8")
    aoff = int(blk.get("anchor_offset", 0))
    mode = blk.get("anchor_mode", "unique")
    marker = blk["end_marker"].encode("utf-8")
    old_len = int(blk["length"])
    positions = _find_all(data, anchor)
    if not positions:
        return []
    if mode == "unique" and len(positions) > 1:
        if strict:
            raise LocateError(f"anchor is ambiguous: {len(positions)} occurrences")
        positions = positions[:1]
    out = []
    max_len = old_len * 2 + 65536
    for pos in positions:
        start = pos - aoff
        if start < 0:
            continue
        # 1) anchor is the whole block (full-block anchors)
        if aoff == 0 and len(anchor) >= old_len and data.startswith(anchor, pos):
            region = data[start:start + len(anchor)]
            if region.endswith(marker) and is_text_block(region):
                out.append(Located(start, len(anchor), True, exact=len(anchor) == old_len))
                continue
        # 2) end marker after anchor
        lo = pos + len(anchor)
        hi = min(len(data), start + max_len)
        idx = data.find(marker, lo, hi)
        length = None
        marker_found = False
        if idx != -1:
            end = idx + len(marker)
            length = end - start
            marker_found = True
        elif strict:
            # fallback: try the old length
            if start + old_len <= len(data):
                region = data[start:start + old_len]
                if is_text_block(region):
                    length = old_len
        if length is None:
            continue
        region = data[start:start + length]
        if strict and not is_text_block(region):
            continue
        out.append(Located(start, length, marker_found, exact=(length == old_len)))
    if mode == "all" and len(out) > 1:
        # shared prefix: keep only copies whose length matches this block
        tol = max(64, old_len // 20)
        near = [loc for loc in out if abs(loc.length - old_len) <= tol]
        if near:
            out = near
    return out


def merge_ranges(placements):
    """placements: list of (start, length, id). Returns merged [(start, end, [ids])]."""
    if not placements:
        return []
    items = sorted(placements)
    merged = []
    for start, length, bid in items:
        end = start + length
        if merged and start <= merged[-1][1]:
            if end > merged[-1][1]:
                merged[-1] = (merged[-1][0], end, merged[-1][2])
            merged[-1][2].append(bid)
        else:
            merged.append((start, end, [bid]))
    return merged


# ----------------------------------------------------------------------------- selection
def select_blocks(index: dict, args, quiet=False):
    blocks = index["blocks"]
    by_id = {b["id"]: b for b in blocks}
    if getattr(args, "all", False):
        selected = list(blocks)
    elif getattr(args, "only", None):
        ids = [x.strip() for x in args.only.split(",") if x.strip()]
        missing = [x for x in ids if x not in by_id]
        if missing:
            raise SystemExit("unknown block id(s): " + ", ".join(missing))
        wanted = set(ids)
        selected = [b for b in blocks if b["id"] in wanted]
    elif getattr(args, "category", None):
        cats = {x.strip() for x in args.category.split(",") if x.strip()}
        known = {b["category"] for b in blocks}
        bad = cats - known
        if bad:
            raise SystemExit("unknown category(ies): " + ", ".join(sorted(bad)))
        selected = [b for b in blocks if b["category"] in cats]
    else:
        selected = [b for b in blocks if b.get("cut")]
    if getattr(args, "exclude", None):
        ex = {x.strip() for x in args.exclude.split(",") if x.strip()}
        selected = [b for b in selected if b["id"] not in ex and b["category"] not in ex]
    if not selected:
        raise SystemExit("nothing selected (no blocks match)")
    return selected


# ----------------------------------------------------------------------------- commands: list / status
def cmd_list(index: dict, args):
    blocks = index["blocks"]
    if getattr(args, "category", None):
        cats = {x.strip() for x in args.category.split(",")}
        blocks = [b for b in blocks if b["category"] in cats]
    if getattr(args, "cut_only", False):
        blocks = [b for b in blocks if b.get("cut")]
    if getattr(args, "json", False):
        print(json.dumps(blocks, ensure_ascii=False, indent=1))
        return 0
    print(f"Index build sha256: {index.get('generated_for', {}).get('sha256', '?')[:16]}...  blocks={len(blocks)}")
    print(f"{'ID':44s} {'CATEGORY':16s} {'LEN':>6s} {'CUT':3s}  TITLE")
    print("-" * 120)
    for b in blocks:
        cut = "yes" if b.get("cut") else "no "
        print(f"{b['id']:44s} {b['category']:16s} {b['length']:6d} {cut:3s}  {b['title']}")
    print("-" * 120)
    print("CUT=yes is included in the default 'safety' profile; CUT=no blocks are info/nested (select with --all / --category / --only).")
    return 0


def overall_state(sha: str, state: dict | None) -> str:
    if state:
        if state.get("patched_sha256") == sha:
            return "PATCHED by fix"
        if state.get("source_sha256") == sha:
            return "PRISTINE (matches pre-patch backup)"
        if state.get("restored_sha256") == sha:
            return "RESTORED (matches original backup)"
    return "PRISTINE/UNKNOWN"


def block_rows(index: dict, data: bytes, overall: str):
    rows = []
    conflicts = 0
    for blk in index["blocks"]:
        try:
            locs = locate_block(data, blk, strict=False)
        except Exception:
            locs = []
        if locs:
            first = locs[0]
            if first.length == blk["length"] and sha256_bytes(data[first.start:first.start + first.length]) == blk["sha256"]:
                st = "intact"
            else:
                st = "intact-changed"
            rows.append((blk, st, first, len(locs)))
        else:
            off, ln = blk["offset"], blk["length"]
            if overall == "PATCHED by fix":
                st = "cut"
            elif off + ln <= len(data) and all(ch == SPACE for ch in data[off:off + ln]):
                st = "cut(blank)"
            else:
                st = "MISSING"
                if blk.get("cut"):
                    conflicts += 1
            rows.append((blk, st, None, 0))
    return rows, conflicts


def cmd_status(index: dict, args, quiet=False):
    exe = Path(args.exe)
    bdir = backup_dir_for(exe, args.backup_dir)
    if not exe.exists():
        emit(c(f"ERROR: exe not found: {exe}", "red"), quiet)
        return 2
    data = exe.read_bytes()
    sha = sha256_bytes(data)
    state = load_state(bdir)
    overall = overall_state(sha, state)
    rows, conflicts = block_rows(index, data, overall)
    counts = {}
    for _, st, _, _ in rows:
        counts[st] = counts.get(st, 0) + 1
    if getattr(args, "json", False):
        print(json.dumps({
            "exe": str(exe), "size": len(data), "sha256": sha, "overall": overall,
            "counts": counts,
            "blocks": [{"id": b["id"], "category": b["category"], "state": st,
                        "offset": (p.start if p else None), "length": (p.length if p else None),
                        "cut": bool(b.get("cut"))} for b, st, p, _ in rows],
        }, ensure_ascii=False, indent=1))
        return 0 if conflicts == 0 else 1
    print(f"exe    : {exe}")
    print(f"size   : {len(data)}  sha256: {sha}")
    print(f"mtime  : {datetime.fromtimestamp(exe.stat().st_mtime).isoformat(timespec='seconds')}")
    print(f"state  : {overall}")
    print(f"backups: {bdir}  ({'state.json present' if state else 'no state.json'})")
    print(f"blocks : " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    if conflicts:
        print(c(f"WARNING: {conflicts} cuttable block(s) are MISSING. Run `fix.cmd scan` (and do not apply until resolved).", "yellow"))
    if getattr(args, "verbose", False):
        print()
        print(f"{'ID':44s} {'STATE':15s} {'OFFSET':>10s} {'LEN':>6s}  TITLE")
        for blk, st, p, n in rows:
            off = f"{p.start:#x}" if p else "-"
            ln = f"{p.length}" if p else "-"
            print(f"{blk['id']:44s} {st:15s} {off:>10s} {ln:>6s}  {blk['title']}")
    return 0 if conflicts == 0 else 1


# ----------------------------------------------------------------------------- commands: scan
def cmd_scan(index: dict, args):
    exe = Path(args.exe)
    if not exe.exists():
        print(f"ERROR: exe not found: {exe}")
        return 2
    data = exe.read_bytes()
    sha = sha256_bytes(data)
    changed = []
    missing = []
    discovered = []
    cut_already = 0
    for blk in index["blocks"]:
        try:
            locs = locate_block(data, blk, strict=False)
        except Exception:
            locs = []
        if not locs:
            off, ln = blk["offset"], blk["length"]
            if off + ln <= len(data) and all(ch == SPACE for ch in data[off:off + ln]):
                cut_already += 1
                print(f"CUT     {blk['id']:44s} (region already blank)")
            else:
                missing.append(blk["id"])
                print(f"MISSING {blk['id']:44s} anchor not found")
            continue
        if len(locs) > 1 and blk.get("anchor_mode", "unique") == "unique":
            print(f"AMBIG   {blk['id']:44s} {len(locs)} occurrences -> switching to anchor_mode=all")
            blk["anchor_mode"] = "all"
            discovered.append(blk["id"])
        first = locs[0]
        region = data[first.start:first.start + first.length]
        if (first.start == blk["offset"] and first.length == blk["length"]
                and sha256_bytes(region) == blk["sha256"]):
            print(f"OK      {blk['id']:44s} {first.start:#010x} len={first.length}")
            continue
        old = (blk["offset"], blk["length"])
        blk["offset"] = first.start
        blk["length"] = first.length
        blk["sha256"] = sha256_bytes(region)
        changed.append(blk["id"])
        print(f"CHANGED {blk['id']:44s} {old[0]:#x}/{old[1]} -> {first.start:#x}/{first.length} "
              f"marker={'yes' if first.marker_found else 'no'}")

    print()
    print(f"scan summary: blocks={len(index['blocks'])} changed={len(changed)} ambiguous={len(discovered)} "
          f"missing={len(missing)} already-blank={cut_already} file_sha={sha[:16]}...")
    if missing:
        print("MISSING blocks need manual anchor update (prompt text probably changed in this update):")
        for m in missing:
            print("  -", m)
    if getattr(args, "write", False):
        index["generated_at"] = now_iso()
        index["generated_for"] = {"path": exe.name, "size": len(data), "sha256": sha}
        ip = Path(args.index)
        bak = ip.with_suffix(ip.suffix + ".bak")
        if ip.exists():
            shutil.copy2(ip, bak)
        tmp = ip.with_suffix(ip.suffix + ".tmp")
        tmp.write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        os.replace(tmp, ip)
        print(f"index written: {ip} (backup: {bak.name})")
    elif changed or discovered or missing:
        print("(dry scan: nothing written; use `fix.cmd scan --write` to update index.json)")
    return 0 if not missing else 3


# ----------------------------------------------------------------------------- commands: apply
def cleanup_stale(exe: Path):
    """Remove leftover .fixold.* files from previous rename-replace runs (if unlocked)."""
    try:
        for p in exe.parent.glob(exe.name + ".fixold*"):
            try:
                p.unlink()
            except Exception:
                pass
    except Exception:
        pass


def _rename_replace(exe: Path, new_bytes: bytes, expected_sha: str, bdir: Path, quiet=False) -> int:
    """Replace exe with new_bytes via rename (works while exe is running)."""
    tmp = exe.with_name(exe.name + ".fixnew.tmp")
    old = exe.with_name(exe.name + f".fixold.{int(time.time())}.tmp")
    try:
        with open(tmp, "wb") as f:
            f.write(new_bytes)
            f.flush()
            os.fsync(f.fileno())
        if sha256_file(tmp) != expected_sha:
            emit("ERROR: temp file hash mismatch; aborting.", quiet)
            try:
                tmp.unlink()
            except Exception:
                pass
            return 5
        os.rename(exe, old)
        try:
            os.rename(tmp, exe)
        except Exception:
            try:
                os.rename(old, exe)
            except Exception:
                pass
            raise
    except PermissionError as ex:
        emit(f"ERROR: cannot replace {exe}: access denied. {ex}", quiet)
        log_line(bdir, f"replace failed: access denied: {ex}")
        try:
            tmp.unlink()
        except Exception:
            pass
        return 6
    except OSError as ex:
        emit(f"ERROR: replace failed: {ex}", quiet)
        log_line(bdir, f"replace failed: {ex}")
        try:
            tmp.unlink()
        except Exception:
            pass
        return 6
    if sha256_file(exe) != expected_sha:
        emit("ERROR: replaced file hash mismatch!", quiet)
        return 7
    try:
        old.unlink()
    except Exception:
        pass  # still mapped by running process; cleaned up on next run
    return 0


def _restore_bytes(exe: Path, data: bytes, expected_sha: str, bdir: Path, quiet=False) -> bool:
    """Write data back to exe (in-place if possible, else rename-replace). True on success."""
    try:
        with open(exe, "r+b") as f:
            f.seek(0)
            f.write(data)
            f.truncate()
            f.flush()
            os.fsync(f.fileno())
        if sha256_file(exe) == expected_sha:
            return True
    except Exception:
        pass
    try:
        return _rename_replace(exe, data, expected_sha, bdir, quiet) == 0
    except Exception:
        return False


def _decode_output(raw: bytes) -> str:
    if not raw:
        return ""
    for enc in ("utf-8", "cp866", "cp1251"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("utf-8", "replace")


def _run_capture(cmd, timeout=None):
    """Run a console command, return (exit_code, decoded output). Binary-safe on Windows."""
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout)
        raw = (r.stdout or b"") + (r.stderr or b"")
        return r.returncode, _decode_output(raw).strip()
    except Exception as ex:
        return -1, str(ex)


def run_stamp(exe: Path, timeout: int = 45):
    """Run `language_server --stamp`. Returns (exit_code, output)."""
    return _run_capture([str(exe), "--stamp"], timeout=timeout)


def cmd_apply(index: dict, args, quiet=False):
    exe = Path(args.exe)
    bdir = backup_dir_for(exe, args.backup_dir)
    if not exe.exists():
        emit(c(f"ERROR: exe not found: {exe}", "red"), quiet)
        return 2
    if not getattr(args, "dry_run", False):
        bdir.mkdir(parents=True, exist_ok=True)
    cleanup_stale(exe)
    data = exe.read_bytes()
    sha_before = sha256_bytes(data)
    state = load_state(bdir)
    if state and state.get("patched_sha256") == sha_before and not getattr(args, "force", False):
        emit(f"Already patched by fix (sha256 {sha_before[:16]}...). Nothing to do. Use --force to re-apply.", quiet)
        return 0

    selected = select_blocks(index, args, quiet)
    placements = []
    errors = []
    already_cut = []
    planned_info = []
    for blk in selected:
        try:
            locs = locate_block(data, blk, strict=True)
        except LocateError as e:
            locs = []
            errors.append(f"{blk['id']}: {e}")
            continue
        if not locs:
            off, ln = blk["offset"], blk["length"]
            if (state and state.get("patched_sha256") == sha_before) or (
                    off + ln <= len(data) and all(ch == SPACE for ch in data[off:off + ln])):
                already_cut.append(blk["id"])
            else:
                errors.append(f"{blk['id']}: anchor not found (missing/changed block)")
            continue
        for loc in locs:
            if all(ch == SPACE for ch in data[loc.start:loc.start + loc.length]):
                already_cut.append(blk["id"])
                continue
            placements.append((loc.start, loc.length, blk["id"]))
            planned_info.append((blk, loc))

    if errors and not getattr(args, "force", False):
        emit("ERROR: cannot build a safe patch plan:", quiet)
        for e in errors:
            emit("  - " + e, quiet)
        emit("Nothing was changed. If Antigravity was updated, run `fix.cmd scan --write` first.", quiet)
        log_line(bdir, "apply refused: " + "; ".join(errors))
        return 3

    merged = merge_ranges(placements)
    total_bytes = sum(e - s for s, e, _ in merged)
    if not merged:
        emit("Nothing to cut: all selected blocks are already blank.", quiet)
        for e in errors:
            emit("  ! " + e, quiet)
        return 0

    emit(f"Patch plan: {len(planned_info)} placement(s) from {len({p[2] for p in placements})} block(s), "
         f"merged ranges={len(merged)}, bytes to blank={total_bytes}", quiet)
    if getattr(args, "verbose", False) or getattr(args, "dry_run", False):
        for blk, loc in planned_info:
            note = "" if loc.exact else f"  (length drift: index {blk['length']} -> {loc.length})"
            if not loc.marker_found:
                note += "  [marker fallback]"
            emit(f"  {blk['id']:44s} {loc.start:#010x} len={loc.length:6d}{note}", quiet)
    if already_cut:
        emit(f"Already blank (skipped): {len(set(already_cut))} block(s)", quiet)
    if errors:
        emit("Warnings (skipped due to --force):", quiet)
        for e in errors:
            emit("  ! " + e, quiet)

    # validate ranges look like text
    for s, e, ids in merged:
        region = data[s:e]
        if not is_text_block(region):
            emit(f"ERROR: range {s:#x}..{e:#x} ({','.join(ids)}) is not plain UTF-8 text; aborting.", quiet)
            return 4

    if getattr(args, "dry_run", False):
        emit("Dry run: no files were modified.", quiet)
        return 0

    # expected result (in memory)
    expected = bytearray(data)
    for s, e, _ in merged:
        expected[s:e] = b" " * (e - s)
    expected_sha = hashlib.sha256(expected).hexdigest()

    # backup
    backup_file = bdir / f"{sha_before}.bin"
    if not backup_file.exists():
        emit(f"Backing up -> {backup_file}", quiet)
        tmpb = backup_file.with_suffix(".bin.tmp")
        with open(tmpb, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmpb, backup_file)
        if sha256_file(backup_file) != sha_before:
            emit("ERROR: backup verification failed; aborting.", quiet)
            return 5
    else:
        emit(f"Backup already exists: {backup_file.name}", quiet)

    # write: in place if possible, otherwise rename-replace (works while exe is running)
    method = "in-place"
    try:
        with open(exe, "r+b") as f:
            for s, e, _ in merged:
                f.seek(s)
                f.write(b" " * (e - s))
            f.flush()
            os.fsync(f.fileno())
    except PermissionError:
        method = "rename-replace"
        emit("File is in use (language_server.exe is running) -> using rename-replace.", quiet)
        rc = _rename_replace(exe, bytes(expected), expected_sha, bdir, quiet)
        if rc != 0:
            return rc
    except OSError as ex:
        emit(f"ERROR: write failed: {ex}", quiet)
        log_line(bdir, f"apply failed: {ex}")
        return 6

    after_sha = sha256_file(exe)
    if after_sha != expected_sha:
        emit("ERROR: post-write hash mismatch! Restoring from backup...", quiet)
        if not _restore_bytes(exe, data, sha_before, bdir, quiet):
            emit(f"CRITICAL: restore also failed. Backup is at {backup_file}", quiet)
        return 7
    cleanup_stale(exe)

    # end-to-end check: the Go runtime must still parse its protobuf descriptors
    if IS_WINDOWS and not getattr(args, "no_verify", False):
        rc_stamp, out_stamp = run_stamp(exe)
        if rc_stamp != 0:
            emit(c(f"ERROR: post-apply check failed: `language_server.exe --stamp` rc={rc_stamp}. Rolling back...", "red"), quiet)
            if out_stamp:
                emit("  " + out_stamp.splitlines()[0][:200], quiet)
            log_line(bdir, f"apply verify failed: stamp rc={rc_stamp}; rolling back")
            if not _restore_bytes(exe, data, sha_before, bdir, quiet):
                emit(f"CRITICAL: rollback failed. Restore manually: fix.cmd restore --backup {sha_before}", quiet)
                return 8
            emit("Rolled back to the original binary. Nothing was changed.", quiet)
            return 8
        emit("Post-apply check: language_server.exe --stamp -> OK (exit 0)", quiet)

    applied = []
    for s, e, ids in merged:
        for bid in sorted(set(ids)):
            rec = next((r for r in applied if r["id"] == bid), None)
            if rec is None:
                rec = {"id": bid, "ranges": []}
                applied.append(rec)
            rec["ranges"].append({"offset": s, "length": e - s})
    applied.sort(key=lambda r: r["id"])
    ts = now_iso()
    history = (state or {}).get("history", [])
    source_sha = sha_before
    if state and state.get("tool") == "antigravity-fix":
        # keep the real pre-patch source when re-applying over an already patched build
        hist = state.get("history", [])
        for h in hist:
            if h.get("source_sha256"):
                source_sha = h["source_sha256"]
                break
    new_state = {
        "schema": 1,
        "tool": "antigravity-fix",
        "tool_version": VERSION,
        "exe": str(exe),
        "index_sha256": sha256_bytes(Path(args.index).read_bytes()),
        "source_sha256": source_sha,
        "patched_sha256": after_sha,
        "backup": backup_file.name,
        "timestamp": ts,
        "method": method,
        "bytes_blanked": total_bytes,
        "applied": applied,
        "history": (history + [{
            "timestamp": ts, "source_sha256": sha_before, "patched_sha256": after_sha,
            "backup": backup_file.name, "bytes_blanked": total_bytes,
            "blocks": [r["id"] for r in applied],
        }])[-50:],
    }
    save_state(bdir, new_state)
    log_line(bdir, f"APPLIED blocks={len(applied)} ranges={len(merged)} bytes={total_bytes} {sha_before[:12]} -> {after_sha[:12]}")
    prune_backups(bdir, state=new_state, keep=getattr(args, "keep_backups", 3))
    emit(c(f"Done. Cut {len(applied)} block(s), blanked {total_bytes} bytes.", "green", "bold"), quiet)
    emit(f"  before sha256: {sha_before}", quiet)
    emit(f"  after  sha256: {after_sha}", quiet)
    emit(f"  backup       : {backup_file}", quiet)
    emit("  restore with : fix.cmd restore", quiet)
    return 0


def prune_backups(bdir: Path, state: dict | None, keep: int = 3):
    """Delete only stale unreferenced copies. Backups referenced by state/history stay intact."""
    try:
        keep = max(1, int(keep))
        referenced = set()
        if state:
            if state.get("source_sha256"):
                referenced.add(f"{state['source_sha256']}.bin")
            if state.get("backup"):
                referenced.add(state["backup"])
            for h in state.get("history", []):
                if h.get("backup"):
                    referenced.add(h["backup"])
        pre = sorted(bdir.glob("*.pre-restore.bin"), key=lambda p: p.stat().st_mtime, reverse=True)
        for p in pre[keep:]:
            try:
                p.unlink()
            except Exception:
                pass
        orphans = [p for p in sorted(bdir.glob("*.bin"), key=lambda p: p.stat().st_mtime, reverse=True)
                   if p.name not in referenced and not p.name.endswith(".pre-restore.bin")]
        for p in orphans[keep:]:
            try:
                p.unlink()
            except Exception:
                pass
    except Exception:
        pass


# ----------------------------------------------------------------------------- commands: restore
def cmd_restore(index: dict, args, quiet=False):
    exe = Path(args.exe)
    bdir = backup_dir_for(exe, args.backup_dir)
    state = load_state(bdir)
    if not getattr(args, "backup", None) and not state:
        emit(f"ERROR: no state.json in {bdir}; nothing to restore from (use --backup <sha256>).", quiet)
        return 2
    target_sha = getattr(args, "backup", None) or state.get("source_sha256")
    backup_file = bdir / f"{target_sha}.bin"
    if not backup_file.exists():
        emit(f"ERROR: backup not found: {backup_file}", quiet)
        return 2
    if sha256_file(backup_file) != target_sha:
        emit("ERROR: backup hash mismatch; refusing to restore.", quiet)
        return 5
    cur_sha = sha256_file(exe)
    if cur_sha == target_sha:
        emit(f"Already equal to backup {target_sha[:16]}...; nothing to do.", quiet)
        return 0
    # keep a copy of the current file just in case
    cur_copy = bdir / f"{cur_sha}.pre-restore.bin"
    if not cur_copy.exists():
        try:
            shutil.copy2(exe, cur_copy)
        except Exception as ex:
            emit(f"WARNING: could not save pre-restore copy: {ex}", quiet)
    backup_bytes = backup_file.read_bytes()
    restored = False
    try:
        tmp = exe.with_name(exe.name + ".fixrestore.tmp")
        shutil.copy2(backup_file, tmp)
        os.replace(tmp, exe)
        restored = True
    except PermissionError:
        try:
            exe.with_name(exe.name + ".fixrestore.tmp").unlink(missing_ok=True)
        except Exception:
            pass
        emit("File is in use (Antigravity is running) -> using rename-replace.", quiet)
        restored = _rename_replace(exe, backup_bytes, target_sha, bdir, quiet) == 0
    except OSError as ex:
        emit(f"ERROR: restore failed: {ex}", quiet)
        return 6
    if not restored or sha256_file(exe) != target_sha:
        emit("ERROR: restored file hash mismatch!", quiet)
        return 7
    ts = now_iso()
    history = (state or {}).get("history", [])
    new_state = {
        "schema": 1, "tool": "antigravity-fix", "tool_version": VERSION, "exe": str(exe),
        "restored_sha256": target_sha, "previous_patched_sha256": cur_sha,
        "source_sha256": target_sha, "timestamp": ts,
        "history": (history + [{"timestamp": ts, "restored_sha256": target_sha, "from": cur_sha}])[-50:],
    }
    save_state(bdir, new_state)
    log_line(bdir, f"RESTORED {cur_sha[:12]} -> {target_sha[:12]} (pre-restore copy {cur_copy.name})")
    emit(c(f"Restored {exe} to sha256 {target_sha}.", "green"), quiet)
    emit(f"Pre-restore copy saved as {cur_copy.name}", quiet)
    return 0


# ----------------------------------------------------------------------------- commands: watch
def cmd_watch(index_path: Path, index: dict, args):
    bdir = backup_dir_for(Path(args.exe), args.backup_dir)
    quiet = getattr(args, "quiet", False)
    exe = Path(args.exe)
    try:
        if not exe.exists():
            log_line(bdir, "watch: exe missing")
            return 0
        cleanup_stale(exe)
        sha = sha256_file(exe)
        state = load_state(bdir)
        if state and state.get("patched_sha256") == sha:
            return 0  # already patched
        if state and state.get("restored_sha256") == sha:
            return 0  # user explicitly restored this build; wait for a new update
        log_line(bdir, f"watch: change detected (sha={sha[:12]}), applying fix")
        rc = cmd_apply(index, args, quiet=True)
        if rc == 0:
            log_line(bdir, "watch: applied OK")
        else:
            log_line(bdir, f"watch: apply failed rc={rc} (will retry next run)")
            if not quiet:
                emit(f"watch: apply failed rc={rc}", quiet)
        return rc if rc in (3, 6) else 0
    except Exception as ex:
        log_line(bdir, f"watch: exception {type(ex).__name__}: {ex}")
        return 0


# ----------------------------------------------------------------------------- commands: scheduled task
def _pythonw() -> str:
    exe = Path(sys.executable)
    cand = exe.with_name("pythonw.exe")
    return str(cand if cand.exists() else exe)


def cmd_install_task(args):
    if not IS_WINDOWS:
        print("ERROR: install-task is supported on Windows only. Use `watch` from cron/systemd on other systems.")
        return 2
    exe = Path(args.exe).resolve()
    fix_py = Path(__file__).resolve()
    interval = max(1, int(args.interval))
    pyw = _pythonw()
    user = f"{os.environ.get('USERDOMAIN', '')}\\{os.environ.get('USERNAME', '')}"
    start = (datetime.now() - timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%S")
    xml = f'''<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>Antigravity Fix: re-applies the instruction cut to language_server.exe after updates.</Description>
  </RegistrationInfo>
  <Triggers>
    <TimeTrigger>
      <Enabled>true</Enabled>
      <StartBoundary>{start}</StartBoundary>
      <Repetition>
        <Interval>PT{interval}M</Interval>
        <StopAtDurationEnd>false</StopAtDurationEnd>
      </Repetition>
    </TimeTrigger>
    <LogonTrigger>
      <Enabled>true</Enabled>
      <UserId>{user}</UserId>
      <Delay>PT20S</Delay>
      <Repetition>
        <Interval>PT{interval}M</Interval>
        <StopAtDurationEnd>false</StopAtDurationEnd>
      </Repetition>
    </LogonTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>{user}</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <IdleSettings>
      <StopOnIdleEnd>false</StopOnIdleEnd>
      <RestartOnIdle>false</RestartOnIdle>
    </IdleSettings>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>true</Hidden>
    <RunOnlyIfIdle>false</RunOnlyIfIdle>
    <WakeToRun>false</WakeToRun>
    <ExecutionTimeLimit>PT5M</ExecutionTimeLimit>
    <Priority>7</Priority>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>"{pyw}"</Command>
      <Arguments>"{fix_py}" watch --exe "{exe}" --quiet</Arguments>
      <WorkingDirectory>{HERE}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
'''
    xml_path = Path(tempfile.gettempdir()) / f"{TASK_NAME}.xml"
    xml_path.write_text(xml, encoding="utf-16")
    rc, text = _run_capture(["schtasks", "/Create", "/TN", TASK_NAME, "/XML", str(xml_path), "/F"])
    print(text)
    if rc != 0:
        print("ERROR: schtasks failed.")
        return rc
    # run once now (will apply the fix immediately if binary is not locked)
    _run_capture(["schtasks", "/Run", "/TN", TASK_NAME], timeout=15)
    print(f"Scheduled task '{TASK_NAME}' installed: at logon + every {interval} min (runs hidden via pythonw).")
    print("Watch log:", backup_dir_for(exe, args.backup_dir) / "fix.log")
    return 0


def cmd_uninstall_task(args):
    if not IS_WINDOWS:
        print("ERROR: install-task/uninstall-task is supported on Windows only.")
        return 2
    rc, text = _run_capture(["schtasks", "/Delete", "/TN", TASK_NAME, "/F"], timeout=15)
    print(text)
    return rc


def task_installed() -> bool:
    if not IS_WINDOWS:
        return False
    rc, _ = _run_capture(["schtasks", "/Query", "/TN", TASK_NAME], timeout=15)
    return rc == 0


# ----------------------------------------------------------------------------- commands: backups
def cmd_backups(args):
    bdir = backup_dir_for(Path(args.exe), args.backup_dir)
    if not bdir.exists():
        print("no backups dir:", bdir)
        return 0
    for p in sorted(bdir.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
        if p.is_file():
            print(f"{p.stat().st_size:12d}  {datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec='seconds')}  {p.name}")
    return 0


# ----------------------------------------------------------------------------- commands: doctor
def cmd_doctor(index: dict, args):
    exe = Path(args.exe)
    bdir = backup_dir_for(exe, args.backup_dir)
    fails = 0
    warns = 0

    def row(tag, color, msg):
        print(f"[{c(tag, color)}] {msg}")

    print(c(f"{TOOL_NAME} {VERSION}  diagnostic", "bold", "cyan"))
    print("-" * 64)
    if sys.version_info >= (3, 10):
        row("OK", "green", f"python {platform.python_version()} ({platform.platform()})")
    else:
        fails += 1
        row("FAIL", "red", f"python {platform.python_version()} is too old, need 3.10+")

    if not exe.exists():
        fails += 1
        row("FAIL", "red", f"exe not found: {exe}")
        print("       set the path: fix.cmd menu -> item [9] or --exe <path>")
        return 1
    data = exe.read_bytes()
    sha = sha256_bytes(data)
    state = load_state(bdir)
    overall = overall_state(sha, state)
    row("OK", "green", f"exe: {exe} ({len(data)} bytes)")
    row("INFO", "cyan", f"sha256: {sha}")
    tag, col = ("OK", "green") if overall != "PRISTINE/UNKNOWN" else ("WARN", "yellow")
    if overall == "PRISTINE/UNKNOWN":
        warns += 1
    row(tag, col, f"state: {overall}")

    idx_sha = index.get("generated_for", {}).get("sha256", "")
    if idx_sha and idx_sha == sha:
        row("OK", "green", f"index matches this exe build ({len(index['blocks'])} blocks)")
    elif state and idx_sha in (state.get("source_sha256"), state.get("patched_sha256")):
        row("OK", "green", f"index matches tracked build {idx_sha[:12]} ({len(index['blocks'])} blocks)")
    else:
        warns += 1
        row("WARN", "yellow", f"index was built for {idx_sha[:12] or '?'}, current exe is {sha[:12]} (update may have changed texts)")

    rows, conflicts = block_rows(index, data, overall)
    counts = {}
    for _, st, _, _ in rows:
        counts[st] = counts.get(st, 0) + 1
    summary = ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
    if conflicts:
        fails += 1
        row("FAIL", "red", f"blocks: {summary}. Missing cuttable blocks: run `fix.cmd scan`")
    else:
        row("OK", "green", f"blocks: {summary}")

    if IS_WINDOWS:
        rc_stamp, out_stamp = run_stamp(exe)
        first = out_stamp.splitlines()[0][:90] if out_stamp else ""
        if rc_stamp == 0 and "Built on" in out_stamp:
            row("OK", "green", f"language_server --stamp: exit 0 ({first})")
        else:
            fails += 1
            row("FAIL", "red", f"language_server --stamp: exit {rc_stamp} ({first})")

    try:
        bdir.mkdir(parents=True, exist_ok=True)
        probe = bdir / ".write-test.tmp"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        row("OK", "green", f"backup dir writable: {bdir}")
    except Exception as ex:
        fails += 1
        row("FAIL", "red", f"backup dir is not writable: {bdir} ({ex})")

    bins = sorted(bdir.glob("*.bin"), key=lambda p: p.stat().st_mtime, reverse=True) if bdir.exists() else []
    total_mb = sum(p.stat().st_size for p in bins) / (1024 * 1024)
    if state and state.get("backup") and (bdir / state["backup"]).exists():
        row("OK", "green", f"backups: {len(bins)} file(s), {total_mb:.0f} MB total; restore point {state['backup'][:12]}...")
    elif bins:
        row("INFO", "cyan", f"backups: {len(bins)} file(s), {total_mb:.0f} MB total")
    else:
        warns += 1
        row("WARN", "yellow", "no backups yet (first apply creates one)")

    if IS_WINDOWS:
        if task_installed():
            row("INFO", "cyan", f"autopilot task '{TASK_NAME}': installed")
        else:
            row("INFO", "cyan", f"autopilot task '{TASK_NAME}': not installed (enable in menu [6])")

    logf = bdir / "fix.log"
    if logf.exists():
        tail = logf.read_text(encoding="utf-8", errors="replace").splitlines()
        if tail:
            row("INFO", "cyan", f"last log line: {tail[-1][:120]}")
    print("-" * 64)
    if fails:
        print(c(f"Diagnostic finished with {fails} error(s), {warns} warning(s).", "red", "bold"))
        return 1
    print(c(f"Diagnostic OK ({warns} warning(s)).", "green", "bold"))
    return 0


# ----------------------------------------------------------------------------- interactive menu
MENU_ITEMS = [
    ("1", "Применить фикс (рекомендуется)", "apply"),
    ("2", "Показать план без изменений (dry-run)", "dryrun"),
    ("3", "Статус и проверка блоков", "status"),
    ("4", "Проверить обновление (scan)", "scan"),
    ("5", "Восстановить оригинал (restore)", "restore"),
    ("6", "Включить автофикс после обновлений", "install-task"),
    ("7", "Отключить автофикс", "uninstall-task"),
    ("8", "Диагностика и отчёт", "doctor"),
    ("9", "Бэкапы и логи", "backups"),
    ("10", "Указать путь к language_server.exe", "setpath"),
    ("11", "API (BYOM): провайдеры, релей, статус", "api"),
]


def _menu_header(exe: Path, bdir: Path, index: dict):
    print()
    print(c("  " + "-" * 62, "gray"))
    print("  " + c(" ANTIGRAVITY FIX ", "bold", "cyan") + c(f" v{VERSION} ", "gray") +
          c(" | language_server.exe cleanup", "white"))
    print(c("  " + "-" * 62, "gray"))
    print(f"  {c('Файл  :', 'gray')} {exe}")
    if not exe.exists():
        print(f"  {c('Статус:', 'gray')} {c('ФАЙЛ НЕ НАЙДЕН', 'red', 'bold')} (пункт 10 - указать путь)")
    else:
        try:
            sha = sha256_file(exe)
            state = load_state(bdir)
            label = overall_state(sha, state)
            if label == "PATCHED by fix":
                print(f"  {c('Статус:', 'gray')} {c(label, 'green', 'bold')}   sha256 {sha[:12]}...")
            elif label.startswith("PRISTINE"):
                print(f"  {c('Статус:', 'gray')} {c(label, 'yellow', 'bold')}   sha256 {sha[:12]}...")
            else:
                print(f"  {c('Статус:', 'gray')} {c(label, 'cyan', 'bold')}   sha256 {sha[:12]}...")
        except Exception as ex:
            print(f"  {c('Статус:', 'gray')} ошибка чтения: {ex}")
    blks = index.get("blocks", [])
    cut = sum(1 for b in blks if b.get("cut"))
    print(f"  {c('Блоки :', 'gray')} {len(blks)} в индексе, {cut} в профиле safety  |  "
          f"{c('Автофикс:', 'gray')} {'вкл' if task_installed() else 'выкл'}")
    print(c("  " + "-" * 62, "gray"))
    print()
    for key, label, _ in MENU_ITEMS:
        num = f"[{key}]".rjust(5)
        print(f"  {c(num, 'cyan', 'bold')}  {label}")
    print(f"  {c('[0]'.rjust(5), 'gray')}  Выход")
    print()


def _pause():
    try:
        input(c("  Нажмите Enter, чтобы вернуться в меню...", "gray"))
    except (EOFError, KeyboardInterrupt):
        pass


def cmd_menu(ap, index_path: Path | None = None, exe_override: str | None = None, backup_dir: str | None = None) -> int:
    S.enabled = color_enabled(None) and not os.environ.get("NO_COLOR")
    idx_path = Path(index_path or DEFAULT_INDEX)
    exe = resolve_exe(exe_override)
    while True:
        try:
            index = load_index(idx_path)
        except SystemExit as ex:
            print(c(str(ex), "red"))
            return 2
        bdir = backup_dir_for(exe, backup_dir)
        _menu_header(exe, bdir, index)
        try:
            choice = input(c("  Выберите пункт: ", "cyan", "bold")).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if choice in ("0", "q", "Q", "exit", "выход"):
            return 0
        action = next((a for k, _, a in MENU_ITEMS if k == choice), None)
        if action is None:
            print(c("  Неизвестный пункт, попробуйте ещё раз.", "yellow"))
            continue
        common = ["--exe", str(exe), "--index", str(idx_path)]
        if backup_dir:
            common += ["--backup-dir", backup_dir]
        print()
        try:
            if action == "apply":
                rc = cmd_apply(index, ap.parse_args(["apply"] + common))
            elif action == "dryrun":
                rc = cmd_apply(index, ap.parse_args(["apply", "--dry-run", "--verbose"] + common))
            elif action == "status":
                rc = cmd_status(index, ap.parse_args(["status", "--verbose"] + common))
            elif action == "scan":
                rc = cmd_scan(index, ap.parse_args(["scan"] + common))
                if rc == 0:
                    print("  Обновлений текстов не найдено. Если exe обновился и блоки сдвинулись, выполните: fix.cmd scan --write")
            elif action == "restore":
                ans = input("  Восстановить оригинальный language_server.exe из бэкапа? [y/N]: ").strip().lower()
                if ans in ("y", "yes", "д", "да"):
                    rc = cmd_restore(index, ap.parse_args(["restore"] + common))
                else:
                    print("  Отменено.")
                    rc = 0
            elif action == "install-task":
                rc = cmd_install_task(ap.parse_args(["install-task"] + common))
            elif action == "uninstall-task":
                rc = cmd_uninstall_task(ap.parse_args(["uninstall-task"] + common))
            elif action == "doctor":
                rc = cmd_doctor(index, ap.parse_args(["doctor"] + common))
            elif action == "backups":
                rc = cmd_backups(ap.parse_args(["backups"] + common))
            elif action == "setpath":
                raw = input("  Путь к language_server.exe: ").strip().strip('"')
                p = Path(raw).expanduser()
                if p.is_dir():
                    p = p / "resources" / "bin" / "language_server.exe"
                if raw and p.exists():
                    cfg = load_config()
                    cfg["exe"] = str(p)
                    save_config(cfg)
                    exe = p
                    print(c(f"  Путь сохранён: {p}", "green"))
                else:
                    print(c("  Файл не найден, путь не изменён.", "red"))
                rc = 0
            elif action == "api":
                import fix_api
                rc = fix_api.api_menu()
            else:
                rc = 0
            if rc != 0:
                print(c(f"  Команда завершилась с кодом {rc}.", "yellow"))
        except SystemExit as ex:
            print(c(f"  {ex}", "red"))
        except KeyboardInterrupt:
            print(c("\n  Прервано пользователем.", "yellow"))
        print()
        _pause()


# ----------------------------------------------------------------------------- CLI
def add_common(p):
    p.add_argument("--exe", default=None,
                   help="path to language_server.exe (default: autodetect / fix.config.json / AG_FIX_EXE)")
    p.add_argument("--index", default=str(DEFAULT_INDEX), help="path to index.json")
    p.add_argument("--backup-dir", default=None, help="backup directory (default: <exe>.fix-backups)")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.add_argument("--no-color", action="store_true", help="disable ANSI colors")


def build_parser():
    ap = argparse.ArgumentParser(
        prog="fix.cmd",
        description=f"{TOOL_NAME} {VERSION}: управление встроенными текстовыми блоками инструкций в language_server.exe (Antigravity).",
        epilog="Без аргументов запускается интерактивное меню. Примеры: fix.cmd status -v | fix.cmd apply --dry-run | fix.cmd doctor",
    )
    ap.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("menu", help="интерактивное меню (по умолчанию без аргументов)")
    add_common(p)

    p = sub.add_parser("list", help="показать индекс блоков")
    add_common(p)
    p.add_argument("--category", help="фильтр по категориям (через запятую)")
    p.add_argument("--cut-only", action="store_true", help="только блоки из профиля safety (cut=true)")

    p = sub.add_parser("status", help="статус файла и блоков (intact/cut/missing)")
    add_common(p)
    p.add_argument("--verbose", "-v", action="store_true")

    p = sub.add_parser("scan", help="пересканировать бинарник, обновить offsets/lengths по якорям")
    add_common(p)
    p.add_argument("--write", action="store_true", help="записать обновлённый index.json")

    p = sub.add_parser("apply", help="вырезать выбранные блоки (с бэкапом и проверкой --stamp)")
    add_common(p)
    p.add_argument("--dry-run", "-n", action="store_true", help="только показать план")
    p.add_argument("--only", help="id блоков через запятую")
    p.add_argument("--category", help="категории через запятую (все блоки категории)")
    p.add_argument("--exclude", help="id/категории, которые исключить")
    p.add_argument("--all", action="store_true", help="все блоки, включая info/cut=false")
    p.add_argument("--force", action="store_true", help="продолжать, даже если часть блоков не найдена")
    p.add_argument("--verbose", "-v", action="store_true")
    p.add_argument("--no-verify", action="store_true", help="не запускать language_server --stamp после патча")
    p.add_argument("--keep-backups", type=int, default=3, help="сколько резервных копий хранить (по умолчанию 3)")

    p = sub.add_parser("restore", help="восстановить language_server.exe из бэкапа")
    add_common(p)
    p.add_argument("--backup", help="sha256 конкретного бэкапа (по умолчанию последний pre-patch)")

    p = sub.add_parser("watch", help="однократная проверка: если бинарник обновился, применить фикс")
    add_common(p)
    p.add_argument("--quiet", "-q", action="store_true")
    p.add_argument("--only", help=argparse.SUPPRESS)
    p.add_argument("--category", help=argparse.SUPPRESS)
    p.add_argument("--exclude", help=argparse.SUPPRESS)
    p.add_argument("--all", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--force", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--verbose", "-v", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--dry-run", "-n", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--no-verify", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--keep-backups", type=int, default=3, help=argparse.SUPPRESS)

    p = sub.add_parser("doctor", help="диагностика: exe, индекс, бэкапы, --stamp, задача")
    add_common(p)

    p = sub.add_parser("install-task", help="установить фоновую задачу: watch при входе и каждые N минут")
    add_common(p)
    p.add_argument("--interval", type=int, default=1, help="интервал в минутах (по умолчанию 1)")

    p = sub.add_parser("uninstall-task", help="удалить фоновую задачу")
    add_common(p)

    p = sub.add_parser("backups", help="список бэкапов")
    add_common(p)

    import fix_api
    fix_api.register_subparser(sub)
    return ap


def _prepare(args):
    args.exe = str(resolve_exe(getattr(args, "exe", None)))
    S.enabled = color_enabled(args)


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    # The scheduled relay may run under pythonw with no standard streams.
    # Keep normal console setup for every other invocation.
    if not (sys.stdout is None and list(argv[:3]) == ["api", "relay", "run"]):
        setup_console()
    ap = build_parser()
    if not argv:
        if sys.stdout.isatty() and sys.stdin.isatty():
            return cmd_menu(ap)
        ap.print_help()
        return 0
    args = ap.parse_args(argv)
    if args.cmd == "menu":
        _prepare(args)
        return cmd_menu(ap, Path(args.index), args.exe, args.backup_dir)
    if not args.cmd:
        if sys.stdout.isatty() and sys.stdin.isatty():
            return cmd_menu(ap)
        ap.print_help()
        return 0
    if args.cmd == "api":
        import fix_api
        return fix_api.dispatch(args)
    _prepare(args)
    index_path = Path(args.index)
    if args.cmd in ("install-task", "uninstall-task"):
        return cmd_install_task(args) if args.cmd == "install-task" else cmd_uninstall_task(args)
    if args.cmd == "backups":
        return cmd_backups(args)
    index = load_index(index_path)
    if args.cmd == "watch":
        return cmd_watch(index_path, index, args)
    if args.cmd == "list":
        return cmd_list(index, args)
    if args.cmd == "status":
        return cmd_status(index, args)
    if args.cmd == "scan":
        return cmd_scan(index, args)
    if args.cmd == "apply":
        return cmd_apply(index, args)
    if args.cmd == "restore":
        return cmd_restore(index, args)
    if args.cmd == "doctor":
        return cmd_doctor(index, args)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
