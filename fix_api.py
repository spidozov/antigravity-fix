# -*- coding: utf-8 -*-
"""API (BYOM) integration for Antigravity Fix via stock agy-byom + dynamic relay.

Does NOT patch any Antigravity binaries. Manages:
  - agy-byom bootstrap & gateway lifecycle (127.0.0.1:24180)
  - dynamic loopback proxy relay (127.0.0.1:24181)
  - vault CRUD (%APPDATA%\\agy-byom\\config.json) with atomic writes & backups
  - provider catalog normalization (human names, reasoning efforts, none -> off)
  - secrets are ALWAYS masked and never printed or logged
"""
from __future__ import annotations

import argparse
import base64
import getpass
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any

from api_byom import catalog, paths, presets, relay, tools, vault

LAUNCH_SCRIPT = Path(os.environ.get("APPDATA", "")) / "agy-byom" / "launch-antigravity.cmd"
_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
_DETACHED = (0x00000008 | 0x00000200 | 0x08000000) if os.name == "nt" else 0


def _empty_config() -> dict[str, Any]:
    return {
        "schemaVersion": 1,
        "server": {
            "host": "127.0.0.1",
            "port": tools.DEFAULT_PORT,
            "readTimeoutSec": 120,
            "writeTimeoutSec": 120,
            "upstreamTimeoutSec": 120,
            "logPrompts": False,
            "proxyUrl": "",
        },
        "providers": [],
    }


def _mask_key(val: str | None) -> str:
    return vault.mask_key(str(val or ""))


def _sanitize_provider(p: dict[str, Any]) -> dict[str, Any]:
    out = dict(p)
    if "apiKey" in out:
        out["apiKey"] = _mask_key(out.get("apiKey"))
    return out


def _gw_port(cfg: dict[str, Any] | None = None) -> int:
    try:
        if cfg is None:
            cfg = vault.load()
        return int(cfg.get("server", {}).get("port") or tools.DEFAULT_PORT)
    except Exception:
        return tools.DEFAULT_PORT


def _collect_status(relay_port: int = relay.DEFAULT_RELAY_PORT) -> dict[str, Any]:
    agy = tools.AgyByom()
    cfg: dict[str, Any] | None = None
    vault_error: str | None = None
    try:
        if paths.vault_path().exists():
            cfg = vault.load()
    except Exception as exc:
        vault_error = str(exc)

    gw_port = _gw_port(cfg)
    gw_alive = tools.AgyByom.gateway_alive(gw_port)
    gw_models = tools.AgyByom.gateway_models(gw_port) if gw_alive else None

    providers = (cfg or {}).get("providers") or []
    enabled_providers = [p for p in providers if p.get("enabled", True)]
    enabled_models = sum(
        sum(1 for m in (p.get("models") or []) if m.get("enabled", True))
        for p in enabled_providers
    )
    rst = relay.status(port=relay_port)
    state = rst.get("state") or {}
    up = state.get("upstream")
    if isinstance(up, dict) and up.get("scheme") and up.get("port"):
        upstream_str = f"{up['scheme']}://127.0.0.1:{up['port']}"
    else:
        upstream_str = "direct"

    return {
        "agy_byom_found": agy.exists(),
        "agy_byom_path": str(agy.exe),
        "vault_path": str(paths.vault_path()),
        "vault_exists": paths.vault_path().exists(),
        "vault_error": vault_error,
        "gateway_port": gw_port,
        "gateway_alive": gw_alive,
        "gateway_models_count": len(gw_models) if isinstance(gw_models, list) else 0,
        "providers_total": len(providers),
        "providers_enabled": len(enabled_providers),
        "models_enabled": enabled_models,
        "relay": {
            "url": rst.get("url"),
            "port": int(relay_port),
            "listening": bool(rst.get("listening")),
            "upstream": upstream_str,
            "state": state,
            "autostart": rst.get("autostart"),
        },
        "user_env": rst.get("user_env"),
        "gateway_proxy": str((cfg or {}).get("server", {}).get("proxyUrl") or ""),
        "launch_script_exists": LAUNCH_SCRIPT.exists(),
    }


def _print_status(st: dict[str, Any]) -> None:
    def mark(ok: bool) -> str:
        return "[OK]" if ok else "[--]"

    print(f"  {mark(st['agy_byom_found'])} agy-byom: {st['agy_byom_path']}")
    print(f"  {mark(st['vault_exists'])} vault:    {st['vault_path']}")
    if st.get("vault_error"):
        print(f"       vault error: {st['vault_error']}")
    print(f"  {mark(st['gateway_alive'])} gateway:  127.0.0.1:{st['gateway_port']} ({st['gateway_models_count']} models)")
    print(f"       providers: {st['providers_enabled']}/{st['providers_total']} enabled, {st['models_enabled']} models enabled")
    r = st["relay"]
    print(f"  {mark(r['listening'])} relay:    {r['url']} (upstream: {r['upstream']})")
    print(f"       AG_LS_PROXY (user env): {st.get('user_env') or '(not set)'}")
    print(f"       server.proxyUrl:        {st.get('gateway_proxy') or '(not set)'}")
    print(f"       relay autostart:        {r.get('autostart') or '(not set)'}")


