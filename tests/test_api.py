# -*- coding: utf-8 -*-
"""Offline unit tests for antigravity-fix API (BYOM) integration.

Zero network calls, zero real API keys (dummy values only).
"""
from __future__ import annotations

import argparse
import contextlib
import base64
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import fix
import fix_api
from api_byom import catalog, paths, presets, relay, vault


class VaultAndCatalogTests(unittest.TestCase):
    def test_normalize_efforts_maps_none_to_off(self):
        self.assertEqual(
            vault.normalize_efforts(["none", "minimal", "high", "max", "unknown"]),
            ["off", "minimal", "high", "max"],
        )

    def test_make_model_non_reasoning_clears_thinking(self):
        m = vault.make_model("deepseek-v4.1-flash-1214-uncensored", name="DeepSeek Uncensored", reasoning=False, context=1000000, max_out=131072)
        self.assertFalse(m["reasoning"])
        self.assertIn(m["thinking"]["mode"], ("", "off"))
        self.assertFalse(m["thinking"]["efforts"])
        self.assertEqual(m["thinking"]["defaultLevel"], "")

    def test_make_model_reasoning_sets_thinking_and_default(self):
        m = vault.make_model("gpt-6.2-sol", name="GPT-6.2 Sol", reasoning=True, efforts=["low", "medium", "high", "xhigh", "max"])
        self.assertTrue(m["reasoning"])
        self.assertEqual(m["thinking"]["mode"], "enabled")
        self.assertEqual(m["thinking"]["defaultLevel"], "high")
        self.assertEqual(m["thinking"]["efforts"], ["low", "medium", "high", "xhigh", "max"])

    def test_catalog_normalize_entry_plusvibe_shape(self):
        raw = {
            "id": "deepseek-v4.1-flash-1214",
            "display_name": "DeepSeek V4.1 Flash 1214",
            "context_length": 600000,
            "max_output_tokens": 393216,
            "reasoning_effort": {"mode": "supported", "values": ["none", "minimal", "low", "medium", "high", "max"]},
            "input_modalities": ["text"],
        }
        info = catalog.normalize_entry(raw)
        self.assertIsNotNone(info)
        self.assertEqual(info["name"], "DeepSeek V4.1 Flash 1214")
        self.assertTrue(info["reasoning"])
        self.assertEqual(info["efforts"], ["off", "minimal", "low", "medium", "high", "max"])
        self.assertEqual(info["default"], "high")
        self.assertEqual(info["context"], 600000)
        self.assertEqual(info["maxOut"], 393216)

    def test_vault_save_creates_backup_and_is_atomic(self):
        with tempfile.TemporaryDirectory() as td:
            vp = Path(td) / "config.json"
            with mock.patch.dict(os.environ, {"BYOM_VAULT": str(vp)}):
                cfg1 = fix_api._empty_config()
                vault.save(cfg1)
                self.assertTrue(vp.exists())

                cfg2 = vault.load()
                cfg2["providers"].append({
                    "id": "dummy",
                    "name": "Dummy",
                    "api": "openai-compatible",
                    "baseUrl": "https://example.invalid/v1",
                    "auth": "bearer",
                    "apiKey": "sk-test-dummy-1234567890",
                    "enabled": True,
                    "models": [],
                })
                bkp = vault.save(cfg2)
                self.assertIsNotNone(bkp)
                self.assertTrue(bkp.exists())
                loaded = vault.load()
                self.assertEqual(len(loaded["providers"]), 1)

    def test_secret_masking_never_exposes_key(self):
        secret = "sk-live-secret-abcdef1234567890"
        masked = fix_api._mask_key(secret)
        self.assertNotIn("secret-abcdef", masked)

    def test_plusvibe_preset_has_10_models_and_no_hydrogen(self):
        pv = presets.find_preset("plusvibe")
        self.assertIsNotNone(pv)
        ids = [m["id"] for m in (pv.get("models") or pv.get("fallbackModels") or []) if m.get("enabled", True)]
        self.assertGreaterEqual(len(ids), 9)
        self.assertNotIn("google/gemini-4-hydrogen", ids)

    def test_closedai_preset_points_to_live_gateway(self):
        ca = presets.find_preset("closedai")
        self.assertIsNotNone(ca)
        self.assertEqual(ca.get("baseUrl"), "https://closedcode.topsecretvpn.online/v1")
        self.assertEqual(ca.get("api"), "openai-compatible")
        self.assertFalse(ca.get("placeholder"))
        self.assertTrue(ca.get("keyRequired", True))


