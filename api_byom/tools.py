# -*- coding: utf-8 -*-
"""Bridge to the agy-byom binary and its local gateway."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from . import paths

DEFAULT_PORT = 24180
LOCAL_KEY = "agy-byom-local"
AGY_BYOM_VERSION = "1.6.0"

_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
_CREATE_NEW_GROUP = 0x00000200 if os.name == "nt" else 0


class AgyByom:
    """Thin wrapper around `agy-byom` CLI and loopback HTTP API."""

    def __init__(self, exe: Path | None = None):
        self.exe = Path(exe) if exe else paths.agy_byom_exe()

    # ------------------------------------------------------------------ basics
    def exists(self) -> bool:
        return self.exe.exists()

    def run(self, args: list[str], timeout: float = 90.0) -> tuple[int, str]:
        if not self.exists():
            return 127, f"agy-byom not found: {self.exe}"
        try:
            proc = subprocess.run(
                [str(self.exe), *args],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                timeout=timeout,
                creationflags=_NO_WINDOW,
            )
            text = proc.stdout.decode("utf-8", "replace") if proc.stdout else ""
            return proc.returncode, text
        except subprocess.TimeoutExpired:
            return 124, f"agy-byom {' '.join(args)} timed out after {int(timeout)}s"
        except OSError as exc:
            return 126, f"cannot run agy-byom: {exc}"

    # ------------------------------------------------------------------ gateway
    @staticmethod
    def gateway_models(port: int = DEFAULT_PORT, timeout: float = 2.0) -> list[dict[str, Any]] | None:
        url = f"http://127.0.0.1:{int(port)}/v1beta/models?key={LOCAL_KEY}"
        try:
            with urllib.request.urlopen(url, timeout=timeout) as resp:
                if resp.status != 200:
                    return None
                data = json.loads(resp.read().decode("utf-8", "replace"))
            models = data.get("models")
            return models if isinstance(models, list) else None
        except Exception:
            return None

    @staticmethod
    def gateway_alive(port: int = DEFAULT_PORT) -> bool:
        return AgyByom.gateway_models(port, timeout=1.5) is not None

    @staticmethod
    def reload_gateway(port: int = DEFAULT_PORT, timeout: float = 5.0) -> bool:
        """Ask the running gateway to re-read config.json without a restart."""
        url = f"http://127.0.0.1:{int(port)}/api/v1/reload"
        req = urllib.request.Request(url, data=b"", method="POST")
        req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8", "replace"))
            return bool(data.get("ok"))
        except Exception:
            return False

    def start_gateway(self) -> bool:
        if not self.exists():
            return False
        try:
            subprocess.Popen(
                [str(self.exe), "serve", "--supervise"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=_NO_WINDOW | _CREATE_NEW_GROUP,
                close_fds=True,
            )
            return True
        except OSError:
            return False

    def ensure_gateway(self, port: int = DEFAULT_PORT, wait: float = 12.0) -> bool:
        if self.gateway_alive(port):
            return True
        if not self.start_gateway():
            return False
        deadline = time.time() + wait
        while time.time() < deadline:
            time.sleep(0.5)
            if self.gateway_alive(port):
                return True
        return False

    # ------------------------------------------------------------------ commands
    def sync(self) -> tuple[int, str]:
        return self.run(["sync-antigravity"], timeout=120)

    def verify(self) -> tuple[int, str]:
        return self.run(["verify"], timeout=60)

    def doctor(self) -> tuple[int, str]:
        return self.run(["doctor"], timeout=120)

    def fix(self) -> tuple[int, str]:
        return self.run(["fix"], timeout=120)

    def status_json(self) -> dict[str, Any] | None:
        rc, out = self.run(["status", "--json"], timeout=20)
        if rc != 0:
            return None
        try:
            return json.loads(out)
        except Exception:
            return None

    def check_update(self) -> tuple[int, str]:
        return self.run(["check-update"], timeout=40)

    @staticmethod
    def install_agy_byom(version: str = AGY_BYOM_VERSION) -> tuple[int, str]:
        """Bootstrap agy-byom via npm (npx). Used when the binary is missing."""
        npx = shutil.which("npx.cmd") or shutil.which("npx")
        if not npx:
            return 127, "npx not found in PATH (install Node.js 18+ first)"
        try:
            proc = subprocess.run(
                [npx, "-y", f"agy-byom@{version}", "install", "--no-restart"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                timeout=600,
                creationflags=_NO_WINDOW,
            )
            return proc.returncode, proc.stdout.decode("utf-8", "replace") if proc.stdout else ""
        except subprocess.TimeoutExpired:
            return 124, "installation timed out"
        except OSError as exc:
            return 126, f"cannot run npx: {exc}"