# ------------------------------------------------------------------ commands
def cmd_status(args: argparse.Namespace) -> int:
    st = _collect_status(getattr(args, "port", relay.DEFAULT_RELAY_PORT))
    if getattr(args, "json", False):
        print(json.dumps(st, ensure_ascii=False, indent=2))
    else:
        print("Antigravity Fix :: API (BYOM) Status")
        _print_status(st)
    return 0


def cmd_start(args: argparse.Namespace) -> int:
    port = int(getattr(args, "port", relay.DEFAULT_RELAY_PORT))
    agy = tools.AgyByom()
    if not agy.exists():
        print("agy-byom is missing. Run: fix.cmd api setup")
        return 1
    gw_port = _gw_port()
    gw_ok = agy.ensure_gateway(port=gw_port)
    relay_ok = relay.start_background(port=port)
    print(f"gateway (127.0.0.1:{gw_port}): {'online' if gw_ok else 'failed'}")
    print(f"relay   (127.0.0.1:{port}): {'listening' if relay_ok else 'failed'}")
    return 0 if (gw_ok and relay_ok) else 1


def _upsert_provider(cfg: dict[str, Any], preset: dict[str, Any], api_key: str, base_url: str | None = None) -> tuple[dict[str, Any], int]:
    pid = str(preset.get("id") or "").strip().lower()
    url = str(base_url or preset.get("baseUrl") or "").strip().rstrip("/")
    auth = str(preset.get("auth") or "bearer")
    api = vault.normalize_api(preset.get("api"))
    fetched: list[dict[str, Any]] = []
    if url:
        try:
            fetched = catalog.fetch_models(preset, api_key=api_key, base_url=url)
        except catalog.CatalogError as exc:
            print(f"Warning: could not fetch /models from {pid} ({exc}). Using curated preset list if available.")

    curated_list = list(preset.get("models") or preset.get("fallbackModels") or [])
    curated_by_id = {str(m.get("id")): m for m in curated_list if m.get("id")}
    fetched_by_id = {m["id"]: m for m in fetched}

    # Build models: prefer curated selection when preset defines one (e.g. plusvibe's 10 models).
    taken_aliases: set[str] = set()
    for p in cfg.get("providers") or []:
        if str(p.get("id") or "").lower() == pid:
            continue
        for m in p.get("models") or []:
            if m.get("alias"):
                taken_aliases.add(str(m["alias"]))

    models_out: list[dict[str, Any]] = []
    if curated_list:
        for cm in curated_list:
            mid = str(cm.get("id") or "").strip()
            if not mid:
                continue
            fi = fetched_by_id.get(mid)
            merged = catalog.info_to_model_kwargs(fi, fallback=cm) if fi else dict(cm)
            # Ensure human-readable name and clean efforts (none -> off)
            alias = cm.get("alias") or vault.make_alias(pid, mid, taken_aliases)
            taken_aliases.add(alias)
            reasoning = bool(merged.get("reasoning"))
            efforts = merged.get("efforts") or (merged.get("thinking") or {}).get("efforts") or []
            default_lvl = merged.get("default") or (merged.get("thinking") or {}).get("defaultLevel") or ""
            models_out.append(
                vault.make_model(
                    mid,
                    name=cm.get("name") or merged.get("name"),
                    alias=alias,
                    reasoning=reasoning,
                    efforts=efforts if reasoning else None,
                    default_level=default_lvl if reasoning else None,
                    context=merged.get("context") or cm.get("contextWindow"),
                    max_out=merged.get("maxOut") or cm.get("maxOutputTokens"),
                    inputs=merged.get("inputs") or cm.get("inputs"),
                    enabled=bool(cm.get("enabled", True)),
                )
            )
    else:
        for fi in fetched:
            alias = vault.make_alias(pid, fi["id"], taken_aliases)
            models_out.append(
                vault.make_model(
                    fi["id"],
                    name=fi.get("name"),
                    alias=alias,
                    reasoning=bool(fi.get("reasoning")),
                    efforts=fi.get("efforts") if fi.get("reasoning") else None,
                    default_level=fi.get("default") if fi.get("reasoning") else None,
                    context=fi.get("context"),
                    max_out=fi.get("maxOut"),
                    inputs=fi.get("inputs"),
                    enabled=True,
                )
            )

    provider_entry: dict[str, Any] = {
        "id": pid,
        "name": str(preset.get("name") or pid),
        "api": api,
        "baseUrl": url,
        "auth": auth,
        "apiKey": api_key,
        "enabled": True,
        "models": models_out,
    }
    providers = [p for p in (cfg.get("providers") or []) if str(p.get("id") or "").lower() != pid]
    providers.append(provider_entry)
    cfg["providers"] = providers
    return provider_entry, len(models_out)


