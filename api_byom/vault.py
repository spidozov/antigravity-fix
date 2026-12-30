# -*- coding: utf-8 -*-
"""Read, validate and write the agy-byom config vault (config.json)."""
from __future__ import annotations

import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from . import paths

VALID_APIS = ("openai-compatible", "openai-responses", "anthropic-messages", "gemini-native", "kiro")
CANON_EFFORTS = ("off", "minimal", "low", "medium", "high", "xhigh", "max", "ultra")
EFFORT_DISPLAY = {
    "off": "Off",
    "minimal": "Minimal",
    "low": "Low",
    "medium": "Medium",
    "high": "High",
    "xhigh": "Extra",
    "max": "Max",
    "ultra": "Ultra",
}
CANON_INPUTS = ("text", "image", "audio", "video", "pdf")
VALID_AUTH = ("bearer", "apiKey", "none", "chatgpt-oauth")

DEFAULT_CONTEXT = 200000
DEFAULT_MAX_OUT = 16384
DEFAULT_DEFAULT_MAX_OUT = 16384

PROVIDER_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
DEFAULT_BACKUP_PREFIX = "config.json.bak-"


class VaultError(Exception):
    """Invalid configuration or vault operation failure."""


# --------------------------------------------------------------------------- normalisation helpers

def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def normalize_api(api: str | None, default: str = "openai-compatible") -> str:
    a = str(api or "").strip().lower()
    if not a:
        return default
    table = {
        "openai": "openai-compatible",
        "openai-compatible": "openai-compatible",
        "openai-completions": "openai-compatible",
        "chat-completions": "openai-compatible",
        "responses": "openai-responses",
        "openai-responses": "openai-responses",
        "anthropic": "anthropic-messages",
        "anthropic-messages": "anthropic-messages",
        "gemini": "gemini-native",
        "gemini-native": "gemini-native",
    }
    return table.get(a, a)


def normalize_efforts(values: Iterable[Any] | None) -> list[str]:
    """Turn provider effort names into canonical agy-byom levels."""
    found: set[str] = set()
    for raw in values or []:
        v = str(raw or "").strip().lower()
        v = {"none": "off", "disabled": "off", "disable": "off"}.get(v, v)
        if v in CANON_EFFORTS:
            found.add(v)
    return [e for e in CANON_EFFORTS if e in found]


def pick_default_level(efforts: Iterable[str], preferred: str | None = None) -> str:
    levels = [str(e).strip().lower() for e in efforts if str(e).strip()]
    if not levels:
        return ""
    if preferred and str(preferred).lower() in levels:
        return str(preferred).lower()
    for wanted in ("high", "medium", "low", "max", "xhigh", "minimal", "off", "ultra"):
        if wanted in levels:
            return wanted
    return levels[-1]


def normalize_inputs(values: Iterable[Any] | None) -> list[str]:
    out: list[str] = []
    for raw in values or []:
        v = str(raw or "").strip().lower()
        if v in CANON_INPUTS and v not in out:
            out.append(v)
    if "text" not in out:
        out.insert(0, "text")
    order = {name: i for i, name in enumerate(CANON_INPUTS)}
    return sorted(out, key=lambda x: order.get(x, 99))


def slug(value: str, fallback: str = "model") -> str:
    s = re.sub(r"[^a-z0-9.]+", "-", str(value or "").strip().lower())
    s = s.strip("-.")
    return s or fallback


def make_alias(provider_id: str, model_id: str, taken: set[str]) -> str:
    """Unique single-segment alias (agy-byom rejects '/', duplicates).

    Dots are kept (e.g. deepseek-v4.1-flash-1214) because agy-byom accepts them
    as a single path segment; a vendor prefix like 'openai/' is dropped.
    """
    base = slug(str(model_id).split("/")[-1], fallback="model")
    pid = re.sub(r"[^a-z0-9]+", "-", str(provider_id or "").strip().lower()).strip("-") or "p"
    candidate = base
    if candidate in taken:
        candidate = f"{pid}-{base}"
    if candidate in taken:
        n = 2
        while f"{candidate}-{n}" in taken:
            n += 1
        candidate = f"{candidate}-{n}"
    taken.add(candidate)
    return candidate


