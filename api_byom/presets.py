# -*- coding: utf-8 -*-
"""Provider presets (built-in + user) and human-readable model names."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from . import paths
from .vault import normalize_api, normalize_efforts, normalize_inputs, pick_default_level

BUILTIN_ORDER = [
    "plusvibe",
    "closedai",
    "openai",
    "anthropic",
    "gemini",
    "deepseek",
    "openrouter",
    "groq",
    "together",
    "fireworks",
    "mistral",
    "xai",
    "nvidia",
    "ollama",
    "lmstudio",
]

CUSTOM_OPENAI = {
    "id": "custom-openai",
    "name": "Custom (OpenAI-compatible)",
    "api": "openai-compatible",
    "baseUrl": "",
    "auth": "bearer",
    "keyRequired": True,
    "placeholder": False,
    "custom": True,
    "notes": "",
    "fallbackModels": [],
}

CUSTOM_ANTHROPIC = {
    "id": "custom-anthropic",
    "name": "Custom (Anthropic Messages)",
    "api": "anthropic-messages",
    "baseUrl": "",
    "auth": "apiKey",
    "keyRequired": True,
    "placeholder": False,
    "custom": True,
    "notes": "",
    "fallbackModels": [],
}

BRAND_CASE = {
    "gpt": "GPT",
    "glm": "GLM",
    "deepseek": "DeepSeek",
    "claude": "Claude",
    "gemini": "Gemini",
    "llama": "Llama",
    "qwen": "Qwen",
    "kimi": "Kimi",
    "mistral": "Mistral",
    "mistralai": "Mistral",
    "minimax": "MiniMax",
    "grok": "Grok",
    "sonnet": "Sonnet",
    "haiku": "Haiku",
    "opus": "Opus",
    "fable": "Fable",
    "flash": "Flash",
    "pro": "Pro",
    "mini": "Mini",
    "nano": "Nano",
    "omni": "Omni",
    "fast": "Fast",
    "lite": "Lite",
    "turbo": "Turbo",
    "thinking": "Thinking",
    "reasoner": "Reasoner",
    "coder": "Coder",
    "instruct": "Instruct",
    "uncensored": "Uncensored",
    "abliterated": "Abliterated",
    "max": "Max",
    "ultra": "Ultra",
    "sol": "Sol",
    "luna": "Luna",
    "terra": "Terra",
    "astra": "Astra",
    "neon": "Neon",
    "helium": "Helium",
    "hydrogen": "Hydrogen",
    "code": "Code",
    "chat": "Chat",
    "vision": "Vision",
    "audio": "Audio",
    "preview": "Preview",
    "latest": "Latest",
    "embedding": "Embedding",
}
ACRONYM_BRANDS = {"gpt", "glm"}
TAG_NAMES = {
    "free": "Free",
    "beta": "Beta",
    "latest": "Latest",
    "exacto": "Exacto",
    "extended": "Extended",
    "thinking": "Thinking",
    "online": "Online",
    "nitro": "Nitro",
}


def pretty_model_name(mid: str) -> str:
    """Build a human-readable name from a provider model id.

    deepseek-v4.1-flash-1214      -> DeepSeek V4.1 Flash 1214
    openai/gpt-6.2-sol            -> GPT-6.2 Sol
    anthropic/claude-sonnet-4.5   -> Claude Sonnet 4.5
    qwen3.8:free                  -> Qwen3.8 (Free)
    """
    raw = str(mid or "").strip()
    if not raw:
        return ""
    tag = ""
    head = raw
    if ":" in raw:
        head, tag = raw.split(":", 1)
    if "/" in head:
        head = head.split("/")[-1]
    tokens = [t for t in re.split(r"[-_\s]+", head) if t]
    words: list[str] = []
    prev_low = ""
    for tok in tokens:
        low = tok.lower()
        if low in BRAND_CASE:
            word = BRAND_CASE[low]
        elif re.fullmatch(r"v\d+(?:\.\d+)*", low):
            word = "V" + tok[1:]
        elif re.fullmatch(r"\d+(?:\.\d+)*", tok):
            word = tok
        elif re.fullmatch(r"[a-z]\d+(?:\.\d+)*", low):
            word = low[0].upper() + low[1:]
        else:
            word = tok[:1].upper() + tok[1:] if tok else tok
        if prev_low in ACRONYM_BRANDS and re.match(r"^\d", word):
            if words:
                words[-1] = words[-1] + "-" + word
            else:
                words.append(word)
        else:
            words.append(word)
        prev_low = low
    name = " ".join(words).strip()
    if tag:
        tag_name = TAG_NAMES.get(tag.lower(), tag[:1].upper() + tag[1:])
        name = f"{name} ({tag_name})"
    return name or raw


def _normalize_preset(data: dict[str, Any], source: str) -> dict[str, Any] | None:
    if not isinstance(data, dict):
        return None
    pid = str(data.get("id") or "").strip().lower()
    if not pid or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,31}", pid):
        return None
    name = str(data.get("name") or pid).strip()
    api = normalize_api(data.get("api"))
    base_url = str(data.get("baseUrl") or "").strip()
    auth = str(data.get("auth") or ("none" if api == "openai-compatible" and "127.0.0.1" in base_url else "bearer")).strip()
    if auth not in ("bearer", "apiKey", "none"):
        auth = "bearer"
    fallback: list[dict[str, Any]] = []
    for item in data.get("fallbackModels") or []:
        if not isinstance(item, dict) or not str(item.get("id") or "").strip():
            continue
        mid = str(item["id"]).strip()
        exp = normalize_efforts(item.get("efforts") or []) if item.get("reasoning") else []
        fallback.append(
            {
                "id": mid,
                "name": str(item.get("name") or pretty_model_name(mid)),
                "reasoning": bool(item.get("reasoning")),
                "efforts": exp,
                "default": str(item.get("default") or pick_default_level(exp)) if exp else "",
                "context": int(item.get("context") or 0) or None,
                "maxOut": int(item.get("maxOut") or 0) or None,
                "inputs": normalize_inputs(item.get("inputs") or ["text"]),
            }
        )
    return {
        "id": pid,
        "name": name,
        "api": api,
        "baseUrl": base_url,
        "auth": auth,
        "keyRequired": bool(data.get("keyRequired", auth != "none")),
        "placeholder": bool(data.get("placeholder", False)),
        "notes": str(data.get("notes") or ""),
        "fallbackModels": fallback,
        "source": source,
        "custom": False,
    }


def load_presets() -> list[dict[str, Any]]:
    """All provider presets: built-in files, then user files, then two custom entries."""
    found: dict[str, dict[str, Any]] = {}
    for folder, source in ((paths.presets_dir(), "builtin"), (paths.user_presets_dir(), "user")):
        if not folder.exists():
            continue
        for file in sorted(folder.glob("*.json")):
            try:
                data = json.loads(file.read_text(encoding="utf-8"))
            except Exception:
                continue
            preset = _normalize_preset(data, source)
            if preset and preset["id"] not in found:
                found[preset["id"]] = preset

    def sort_key(pid: str) -> tuple[int, str]:
        if pid in BUILTIN_ORDER:
            return (BUILTIN_ORDER.index(pid), pid)
        return (len(BUILTIN_ORDER) + 1, pid)

    builtin_sorted = [found[k] for k in sorted(found, key=sort_key)]
    user_sorted = sorted(
        [p for p in found.values() if p.get("source") == "user"], key=lambda p: p["id"]
    )
    # user overrides builtin with the same id: show the user version only
    user_ids = {p["id"] for p in user_sorted}
    result = [p for p in builtin_sorted if p["source"] == "builtin" and p["id"] not in user_ids]
    result += user_sorted
    result.append(dict(CUSTOM_OPENAI))
    result.append(dict(CUSTOM_ANTHROPIC))
    return result


def find_preset(preset_id: str) -> dict[str, Any] | None:
    for preset in load_presets():
        if preset["id"] == preset_id:
            return preset
    return None


def fallback_map(preset: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {m["id"]: m for m in preset.get("fallbackModels") or []}


def save_user_preset(preset: dict[str, Any]) -> Path:
    """Persist a custom preset into the user's providers.d directory."""
    folder = paths.user_presets_dir()
    folder.mkdir(parents=True, exist_ok=True)
    pid = str(preset["id"]).strip().lower()
    data = {k: v for k, v in preset.items() if k not in ("source", "custom")}
    dest = folder / f"{pid}.json"
    dest.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return dest