def cmd_providers(args: argparse.Namespace) -> int:
    action = args.prov_cmd
    if action == "list":
        try:
            cfg = vault.load()
        except Exception as exc:
            print(f"Vault error: {exc}")
            return 1
        provs = [_sanitize_provider(p) for p in (cfg.get("providers") or [])]
        if getattr(args, "json", False):
            print(json.dumps(provs, ensure_ascii=False, indent=2))
            return 0
        if not provs:
            print("No providers configured.")
            return 0
        for p in provs:
            st = "on " if p.get("enabled", True) else "off"
            mc = len(p.get("models") or [])
            print(f"  [{st}] {p.get('id'):<16} {p.get('api'):<18} {mc:>2} models  key={p.get('apiKey')}")
        return 0

    if action == "add":
        pid = str(args.id).strip().lower()
        if not vault.PROVIDER_ID_RE.match(pid):
            print(f"Invalid provider id: {pid!r}")
            return 2
        preset = presets.find_preset(pid) or {
            "id": pid,
            "name": args.name or pid,
            "api": args.api or "openai-compatible",
            "baseUrl": args.base_url or "",
            "auth": args.auth or "bearer",
            "models": [],
        }
        if args.base_url:
            preset = dict(preset, baseUrl=args.base_url)
        if args.api:
            preset = dict(preset, api=args.api)
        if args.auth:
            preset = dict(preset, auth=args.auth)

        api_key = ""
        if args.key_env:
            api_key = os.environ.get(args.key_env, "").strip()
        elif args.auth != "none" and sys.stdin.isatty():
            api_key = getpass.getpass(f"API key for {pid} (hidden): ").strip()
        if preset.get("auth") != "none" and not api_key:
            print("API key is required (use --key-env VAR or run interactively).")
            return 2

        cfg = vault.load() if paths.vault_path().exists() else _empty_config()
        entry, count = _upsert_provider(cfg, preset, api_key, base_url=preset.get("baseUrl"))
        backup = vault.save(cfg)
        gw_reloaded = tools.AgyByom.reload_gateway(_gw_port(cfg))
        print(f"Saved provider '{entry['id']}' with {count} models (key={_mask_key(api_key)}).")
        if backup:
            print(f"Backup: {backup.name}")
        print(f"Gateway reload: {'ok' if gw_reloaded else 'skipped (gateway offline)'}")
        return 0

    if action == "remove":
        pid = str(args.id).strip().lower()
        cfg = vault.load()
        before = len(cfg.get("providers") or [])
        cfg["providers"] = [p for p in (cfg.get("providers") or []) if str(p.get("id") or "").lower() != pid]
        if len(cfg["providers"]) == before:
            print(f"Provider '{pid}' not found.")
            return 1
        vault.save(cfg)
        tools.AgyByom.reload_gateway(_gw_port(cfg))
        print(f"Removed provider '{pid}'.")
        return 0

    if action == "toggle":
        pid = str(args.id).strip().lower()
        cfg = vault.load()
        hit = None
        for p in cfg.get("providers") or []:
            if str(p.get("id") or "").lower() == pid:
                p["enabled"] = not bool(p.get("enabled", True))
                hit = p
                break
        if hit is None:
            print(f"Provider '{pid}' not found.")
            return 1
        vault.save(cfg)
        tools.AgyByom.reload_gateway(_gw_port(cfg))
        print(f"Provider '{pid}' is now {'enabled' if hit['enabled'] else 'disabled'}.")
        return 0

    return 2


def cmd_models(args: argparse.Namespace) -> int:
    try:
        cfg = vault.load()
    except Exception as exc:
        print(f"Vault error: {exc}")
        return 1
    flt = (getattr(args, "provider", None) or "").strip().lower()
    rows: list[dict[str, Any]] = []
    for p in cfg.get("providers") or []:
        pid = str(p.get("id") or "")
        if flt and pid.lower() != flt:
            continue
        for m in p.get("models") or []:
            th = m.get("thinking") or {}
            rows.append({
                "provider": pid,
                "id": m.get("id"),
                "name": m.get("displayName") or m.get("name") or m.get("id"),
                "enabled": bool(m.get("enabled", True)),
                "reasoning": bool(m.get("reasoning")),
                "efforts": th.get("efforts") or [],
                "defaultLevel": th.get("defaultLevel") or "",
                "contextWindow": m.get("contextWindow"),
                "maxOutputTokens": m.get("maxOutputTokens"),
            })
    if getattr(args, "json", False):
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    if not rows:
        print("No models found.")
        return 0
    for r in rows:
        st = "on " if r["enabled"] else "off"
        eff = f"efforts={','.join(r['efforts'])} default={r['defaultLevel']}" if r["reasoning"] else "non-reasoning"
        print(f"  [{st}] {r['provider']:<10} {r['name']:<32} {eff}")
    return 0


