# -*- coding: utf-8 -*-
"""Fetch and normalize model catalogs from provider /models endpoints."""
from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request
from typing import Any

from .presets import pretty_model_name
from .vault import normalize_api, normalize_efforts, normalize_inputs, pick_default_level

USER_AGENT = "antigravity-byom/1.0"
MAX_BODY_SNIPPET = 240


class CatalogError(Exception):
    """Provider catalog request failed."""


def _get_json(url: str, headers: dict[str, str], timeout: float = 20.0) -> Any:
    req = urllib.request.Request(url, method="GET")
    for k, v in headers.items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as exc:
        snippet = ""
        try:
            snippet = exc.read().decode("utf-8", "replace")[:MAX_BODY_SNIPPET]
        except Exception:
            pass
        finally:
            try:
                exc.close()
            except Exception:
                pass
        snippet = " ".join(snippet.split())
        msg = f"HTTP {exc.code}"
        if snippet:
            msg += f": {snippet}"
        raise CatalogError(msg) from exc
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", exc)
        raise CatalogError(f"connection error: {reason}") from exc
    except (TimeoutError, socket.timeout) as exc:
        raise CatalogError("request timed out") from exc
    except OSError as exc:
        raise CatalogError(str(exc)) from exc
    try:
        return json.loads(raw.decode("utf-8", "replace"))
    except json.JSONDecodeError as exc:
        raise CatalogError("provider returned invalid JSON") from exc


def _dig(entry: dict[str, Any], path: str) -> Any:
    cur: Any = entry
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def _first_int(entry: dict[str, Any], paths: tuple[str, ...]) -> int | None:
    for path in paths:
        val = _dig(entry, path)
        if isinstance(val, bool):
            continue
        if isinstance(val, (int, float)) and val > 0:
            return int(val)
        if isinstance(val, str) and val.strip().isdigit():
            n = int(val.strip())
            if n > 0:
                return n
    return None


def extract_reasoning(entry: dict[str, Any]) -> tuple[bool, list[str], str]:
    """Best-effort reasoning detection from a /models entry.

    Returns (reasoning, efforts, default_level). Open-style catalogs (like
    PlusVibe) expose a rich reasoning_effort object; other providers may only
    have a boolean or supported_parameters list.
    """
    re_obj = entry.get("reasoning_effort")
    if isinstance(re_obj, dict):
        mode = str(re_obj.get("mode") or "").strip().lower()
        values = re_obj.get("values") or []
        if mode in ("ignored", "none", "disabled", "off", "unsupported") or not values:
            return False, [], ""
        efforts = normalize_efforts(values)
        if not efforts:
            return False, [], ""
        return True, efforts, pick_default_level(efforts)
    if isinstance(re_obj, (list, tuple)):
        efforts = normalize_efforts(re_obj)
        if efforts:
            return True, efforts, pick_default_level(efforts)
        return False, [], ""
    if isinstance(re_obj, str):
        v = normalize_efforts([re_obj])
        if v:
            return True, v, pick_default_level(v)

    caps = entry.get("capabilities")
    if isinstance(caps, dict):
        r = caps.get("reasoning")
        if isinstance(r, bool) and r:
            efforts = ["low", "medium", "high"]
            return True, efforts, "high"
        if isinstance(r, dict):
            efforts = normalize_efforts(r.get("values") or r.get("efforts") or [])
            if efforts:
                return True, efforts, pick_default_level(efforts)

    r = entry.get("reasoning")
    if isinstance(r, bool) and r:
        efforts = ["low", "medium", "high"]
        return True, efforts, "high"

    params = entry.get("supported_parameters")
    if isinstance(params, list):
        low = {str(x).lower() for x in params}
        if low & {"reasoning", "include_reasoning", "reasoning_effort", "reasoning_effort"}:
            efforts = ["low", "medium", "high"]
            return True, efforts, "high"

    return False, [], ""