class RelayTests(unittest.TestCase):
    def test_parse_netstat_and_tasklist(self):
        netstat = (
            "  TCP    127.0.0.1:10808        0.0.0.0:0              LISTENING       4321\n"
            "  TCP    127.0.0.1:24180        0.0.0.0:0              LISTENING       1111\n"
            "  TCP    0.0.0.0:445            0.0.0.0:0              LISTENING       4\n"
        )
        listeners = relay.parse_netstat_listeners(netstat)
        self.assertIn((10808, 4321), listeners)
        self.assertIn((24180, 1111), listeners)

        tasklist = '"v2rayN.exe","4321","Console","1","50,000 K"\n"explorer.exe","900","Console","1","80,000 K"\n'
        procs = relay.parse_tasklist(tasklist)
        self.assertEqual(procs[4321], "v2rayN.exe")

    def test_detect_protocol_fake_socks5(self):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.bind(("127.0.0.1", 0))
        srv.listen(4)
        srv.settimeout(0.5)
        port = srv.getsockname()[1]
        stop = threading.Event()

        def serve():
            try:
                while not stop.is_set():
                    try:
                        conn, _ = srv.accept()
                    except socket.timeout:
                        continue
                    data = conn.recv(8)
                    if data.startswith(b"\x05"):
                        conn.sendall(b"\x05\x00")
                    conn.close()
            finally:
                srv.close()

        t = threading.Thread(target=serve, daemon=True)
        t.start()
        try:
            self.assertEqual(relay.detect_protocol(port, timeout=1.0), "socks5")
        finally:
            stop.set()
            t.join(timeout=2.0)

    def test_detect_protocol_fake_http(self):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.bind(("127.0.0.1", 0))
        srv.listen(4)
        srv.settimeout(0.5)
        port = srv.getsockname()[1]
        stop = threading.Event()

        def serve():
            try:
                while not stop.is_set():
                    try:
                        conn, _ = srv.accept()
                    except socket.timeout:
                        continue
                    data = conn.recv(128)
                    if data.startswith(b"CONNECT") or data.startswith(b"GET") or data.startswith(b"HEAD"):
                        conn.sendall(b"HTTP/1.1 400 Bad Request\r\n\r\n")
                    conn.close()
            finally:
                srv.close()

        t = threading.Thread(target=serve, daemon=True)
        t.start()
        try:
            self.assertEqual(relay.detect_protocol(port, timeout=1.0), "http")
        finally:
            stop.set()
            t.join(timeout=2.0)

    def test_resolver_revalidates_cached_upstream_without_full_rescan(self):
        now = [0.0]
        scans = []
        calls = []

        def candidates():
            scans.append(1)
            return [10808, 7890]

        state = {10808: "socks5", 7890: "http"}

        def detector(port):
            calls.append(port)
            return state.get(port)

        r = relay.UpstreamResolver(
            candidates_fn=candidates,
            refresh_interval=8.0,
            detector=detector,
            clock=lambda: now[0],
        )
        self.assertEqual(r.current(), (10808, "socks5"))
        self.assertEqual(len(scans), 1)
        n_calls = len(calls)
        now[0] = 9.0
        self.assertEqual(r.current(), (10808, "socks5"))
        self.assertEqual(len(scans), 1, "cached upstream must be re-validated without a full scan")
        self.assertGreater(len(calls), n_calls)

        # Cached upstream dies: full discovery runs and picks the next live one.
        now[0] = 18.0
        state[10808] = None
        self.assertEqual(r.current(), (7890, "http"))
        self.assertEqual(len(scans), 2)

    def test_autostart_points_to_fix_py_not_byom_py(self):
        cmd = relay.autostart_command()
        self.assertIn("fix.py", cmd)
        self.assertIn("api relay run", cmd)
        self.assertNotIn("byom.py", cmd)
        self.assertTrue(callable(getattr(relay, "run_server", None)), "api_byom.relay.run_server is missing")

    def test_state_records_runner_and_managed_detection(self):
        with tempfile.TemporaryDirectory() as td:
            srv = relay.RelayServer(
                port=0,
                log_path=Path(td) / "relay.log",
                state_path=Path(td) / "state.json",
            )
            srv._write_state()
            state = json.loads((Path(td) / "state.json").read_text(encoding="utf-8"))
            expected = str(ROOT / "fix.py")
            self.assertEqual(os.path.normcase(state["runner"]), os.path.normcase(expected))

            with mock.patch.object(relay, "_listener_pids", return_value=[state["pid"]]):
                with mock.patch.object(relay, "read_state", return_value=state):
                    self.assertTrue(relay.is_managed_relay_running(24181))
                with mock.patch.object(relay, "read_state", return_value=None):
                    self.assertFalse(relay.is_managed_relay_running(24181))
                stale = dict(state, runner=r"C:\legacy\antigravity-byom\byom.py")
                with mock.patch.object(relay, "read_state", return_value=stale):
                    self.assertFalse(relay.is_managed_relay_running(24181))
                other_pid = dict(state, pid=state["pid"] + 1)
                with mock.patch.object(relay, "read_state", return_value=other_pid):
                    self.assertFalse(relay.is_managed_relay_running(24181))
            with mock.patch.object(relay, "_listener_pids", return_value=[]):
                self.assertFalse(relay.is_managed_relay_running(24181))

    def test_restart_script_is_valid_powershell(self):
        launcher = Path(r"C:\O'Brien dir\launch-antigravity.cmd")
        script = fix_api._build_restart_script("http://127.0.0.1:24181", launcher)
        self.assertIn("$env:AG_LS_PROXY = 'http://127.0.0.1:24181'", script)
        self.assertIn("O''Brien", script)
        enc = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        check = (
            "$t=[Text.Encoding]::Unicode.GetString([Convert]::FromBase64String('" + enc + "'));"
            "$e=$null;[void][System.Management.Automation.Language.Parser]::ParseInput($t,[ref]$null,[ref]$e);"
            "if($e.Count -gt 0){$e|ForEach-Object{Write-Output $_.Message};exit 1}"
        )
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", check],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=40,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.assertEqual(r.returncode, 0, (r.stdout or b"").decode("utf-8", "replace"))

    def test_restart_handles_declined_uac_and_success(self):
        with tempfile.TemporaryDirectory() as td:
            launcher = Path(td) / "launch-antigravity.cmd"
            launcher.write_text("@echo off\n", encoding="utf-8")
            declined = subprocess.CompletedProcess(args=[], returncode=1223, stdout=b"")
            with mock.patch.object(fix_api, "LAUNCH_SCRIPT", launcher), \
                 mock.patch.object(fix_api, "_is_admin", return_value=False), \
                 mock.patch.object(fix_api.subprocess, "run", return_value=declined):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = fix_api.cmd_restart(argparse.Namespace(yes=True))
            self.assertEqual(rc, 1)
            self.assertIn("cancelled", buf.getvalue().lower())

            ok = subprocess.CompletedProcess(args=[], returncode=0, stdout=b"")
            with mock.patch.object(fix_api, "LAUNCH_SCRIPT", launcher), \
                 mock.patch.object(fix_api, "_is_admin", return_value=True), \
                 mock.patch.object(fix_api.subprocess, "run", return_value=ok), \
                 mock.patch.object(fix_api, "_antigravity_running", return_value=True):
                buf2 = io.StringIO()
                with contextlib.redirect_stdout(buf2):
                    rc2 = fix_api.cmd_restart(argparse.Namespace(yes=True))
            self.assertEqual(rc2, 0)
            self.assertIn("relaunched", buf2.getvalue().lower())

    @unittest.skipUnless(os.name == "nt", "requires Windows pythonw")
    def test_pythonw_relay_run_starts_without_console(self):
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        if not pythonw.is_file():
            self.skipTest("pythonw.exe not available alongside interpreter")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        with tempfile.TemporaryDirectory() as td:
            env = dict(os.environ, BYOM_VAULT=str(Path(td) / "config.json"),
                       BYOM_DATA_DIR=td, PYTHONUTF8="1")
            # Do not redirect standard streams: pythonw has no console.
            proc = subprocess.Popen(
                [str(pythonw), str(ROOT / "fix.py"), "api", "relay", "run", "--port", str(port)],
                cwd=td, env=env,
                creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
            )
            try:
                deadline = time.monotonic() + 8
                state_path = Path(td) / "data" / "relay-state.json"
                while proc.poll() is None and time.monotonic() < deadline:
                    state = relay.read_state(state_path) or {}
                    if state.get("pid") == proc.pid and relay.is_listening(port=port, timeout=0.2):
                        break
                    time.sleep(0.1)
                else:
                    self.fail(f"pythonw relay did not listen; exit code: {proc.poll()}")
                with self.assertRaises(subprocess.TimeoutExpired):
                    proc.wait(timeout=0.5)
            finally:
                if proc.poll() is None:
                    proc.terminate()
                proc.wait(timeout=5)

    def test_fix_py_api_relay_run_starts_listening(self):
        # Regression: autostart and `api relay install/start` launch
        # `fix.py api relay run`; it must really bind the port, not crash.
        probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        probe.bind(("127.0.0.1", 0))
        free_port = probe.getsockname()[1]
        probe.close()
        with tempfile.TemporaryDirectory() as td:
            env = dict(
                os.environ,
                BYOM_VAULT=str(Path(td) / "config.json"),
                BYOM_DATA_DIR=td,
                PYTHONUTF8="1",
            )
            proc = subprocess.Popen(
                [sys.executable, str(ROOT / "fix.py"), "api", "relay", "run", "--port", str(free_port)],
                cwd=str(ROOT),
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )
            try:
                deadline = time.time() + 8.0
                ok = False
                while time.time() < deadline:
                    if proc.poll() is not None:
                        break
                    if relay.is_listening(port=free_port, timeout=0.3):
                        ok = True
                        break
                    time.sleep(0.1)
                if proc.poll() is not None:
                    err = proc.stderr.read().decode("utf-8", "replace")[-500:]
                    self.fail(f"relay subprocess exited early with {proc.returncode}: {err}")
                self.assertTrue(ok, "relay subprocess did not start listening on the requested port")
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()