def cmd_relay(args: argparse.Namespace) -> int:
    port = int(getattr(args, "port", relay.DEFAULT_RELAY_PORT))
    action = args.relay_cmd
    if action == "run":
        relay.run_server(port=port)
        return 0
    if action == "install":
        res = relay.install(port=port, restart=bool(getattr(args, "restart", False)))
        if getattr(args, "json", False):
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(f"Relay install ({res.get('url')}):")
            print(f"  autostart: {res.get('autostart')}")
            print(f"  started:   {res.get('started')} (managed={res.get('managed')})")
            if "restarted" in res:
                print(f"  restarted: {res.get('restarted')}")
            if res.get("error"):
                print(f"  error:     {res.get('error')}")
            print(f"  env:       {res.get('env')} ({relay.ENV_NAME}={res.get('url')})")
            print(f"  proxyUrl:  {res.get('gateway_proxy')} (reloaded={res.get('reloaded')})")
        return 0 if res.get("started") else 1
    if action == "status":
        res = relay.status(port=port)
        if getattr(args, "json", False):
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            st = res.get("state") or {}
            up = st.get("upstream")
            up_s = f"{up['scheme']}://127.0.0.1:{up['port']}" if isinstance(up, dict) and up.get("port") else "direct"
            print(f"Relay {res.get('url')}: {'listening' if res.get('listening') else 'stopped'}")
            print(f"  upstream:        {up_s}")
            print(f"  AG_LS_PROXY:     {res.get('user_env') or '(not set)'}")
            print(f"  server.proxyUrl: {res.get('gateway_proxy') or '(not set)'}")
            print(f"  autostart:       {res.get('autostart') or '(not set)'}")
        return 0
    if action == "uninstall":
        res = relay.uninstall(port=port)
        if getattr(args, "json", False):
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print("Relay uninstalled:", json.dumps(res, ensure_ascii=False))
        return 0
    return 2


def _probe_relay_connect(relay_port: int, attempts: int = 2, timeout: float = 12.0) -> tuple[bool, str]:
    url = "https://oauth2.googleapis.com/token"
    proxy = f"http://127.0.0.1:{int(relay_port)}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({"https": proxy, "http": proxy}))
    req = urllib.request.Request(url, method="GET", headers={"User-Agent": "antigravity-fix/1.0"})
    last = ""
    for _ in range(max(1, int(attempts))):
        try:
            with opener.open(req, timeout=timeout) as resp:
                return True, f"HTTP {resp.status}"
        except urllib.error.HTTPError as exc:
            # 400/404/405 proves the TLS tunnel through the relay reached Google cleanly.
            return True, f"HTTP {exc.code}"
        except Exception as exc:
            last = str(exc)
    return False, last


def cmd_verify(args: argparse.Namespace) -> int:
    port = int(getattr(args, "port", relay.DEFAULT_RELAY_PORT))
    st = _collect_status(relay_port=port)
    gw_port = st["gateway_port"]
    gw_models = tools.AgyByom.gateway_models(gw_port, timeout=3.0) or []
    relay_ok, relay_msg = _probe_relay_connect(port) if st["relay"]["listening"] else (False, "relay not listening")
    expected_proxy = relay.relay_url(port=port)
    env_ok = (st.get("user_env") or "") == expected_proxy
    gw_proxy_ok = (st.get("gateway_proxy") or "") == expected_proxy

    checks = {
        "gateway_alive": bool(st["gateway_alive"]),
        "gateway_models_count": len(gw_models),
        "relay_listening": bool(st["relay"]["listening"]),
        "relay_tunnel_ok": relay_ok,
        "relay_tunnel_detail": relay_msg,
        "user_env_matches_relay": env_ok,
        "server_proxy_matches_relay": gw_proxy_ok,
    }
    ok_all = (
        checks["gateway_alive"]
        and checks["gateway_models_count"] > 0
        and checks["relay_listening"]
        and checks["relay_tunnel_ok"]
        and env_ok
        and gw_proxy_ok
    )
    if getattr(args, "json", False):
        print(json.dumps({"ok": ok_all, **checks}, ensure_ascii=False, indent=2))
    else:
        def mark(v: bool) -> str:
            return "[OK]" if v else "[FAIL]"
        print("Antigravity Fix :: API Verify")
        print(f"  {mark(checks['gateway_alive'])} gateway 127.0.0.1:{gw_port}")
        print(f"  {mark(checks['gateway_models_count'] > 0)} gateway models: {checks['gateway_models_count']}")
        print(f"  {mark(checks['relay_listening'])} relay listening 127.0.0.1:{port}")
        print(f"  {mark(checks['relay_tunnel_ok'])} relay CONNECT oauth2.googleapis.com: {relay_msg}")
        print(f"  {mark(env_ok)} user env AG_LS_PROXY = {st.get('user_env') or '(not set)'}")
        print(f"  {mark(gw_proxy_ok)} server.proxyUrl = {st.get('gateway_proxy') or '(not set)'}")
        if not ok_all:
            print("  Hint: run 'fix.cmd api setup' and restart Antigravity if env changed.")
    return 0 if ok_all else 1