def make_model(
    mid: str,
    *,
    name: str | None = None,
    alias: str | None = None,
    reasoning: bool = False,
    efforts: Iterable[str] | None = None,
    default_level: str | None = None,
    context: int | None = None,
    max_out: int | None = None,
    inputs: Iterable[str] | None = None,
    enabled: bool = True,
    supports_tools: bool = True,
    default_max_out: int | None = None,
) -> dict[str, Any]:
    mid = str(mid).strip()
    if not mid:
        raise VaultError("model id is empty")
    reasoning = bool(reasoning)
    levels = normalize_efforts(efforts) if reasoning else []
    if reasoning and not levels:
        levels = ["low", "medium", "high"]
    try:
        ctx = int(context) if context else DEFAULT_CONTEXT
    except (TypeError, ValueError):
        ctx = DEFAULT_CONTEXT
    try:
        mx = int(max_out) if max_out else DEFAULT_MAX_OUT
    except (TypeError, ValueError):
        mx = DEFAULT_MAX_OUT
    ctx = max(1024, ctx)
    mx = max(256, mx)
    if ctx < mx:
        ctx = mx
    if default_max_out is None:
        dmo = min(DEFAULT_DEFAULT_MAX_OUT, mx)
    else:
        try:
            dmo = int(default_max_out)
        except (TypeError, ValueError):
            dmo = min(DEFAULT_DEFAULT_MAX_OUT, mx)
        dmo = max(256, min(dmo, mx))
    model: dict[str, Any] = {
        "id": mid,
        "alias": alias or slug(mid),
        "name": str(name).strip() if name else mid,
        "enabled": bool(enabled),
        "inputs": normalize_inputs(inputs) if inputs else ["text"],
        "reasoning": reasoning,
        "thinking": {
            "mode": "enabled" if reasoning else "off",
            "efforts": levels,
            "defaultLevel": pick_default_level(levels, default_level) if reasoning else "",
        },
        "contextWindow": ctx,
        "maxTokens": mx,
        "defaultMaxOut": dmo,
        "supportsTools": bool(supports_tools),
    }
    return model


# --------------------------------------------------------------------------- load / validate / save

