# -*- coding: utf-8 -*-
"""Filesystem locations used by Antigravity BYOM and agy-byom."""
from __future__ import annotations

import os
from pathlib import Path

APP_DIR_NAME = "antigravity-fix-api"


def repo_root() -> Path:
    """Directory that contains byom.py, presets/ and assets/."""
    return Path(__file__).resolve().parent.parent


def presets_dir() -> Path:
    return repo_root() / "presets"


def assets_dir() -> Path:
    return repo_root() / "assets"


def _appdata() -> Path:
    raw = os.environ.get("APPDATA")
    if raw:
        return Path(raw)
    return Path.home() / "AppData" / "Roaming"


def _localappdata() -> Path:
    raw = os.environ.get("LOCALAPPDATA")
    if raw:
        return Path(raw)
    return Path.home() / "AppData" / "Local"


def data_dir() -> Path:
    """Wrapper's own data directory (user presets). BYOM_DATA_DIR overrides."""
    override = os.environ.get("BYOM_DATA_DIR")
    if override:
        return Path(override)
    return _appdata() / APP_DIR_NAME


def user_presets_dir() -> Path:
    return data_dir() / "providers.d"


def vault_path() -> Path:
    """agy-byom config.json. BYOM_VAULT overrides (also used by tests)."""
    override = os.environ.get("BYOM_VAULT")
    if override:
        return Path(override)
    return _appdata() / "agy-byom" / "config.json"


def agy_byom_exe() -> Path:
    """agy-byom binary. BYOM_AGY_EXE overrides."""
    override = os.environ.get("BYOM_AGY_EXE")
    if override:
        return Path(override)
    return _localappdata() / "agy-byom" / "bin" / "agy-byom.exe"