def cmd_setup(args: argparse.Namespace) -> int:
    port = int(getattr(args, "port", relay.DEFAULT_RELAY_PORT))
    agy = tools.AgyByom()
    if not agy.exists():
        print("Installing agy-byom via npx...")
        rc, out = tools.AgyByom.install_agy_byom()
        if rc != 0:
            print(f"Failed to install agy-byom (exit {rc}): {out.strip()}")
            return rc or 1

    gw_port = _gw_port()
    if not agy.ensure_gateway(port=gw_port):
        print(f"Warning: gateway did not respond on 127.0.0.1:{gw_port}")

    if getattr(args, "provider", None):
        pid = str(args.provider).strip().lower()
        preset = presets.find_preset(pid)
        if not preset:
            print(f"Unknown preset '{pid}'. Use: fix.cmd api providers add {pid} --base-url URL --key-env VAR")
            return 2
        api_key = os.environ.get(args.key_env, "").strip() if getattr(args, "key_env", None) else ""
        if preset.get("auth") != "none" and not api_key and sys.stdin.isatty():
            api_key = getpass.getpass(f"API key for {pid} (hidden): ").strip()
        if preset.get("auth") != "none" and not api_key:
            print("API key is required for provider setup.")
            return 2
        cfg = vault.load() if paths.vault_path().exists() else _empty_config()
        entry, count = _upsert_provider(cfg, preset, api_key)
        vault.save(cfg)
        print(f"Configured provider '{entry['id']}' ({count} models, key={_mask_key(api_key)}).")

    rres = relay.install(port=port)
    print(f"Relay configured at {rres.get('url')} (started={rres.get('started')}, env={rres.get('env')}).")
    tools.AgyByom.reload_gateway(_gw_port())
    rc_sync, out_sync = agy.sync()
    print(f"sync-antigravity: exit {rc_sync}")
    if rc_sync != 0 and out_sync.strip():
        print(out_sync.strip()[:300])

    rc_ver = cmd_verify(argparse.Namespace(port=port, json=False))
    if not getattr(args, "no_restart", False) and sys.stdin.isatty():
        ans = input("Restart Antigravity now to load models? [y/N]: ").strip().lower()
        if ans in ("y", "yes", "д", "да"):
            cmd_restart(argparse.Namespace(yes=True))
    return rc_ver


RESTART_PS = r"""
$ErrorActionPreference = 'SilentlyContinue'
$log = Join-Path $env:APPDATA 'agy-byom\antigravity-relaunch.log'
function Write-RLog([string]$m) {
  try {
    $dir = Split-Path -Parent $log
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    Add-Content -Path $log -Value ("[{0}] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m) -Encoding UTF8
  } catch {}
}
Write-RLog 'restart requested'
$env:AG_LS_PROXY = __RELAY__
# 1) polite close of the main window(s)
Get-Process -Name Antigravity -ErrorAction SilentlyContinue | ForEach-Object {
  if ($_.MainWindowHandle -ne 0) { [void]$_.CloseMainWindow() }
}
$deadline = (Get-Date).AddSeconds(10)
while ((Get-Date) -lt $deadline) {
  if (-not (Get-Process -Name Antigravity -ErrorAction SilentlyContinue)) { break }
  Start-Sleep -Milliseconds 400
}
# 2) force-stop leftovers (Electron helpers and the old language server)
Get-Process -Name Antigravity,language_server -ErrorAction SilentlyContinue | ForEach-Object {
  try { $_.Kill() } catch {}
}
$deadline = (Get-Date).AddSeconds(10)
while ((Get-Date) -lt $deadline) {
  if (-not (Get-Process -Name Antigravity,language_server -ErrorAction SilentlyContinue)) { break }
  Start-Sleep -Milliseconds 300
}
$left = @(Get-Process -Name Antigravity,language_server -ErrorAction SilentlyContinue).Count
if ($left -gt 0) { Write-RLog "failed: $left process(es) still alive"; exit 3 }
Write-RLog 'processes stopped; launching Antigravity'
$launch = __LAUNCH__
if (-not (Test-Path $launch)) { Write-RLog "failed: launcher not found: $launch"; exit 4 }
Start-Process -FilePath $launch -WindowStyle Hidden
exit 0
"""