def load(path: Path | None = None) -> dict[str, Any]:
    p = Path(path) if path else paths.vault_path()
    if not p.exists():
        raise VaultError(
            f"agy-byom config not found: {p}. Install agy-byom and add at least one provider first."
        )
    try:
        with open(p, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except json.JSONDecodeError as exc:
        raise VaultError(f"config.json is not valid JSON: {exc}") from exc
    except OSError as exc:
        raise VaultError(f"cannot read {p}: {exc}") from exc
    if not isinstance(data, dict):
        raise VaultError("config.json: JSON object expected")
    if not isinstance(data.get("providers"), list):
        data["providers"] = []
    return data


def validate(cfg: dict[str, Any]) -> None:
    """Validate and normalize a config dict in place. Raises VaultError."""
    if not isinstance(cfg, dict):
        raise VaultError("config: JSON object expected")
    providers = cfg.get("providers")
    if providers is None:
        cfg["providers"] = []
        providers = cfg["providers"]
    if not isinstance(providers, list):
        raise VaultError("config: 'providers' must be a list")

    seen_providers: set[str] = set()
    seen_aliases: dict[str, str] = {}

    for i, prov in enumerate(providers):
        if not isinstance(prov, dict):
            raise VaultError(f"provider #{i + 1}: object expected")
        pid = str(prov.get("id", "")).strip().lower()
        if not PROVIDER_ID_RE.match(pid):
            raise VaultError(
                f"provider #{i + 1}: invalid id {prov.get('id')!r} (use a-z, 0-9, '-', '_', max 32 chars)"
            )
        if pid in seen_providers:
            raise VaultError(f"duplicate provider id: {pid}")
        prov["id"] = pid
        api = normalize_api(prov.get("api"))
        if api not in VALID_APIS:
            raise VaultError(f"provider {pid}: unsupported api dialect {prov.get('api')!r}")
        prov["api"] = api
        base = str(prov.get("baseUrl", "")).strip()
        if not base or not base.startswith(("http://", "https://")):
            raise VaultError(f"provider {pid}: baseUrl must start with http:// or https://")
        prov["baseUrl"] = base
        auth = str(prov.get("auth") or "bearer").strip()
        if auth not in VALID_AUTH:
            raise VaultError(f"provider {pid}: unsupported auth type {auth!r}")
        prov["auth"] = auth
        prov["name"] = str(prov.get("name") or pid).strip() or pid
        prov["enabled"] = bool(prov.get("enabled", True))
        prov["apiKey"] = str(prov.get("apiKey") or "")
        if prov["enabled"] and auth not in ("none", "chatgpt-oauth") and not prov["apiKey"].strip():
            raise VaultError(f"provider {pid}: API key is required when the provider is enabled")
        models = prov.get("models")
        if models is None:
            prov["models"] = []
            models = prov["models"]
        if not isinstance(models, list):
            raise VaultError(f"provider {pid}: 'models' must be a list")

        for j, model in enumerate(models):
            if not isinstance(model, dict):
                raise VaultError(f"provider {pid} model #{j + 1}: object expected")
            mid = str(model.get("id", "")).strip()
            if not mid:
                raise VaultError(f"provider {pid} model #{j + 1}: empty id")
            model["id"] = mid
            alias = str(model.get("alias", "")).strip()
            if not alias:
                base_alias = slug(mid)
                alias = base_alias if base_alias not in seen_aliases else f"{pid}-{base_alias}"
                n = 2
                while alias in seen_aliases:
                    alias = f"{pid}-{base_alias}-{n}"
                    n += 1
            if "/" in alias or any(ch.isspace() for ch in alias):
                raise VaultError(f"provider {pid} model {mid!r}: alias {alias!r} must be one segment without spaces")
            if alias in seen_aliases:
                raise VaultError(
                    f"duplicate model alias {alias!r} ({seen_aliases[alias]} and {pid}/{mid}); rename the alias"
                )
            seen_aliases[alias] = f"{pid}/{mid}"
            model["alias"] = alias

            model["enabled"] = bool(model.get("enabled", True))
            model["name"] = str(model.get("name") or mid).strip() or mid
            reasoning = bool(model.get("reasoning", False))
            model["reasoning"] = reasoning
            thinking = model.get("thinking")
            if not isinstance(thinking, dict):
                thinking = {}
                model["thinking"] = thinking
            levels = normalize_efforts(thinking.get("efforts") or []) if reasoning else []
            if reasoning and not levels:
                levels = ["low", "medium", "high"]
            thinking["efforts"] = levels
            thinking["mode"] = "enabled" if reasoning else "off"
            if reasoning:
                dl = str(thinking.get("defaultLevel") or "").strip().lower()
                thinking["defaultLevel"] = dl if dl in levels else pick_default_level(levels)
            else:
                thinking["defaultLevel"] = ""
            try:
                ctx = int(model.get("contextWindow") or DEFAULT_CONTEXT)
            except (TypeError, ValueError):
                raise VaultError(f"provider {pid} model {mid!r}: contextWindow must be an integer")
            try:
                mx = int(model.get("maxTokens") or DEFAULT_MAX_OUT)
            except (TypeError, ValueError):
                raise VaultError(f"provider {pid} model {mid!r}: maxTokens must be an integer")
            ctx = max(1024, ctx)
            mx = max(256, mx)
            if ctx < mx:
                ctx = mx
            model["contextWindow"] = ctx
            model["maxTokens"] = mx
            try:
                dmo = int(model.get("defaultMaxOut") or min(DEFAULT_DEFAULT_MAX_OUT, mx))
            except (TypeError, ValueError):
                dmo = min(DEFAULT_DEFAULT_MAX_OUT, mx)
            model["defaultMaxOut"] = max(256, min(dmo, mx))
            model["inputs"] = normalize_inputs(model.get("inputs")) or ["text"]
            model["supportsTools"] = bool(model.get("supportsTools", True))

        seen_providers.add(pid)


def backup(vault: Path | None = None, cfg: dict[str, Any] | None = None) -> Path | None:
    """Write a timestamped copy of the current vault next to it. Returns backup path."""
    p = Path(vault) if vault else paths.vault_path()
    if not p.exists():
        return None
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = p.with_name(f"{DEFAULT_BACKUP_PREFIX}{stamp}")
    n = 2
    while dest.exists():
        dest = p.with_name(f"{DEFAULT_BACKUP_PREFIX}{stamp}-{n}")
        n += 1
    # Write current on-disk content if it matches cfg, otherwise serialize cfg.
    if cfg is not None:
        try:
            on_disk = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            on_disk = None
        if on_disk != cfg:
            dest.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
            return dest
    shutil.copy2(p, dest)
    return dest


def save(cfg: dict[str, Any], path: Path | None = None) -> Path | None:
    """Validate, back up the previous vault and atomically write cfg. Returns backup path."""
    p = Path(path) if path else paths.vault_path()
    validate(cfg)
    cfg["updatedAt"] = now_iso()
    backup_file = backup(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    data = json.dumps(cfg, ensure_ascii=False, indent=1)
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(data)
        fh.write("\n")
    os.replace(tmp, p)
    return backup_file


def list_backups(path: Path | None = None) -> list[Path]:
    p = Path(path) if path else paths.vault_path()
    if not p.parent.exists():
        return []
    items = [x for x in p.parent.iterdir() if x.is_file() and x.name.startswith(DEFAULT_BACKUP_PREFIX)]
    items.sort(key=lambda x: x.name, reverse=True)
    return items


def restore_backup(backup_file: Path, path: Path | None = None) -> Path | None:
    """Replace current vault with a backup; keeps a safety backup of the current state."""
    p = Path(path) if path else paths.vault_path()
    src = Path(backup_file)
    if not src.exists():
        raise VaultError(f"backup not found: {src}")
    try:
        data = json.loads(src.read_text(encoding="utf-8"))
    except Exception as exc:
        raise VaultError(f"backup is not valid JSON: {exc}") from exc
    validate(data)
    safety = backup(p)
    shutil.copy2(src, p)
    return safety


# --------------------------------------------------------------------------- queries / mutations

def find_provider(cfg: dict[str, Any], pid: str) -> dict[str, Any] | None:
    pid_l = str(pid).strip().lower()
    for prov in cfg.get("providers", []):
        if str(prov.get("id", "")).lower() == pid_l:
            return prov
    return None


def upsert_provider(cfg: dict[str, Any], provider: dict[str, Any]) -> None:
    pid = str(provider.get("id", "")).strip().lower()
    provider["id"] = pid
    for idx, existing in enumerate(cfg.get("providers", [])):
        if str(existing.get("id", "")).lower() == pid:
            cfg["providers"][idx] = provider
            return
    cfg.setdefault("providers", []).append(provider)


def remove_provider(cfg: dict[str, Any], pid: str) -> bool:
    providers = cfg.get("providers", [])
    for idx, prov in enumerate(providers):
        if str(prov.get("id", "")).lower() == str(pid).strip().lower():
            del providers[idx]
            return True
    return False


def iter_models(cfg: dict[str, Any]) -> Iterable[tuple[dict[str, Any], dict[str, Any]]]:
    for prov in cfg.get("providers", []):
        for model in prov.get("models", []) or []:
            yield prov, model


def taken_aliases(cfg: dict[str, Any], exclude_provider: str | None = None) -> set[str]:
    taken: set[str] = set()
    ex = str(exclude_provider or "").lower()
    for prov, model in iter_models(cfg):
        if ex and str(prov.get("id", "")).lower() == ex:
            continue
        alias = str(model.get("alias") or "").strip()
        if alias:
            taken.add(alias)
    return taken


def count_models(cfg: dict[str, Any], enabled_only: bool = False) -> int:
    n = 0
    for prov, model in iter_models(cfg):
        if enabled_only and not (prov.get("enabled", True) and model.get("enabled", True)):
            continue
        n += 1
    return n


def mask_key(key: str) -> str:
    k = str(key or "")
    if not k:
        return "—"
    if len(k) <= 8:
        return "•" * len(k)
    return k[:3] + "…" + k[-3:]