class CliIntegrationTests(unittest.TestCase):
    def test_cli_api_status_and_providers_mask_secrets(self):
        with tempfile.TemporaryDirectory() as td:
            vp = Path(td) / "config.json"
            fake_exe = Path(td) / "agy-byom.exe"
            fake_exe.write_bytes(b"")
            cfg = fix_api._empty_config()
            cfg["providers"].append({
                "id": "plusvibe",
                "name": "PlusVibe",
                "api": "openai-compatible",
                "baseUrl": "https://example.invalid/v1",
                "auth": "bearer",
                "apiKey": "sk-super-secret-value-9999",
                "enabled": True,
                "models": [vault.make_model("gpt-6.2-sol", name="GPT-6.2 Sol", reasoning=True, efforts=["low", "high"])],
            })
            with mock.patch.dict(os.environ, {"BYOM_VAULT": str(vp), "BYOM_AGY_EXE": str(fake_exe), "BYOM_DATA_DIR": td}):
                vault.save(cfg)

                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = fix.main(["api", "status", "--json", "--port", "59999"])
                self.assertEqual(rc, 0)
                st = json.loads(buf.getvalue())
                self.assertTrue(st["agy_byom_found"])
                self.assertEqual(st["providers_enabled"], 1)
                self.assertEqual(st["models_enabled"], 1)
                self.assertNotIn("sk-super-secret-value-9999", buf.getvalue())

                buf2 = io.StringIO()
                with contextlib.redirect_stdout(buf2):
                    rc2 = fix.main(["api", "providers", "list", "--json"])
                self.assertEqual(rc2, 0)
                self.assertNotIn("sk-super-secret-value-9999", buf2.getvalue())

                buf3 = io.StringIO()
                with contextlib.redirect_stdout(buf3):
                    rc3 = fix.main(["api", "models", "--provider", "plusvibe", "--json"])
                self.assertEqual(rc3, 0)
                models = json.loads(buf3.getvalue())
                self.assertEqual(len(models), 1)
                self.assertEqual(models[0]["name"], "GPT-6.2 Sol")


if __name__ == "__main__":
    unittest.main()