def _ps_quote(value: str) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _build_restart_script(relay_url: str, launch_script: Path) -> str:
    return (
        RESTART_PS.replace("__RELAY__", _ps_quote(relay_url)).replace(
            "__LAUNCH__", _ps_quote(str(launch_script))
        )
    )


def _is_admin() -> bool:
    if os.name != "nt":
        return False
    try:
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _antigravity_running() -> bool:
    try:
        proc = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq Antigravity.exe", "/FO", "CSV", "/NH"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            timeout=8,
            creationflags=_NO_WINDOW,
        )
        return b"Antigravity.exe" in (proc.stdout or b"")
    except (OSError, subprocess.SubprocessError):
        return False


def cmd_restart(args: argparse.Namespace) -> int:
    """Close Antigravity (WM_CLOSE, then kill leftovers) and reopen it.

    Antigravity runs elevated because of the RUNASADMIN compatibility flag, so
    a non-elevated fix.cmd asks for one UAC confirmation and performs the close
    and relaunch in an elevated helper.  Waits until the old processes are gone
    (Electron allows only one instance) and launches via launch-antigravity.cmd
    with AG_LS_PROXY set to the relay URL.
    """
    if os.name != "nt":
        print("Restart helper is Windows-only.")
        return 1
    if not getattr(args, "yes", False) and sys.stdin.isatty():
        ans = input("Restart Antigravity (close and reopen)? [y/N]: ").strip().lower()
        if ans not in ("y", "yes", "д", "да"):
            print("Cancelled.")
            return 0
    relay_url = relay.relay_url(port=int(getattr(args, "port", relay.DEFAULT_RELAY_PORT)))
    try:
        cfg = vault.load()
        proxy = str(cfg.get("server", {}).get("proxyUrl") or "")
        if proxy:
            relay_url = proxy
    except Exception:
        pass
    if not LAUNCH_SCRIPT.exists():
        print(f"Launcher not found: {LAUNCH_SCRIPT}")
        return 1

    script = _build_restart_script(relay_url, LAUNCH_SCRIPT)
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    if _is_admin():
        cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded]
    else:
        inner = (
            "try { "
            "$p = Start-Process -FilePath 'powershell.exe' -Verb RunAs -PassThru -Wait -WindowStyle Hidden "
            f"-ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-EncodedCommand','{encoded}'; "
            "exit $p.ExitCode "
            "} catch { Write-Output $_.Exception.Message; exit 1223 }"
        )
        cmd = ["powershell", "-NoProfile", "-Command", inner]
    if not getattr(args, "yes", False):
        print("Confirm the UAC prompt to restart Antigravity...")
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            timeout=180,
            creationflags=_NO_WINDOW,
        )
    except subprocess.TimeoutExpired:
        print("Restart timed out: the UAC prompt was not confirmed or Antigravity did not close.")
        return 1
    except OSError as exc:
        print(f"Restart failed: {exc}")
        return 1

    out = (proc.stdout or b"").decode("utf-8", "replace").strip()
    rc = proc.returncode
    if rc == 1223:
        print("Restart cancelled: administrator confirmation was declined.")
        return 1
    if rc != 0:
        detail = f": {out[:300]}" if out else ""
        print(f"Restart failed (exit {rc}){detail}")
        return 1
    deadline = time.time() + 15.0
    while time.time() < deadline:
        if _antigravity_running():
            print("Antigravity relaunched.")
            return 0
        time.sleep(0.4)
    print("Restart script finished, but Antigravity is not running yet.")
    return 1


DEFAULT_CLOSEDAI_API = "https://closedcode.topsecretvpn.online"


def _verify_antigravity_client() -> tuple[bool, str]:
    agy = tools.AgyByom()
    if not agy.exists():
        return False, f"Antigravity BYOM layer not found ({agy.exe}). Run: fix.cmd api setup"
    return True, str(agy.exe)


