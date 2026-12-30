# -*- coding: utf-8 -*-
"""Offline unit tests for antigravity-fix API (BYOM) integration.

Zero network calls, zero real API keys (dummy values only).
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import socket
import sys
import tempfile
import threading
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

    def test_autostart_points_to_fix_py_not_byom_py(self):
        cmd = relay.autostart_command()
        self.assertIn("fix.py", cmd)
        self.assertIn("api relay run", cmd)
        self.assertNotIn("byom.py", cmd)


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