def normalize_entry(entry: dict[str, Any]) -> dict[str, Any] | None:
    """Turn one raw /models entry into our normalized model-info dict."""
    if not isinstance(entry, dict):
        return None
    raw_id = entry.get("id") or entry.get("model") or entry.get("slug")
    if not isinstance(raw_id, str) or not raw_id.strip():
        return None
    mid = raw_id.strip()
    if mid.startswith("models/"):
        mid = mid[len("models/"):]
    display = entry.get("display_name") or entry.get("displayName") or entry.get("name")
    if not isinstance(display, str) or not display.strip() or display.strip().lower() in ("model", "default"):
        display = ""
    name = display.strip() if display else pretty_model_name(mid)

    reasoning, efforts, default_level = extract_reasoning(entry)

    ctx = _first_int(
        entry,
        (
            "context_length",
            "context_window",
            "max_context_length",
            "input_token_limit",
            "top_provider.context_length",
            "limits.context",
        ),
    )
    max_out = _first_int(
        entry,
        (
            "max_output_tokens",
            "max_completion_tokens",
            "output_token_limit",
            "top_provider.max_completion_tokens",
            "limits.max_output",
        ),
    )
    inputs: list[str] = []
    for path in ("architecture.input_modalities", "input_modalities", "modalities.input", "modalities"):
        val = _dig(entry, path)
        if isinstance(val, list) and val and all(isinstance(x, str) for x in val):
            inputs = normalize_inputs(val)
            break
    if not inputs:
        inputs = ["text"]

    return {
        "id": mid,
        "name": name,
        "reasoning": reasoning,
        "efforts": efforts,
        "default": default_level,
        "context": ctx,
        "maxOut": max_out,
        "inputs": inputs,
    }


def fetch_models(
    preset: dict[str, Any],
    api_key: str = "",
    base_url: str | None = None,
    timeout: float = 20.0,
) -> list[dict[str, Any]]:
    """Query the provider's model list. Raises CatalogError on failure."""
    api = normalize_api(preset.get("api"))
    key = str(api_key or "").strip()
    base = str(base_url or preset.get("baseUrl") or "").strip().rstrip("/")
    if not base.startswith(("http://", "https://")):
        raise CatalogError("base URL is empty or invalid")
    headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    if api == "anthropic-messages":
        url = base + ("/models" if base.endswith("/v1") else "/v1/models")
        if key:
            headers["x-api-key"] = key
        headers["anthropic-version"] = "2023-06-01"
    elif api in ("openai-compatible", "openai-responses"):
        url = base + "/models"
        if key:
            headers["Authorization"] = f"Bearer {key}"
    else:
        raise CatalogError(f"catalog fetch is not supported for api dialect {api!r}")

    data = _get_json(url, headers, timeout=timeout)
    if isinstance(data, list):
        entries = data
    elif isinstance(data, dict):
        entries = data.get("data") or data.get("models") or []
    else:
        entries = []
    if not isinstance(entries, list):
        raise CatalogError("unexpected /models response shape")

    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in entries:
        info = normalize_entry(raw)
        if not info or info["id"] in seen:
            continue
        seen.add(info["id"])
        out.append(info)
    return out


def info_to_model_kwargs(info: dict[str, Any], fallback: dict[str, Any] | None = None) -> dict[str, Any]:
    """Merge fetched model info with a curated preset fallback entry."""
    merged = {
        "id": info["id"],
        "name": info.get("name") or pretty_model_name(info["id"]),
        "reasoning": bool(info.get("reasoning")),
        "efforts": list(info.get("efforts") or []),
        "default": info.get("default") or "",
        "context": info.get("context"),
        "maxOut": info.get("maxOut"),
        "inputs": list(info.get("inputs") or ["text"]),
    }
    if fallback:
        merged["name"] = fallback.get("name") or merged["name"]
        merged["reasoning"] = bool(fallback.get("reasoning"))
        merged["efforts"] = list(fallback.get("efforts") or [])
        merged["default"] = fallback.get("default") or ""
        merged["context"] = fallback.get("context") or merged["context"]
        merged["maxOut"] = fallback.get("maxOut") or merged["maxOut"]
        merged["inputs"] = list(fallback.get("inputs") or merged["inputs"])
    return {
        "name": merged["name"],
        "reasoning": merged["reasoning"],
        "efforts": merged["efforts"],
        "default_level": merged["default"],
        "context": merged["context"],
        "max_out": merged["maxOut"],
        "inputs": merged["inputs"],
    }