def cmd_login(args: argparse.Namespace) -> int:
    ok, detail = _verify_antigravity_client()
    if not ok:
        print(f"[DENIED] {detail}")
        return 2
    client = "antigravity"
    api_base = str(getattr(args, "api_url", DEFAULT_CLOSEDAI_API) or DEFAULT_CLOSEDAI_API).rstrip("/")
    timeout_sec = max(30, min(600, int(getattr(args, "timeout", 180) or 180)))
    req = urllib.request.Request(
        f"{api_base}/api/codex/auth/start",
        data=json.dumps({"client": client}).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-ClosedAI-Client": client,
            "User-Agent": f"closedai-{client}/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15.0) as resp:
            start_data = json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:200] if exc.fp else ""
        print(f"Auth start failed (HTTP {exc.code}): {body}")
        return 1
    except Exception as exc:
        print(f"Auth start failed: {exc}")
        return 1

    code = str(start_data.get("code") or "")
    deep_link = str(start_data.get("deep_link") or "")
    if not code or not deep_link:
        print("Auth start returned invalid response.")
        return 1

    print(f"Client verified: {client} ({detail})")
    print(f"Open in Telegram and press confirm: {deep_link}")
    if not getattr(args, "no_browser", False):
        try:
            webbrowser.open(deep_link)
        except Exception:
            pass

    print(f"Waiting for confirmation in @closed_aibot (timeout {timeout_sec}s)...")
    deadline = time.time() + timeout_sec
    poll_url = f"{api_base}/api/codex/auth/poll?code={code}"
    while time.time() < deadline:
        time.sleep(2.0)
        try:
            with urllib.request.urlopen(poll_url, timeout=10.0) as resp:
                pdata = json.loads(resp.read().decode("utf-8", "replace"))
        except Exception:
            continue
        status = pdata.get("status")
        if status == "authorized" and pdata.get("token"):
            token = str(pdata["token"]).strip()
            user = pdata.get("user") or {}
            preset = presets.find_preset("closedai") or {
                "id": "closedai",
                "name": "ClosedAI",
                "api": "openai-compatible",
                "baseUrl": f"{api_base}/v1",
                "auth": "bearer",
                "models": [],
            }
            cfg = vault.load() if paths.vault_path().exists() else _empty_config()
            entry, count = _upsert_provider(cfg, preset, token, base_url=f"{api_base}/v1")
            bkp = vault.save(cfg)
            reloaded = tools.AgyByom.reload_gateway(_gw_port(cfg))
            uname = user.get("username")
            who = f"@{uname}" if uname else f"id{user.get('tg_id', '?')}"
            print(f"[OK] Authorized {who} (plan: {user.get('plan_title') or pdata.get('plan') or '—'})")
            print(f"     client={client}, provider={entry['id']}, models={count}, key={_mask_key(token)}")
            if bkp:
                print(f"     backup={bkp.name}")
            print(f"     gateway reload: {'ok' if reloaded else 'skipped (offline)'}")
            return 0
        if status in ("cancelled", "expired", "claimed"):
            print(f"Authorization ended with status: {status}")
            return 1
    print("Timed out waiting for Telegram confirmation.")
    return 1


def cmd_uninstall(args: argparse.Namespace) -> int:
    port = int(getattr(args, "port", relay.DEFAULT_RELAY_PORT))
    res = relay.uninstall(port=port)
    print(f"Relay stopped={res.get('stopped')}, env_removed={res.get('env_removed')}, autostart_removed={res.get('autostart_removed')}")
    if getattr(args, "purge", False):
        if not getattr(args, "yes", False) and sys.stdin.isatty():
            ans = input("PURGE all providers from vault config.json? [y/N]: ").strip().lower()
            if ans not in ("y", "yes", "д", "да"):
                print("Purge cancelled.")
                return 0
        if paths.vault_path().exists():
            cfg = vault.load()
            cfg["providers"] = []
            vault.save(cfg)
            tools.AgyByom.reload_gateway(_gw_port(cfg))
            print("Providers cleared from vault (backup saved).")
    return 0


def register_subparser(sub: Any) -> None:
    p = sub.add_parser("api", help="API (BYOM): agy-byom gateway, providers, dynamic relay")
    ap_sub = p.add_subparsers(dest="api_cmd")

    s = ap_sub.add_parser("status", help="summary of agy-byom, gateway, relay, env, and proxy")
    s.add_argument("--port", type=int, default=relay.DEFAULT_RELAY_PORT)
    s.add_argument("--json", action="store_true")

    s = ap_sub.add_parser("start", help="ensure gateway and relay are running")
    s.add_argument("--port", type=int, default=relay.DEFAULT_RELAY_PORT)

    s = ap_sub.add_parser("setup", help="install/start agy-byom, optional provider, relay, sync, verify")
    s.add_argument("--provider", default=None, help="preset id (e.g. plusvibe)")
    s.add_argument("--key-env", default=None, help="environment variable containing API key")
    s.add_argument("--port", type=int, default=relay.DEFAULT_RELAY_PORT)
    s.add_argument("--no-restart", action="store_true")

    s = ap_sub.add_parser("verify", help="verify gateway models, relay tunnel, env, and proxyUrl")
    s.add_argument("--port", type=int, default=relay.DEFAULT_RELAY_PORT)
    s.add_argument("--json", action="store_true")

    s = ap_sub.add_parser("restart", help="restart Antigravity (close, wait, reopen via launch-antigravity.cmd)")
    s.add_argument("--yes", action="store_true", help="do not ask for confirmation (UAC may still be required)")
    s.add_argument("--port", type=int, default=relay.DEFAULT_RELAY_PORT)

    s = ap_sub.add_parser("uninstall", help="stop relay, remove autostart/env, clear proxyUrl")
    s.add_argument("--port", type=int, default=relay.DEFAULT_RELAY_PORT)
    s.add_argument("--purge", action="store_true", help="also clear providers from vault")
    s.add_argument("--yes", action="store_true")

    s = ap_sub.add_parser("models", help="list configured models")
    s.add_argument("--provider", default=None)
    s.add_argument("--json", action="store_true")

    sp = ap_sub.add_parser("providers", help="manage vault providers")
    sp_sub = sp.add_subparsers(dest="prov_cmd")
    l = sp_sub.add_parser("list", help="list providers")
    l.add_argument("--json", action="store_true")
    a = sp_sub.add_parser("add", help="add or update a provider")
    a.add_argument("id")
    a.add_argument("--name", default=None)
    a.add_argument("--api", default=None)
    a.add_argument("--base-url", default=None)
    a.add_argument("--auth", default=None)
    a.add_argument("--key-env", default=None)
    r = sp_sub.add_parser("remove", help="remove a provider")
    r.add_argument("id")
    t = sp_sub.add_parser("toggle", help="toggle a provider enabled/disabled")
    t.add_argument("id")

    sr = ap_sub.add_parser("relay", help="manage dynamic proxy relay")
    sr_sub = sr.add_subparsers(dest="relay_cmd")
    for name in ("install", "status", "uninstall", "run"):
        rn = sr_sub.add_parser(name)
        rn.add_argument("--port", type=int, default=relay.DEFAULT_RELAY_PORT)
        rn.add_argument("--json", action="store_true")
        if name == "install":
            rn.add_argument("--restart", action="store_true", help="restart the relay even if it is already running")

    sl = ap_sub.add_parser("login", help="Telegram bot auth for Antigravity via ClosedAI")
    sl.add_argument("--api-url", default=DEFAULT_CLOSEDAI_API, help="ClosedAI API origin")
    sl.add_argument("--timeout", type=int, default=180, help="seconds to wait for confirmation")
    sl.add_argument("--no-browser", action="store_true", help="do not auto-open deep link")


def dispatch(args: argparse.Namespace) -> int:
    sub = getattr(args, "api_cmd", None)
    if sub == "status":
        return cmd_status(args)
    if sub == "start":
        return cmd_start(args)
    if sub == "setup":
        return cmd_setup(args)
    if sub == "verify":
        return cmd_verify(args)
    if sub == "restart":
        return cmd_restart(args)
    if sub == "login":
        return cmd_login(args)
    if sub == "uninstall":
        return cmd_uninstall(args)
    if sub == "models":
        return cmd_models(args)
    if sub == "providers":
        return cmd_providers(args)
    if sub == "relay":
        return cmd_relay(args)
    return cmd_status(args)


def api_menu() -> int:
    while True:
        print()
        print("  --- API (BYOM) ---")
        print("  [1] Status")
        print("  [2] Setup (agy-byom + relay + sync + verify)")
        print("  [3] Providers list")
        print("  [4] Models list")
        print("  [5] Relay install")
        print("  [6] Relay status")
        print("  [7] Relay uninstall")
        print("  [8] Verify")
        print("  [9] Restart Antigravity")
        print("  [10] Login via Telegram (@closed_aibot)")
        print("  [0] Back")
        try:
            ch = input("  Choice: ").strip()
        except (EOFError, KeyboardInterrupt):
            return 0
        if ch in ("0", "q", "Q"):
            return 0
        if ch == "1":
            cmd_status(argparse.Namespace(port=relay.DEFAULT_RELAY_PORT, json=False))
        elif ch == "2":
            cmd_setup(argparse.Namespace(provider=None, key_env=None, port=relay.DEFAULT_RELAY_PORT, no_restart=False))
        elif ch == "3":
            cmd_providers(argparse.Namespace(prov_cmd="list", json=False))
        elif ch == "4":
            cmd_models(argparse.Namespace(provider=None, json=False))
        elif ch == "5":
            cmd_relay(argparse.Namespace(relay_cmd="install", port=relay.DEFAULT_RELAY_PORT, json=False))
        elif ch == "6":
            cmd_relay(argparse.Namespace(relay_cmd="status", port=relay.DEFAULT_RELAY_PORT, json=False))
        elif ch == "7":
            cmd_relay(argparse.Namespace(relay_cmd="uninstall", port=relay.DEFAULT_RELAY_PORT, json=False))
        elif ch == "8":
            cmd_verify(argparse.Namespace(port=relay.DEFAULT_RELAY_PORT, json=False))
        elif ch == "9":
            cmd_restart(argparse.Namespace(yes=False))
        elif ch == "10":
            cmd_login(argparse.Namespace(api_url=DEFAULT_CLOSEDAI_API, timeout=180, no_browser=False))
        else:
            print("  Unknown choice.")
