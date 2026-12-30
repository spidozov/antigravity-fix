# -*- coding: utf-8 -*-
"""Dynamic loopback proxy relay for Antigravity BYOM (ClosedAI project).

Antigravity's language server reads AG_LS_PROXY, and the agy-byom gateway uses
server.proxyUrl.  Pointing either of them at a fixed VPN client port breaks as
soon as that client is not running or listens on another port.

This relay listens on one stable loopback port (127.0.0.1:24181).  For every
new outbound tunnel it dynamically picks a live local proxy upstream (v2rayN,
mihomo, xray, sing-box, v2RayTun, ...), or falls back to a direct connection
when no proxy client is running.  The upstream is re-detected periodically and
on failure, so starting or stopping the VPN never requires editing env vars or
configs again.
"""
from __future__ import annotations

import csv
import io
import ipaddress
import json
import os
import re
import select
import socket
import socketserver
import struct
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Iterable
from urllib.parse import urlsplit

from . import paths, vault
from .tools import AgyByom, DEFAULT_PORT

DEFAULT_RELAY_HOST = "127.0.0.1"
DEFAULT_RELAY_PORT = 24181
ENV_NAME = "AG_LS_PROXY"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "agy-byom-relay"
IDLE_TIMEOUT = 600.0
MAX_HEAD = 65536
_UNSET = object()

# Typical local ports of v2rayN / mihomo / clash / xray / sing-box / shadowsocks.
COMMON_PORTS = (10808, 10809, 7890, 7891, 7897, 2080, 2081, 20170, 20171, 8889, 8118, 1087)

PROXY_PROC_RE = re.compile(
    r"(v2rayn|xray|mihomo|sing[-_ ]?box|v2ray|clash|verge|nekoray|nekobox|hiddify|"
    r"v2raytun|shadowsocks|sslocal|trojan|naive|mieru|karing|flclash|outline|"
    r"wireproxy|hysteria|tun2socks|proxifier)",
    re.IGNORECASE,
)


# --------------------------------------------------------------------------- sockets


def relay_url(host: str = DEFAULT_RELAY_HOST, port: int = DEFAULT_RELAY_PORT) -> str:
    return f"http://{host}:{int(port)}"


def is_loopback_host(host: str) -> bool:
    h = (host or "").strip().lower().strip("[]")
    if h in ("localhost", "::1", "0.0.0.0"):
        return True
    try:
        ip = ipaddress.ip_address(h)
    except ValueError:
        return False
    return ip.is_loopback


def tcp_connect(host: str, port: int, timeout: float = 8.0) -> socket.socket:
    """Connect to host:port (IPv4/IPv6). Raises OSError on failure."""
    last: OSError | None = None
    infos = socket.getaddrinfo(host, int(port), 0, socket.SOCK_STREAM)
    for family, stype, proto, _canon, sockaddr in infos:
        sock = socket.socket(family, stype, proto)
        sock.settimeout(timeout)
        try:
            sock.connect(sockaddr)
            return sock
        except OSError as exc:
            last = exc
            sock.close()
    raise OSError(f"cannot connect to {host}:{port}: {last}")


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise OSError("unexpected EOF from proxy")
        buf += chunk
    return buf


def socks5_connect(proxy_port: int, host: str, port: int, timeout: float = 10.0) -> socket.socket:
    """Open a SOCKS5 (no-auth) tunnel through 127.0.0.1:proxy_port to host:port."""
    # Short timeout for the local hop: dead loopback ports on Windows hang ~2s.
    sock = tcp_connect("127.0.0.1", proxy_port, min(timeout, 0.35))
    sock.settimeout(timeout)
    try:
        sock.sendall(b"\x05\x01\x00")
        if _recv_exact(sock, 2) != b"\x05\x00":
            raise OSError("socks5: auth method rejected")
        addr_bytes: bytes
        try:
            ip = ipaddress.ip_address(host)
            if ip.version == 4:
                atyp = b"\x01"
                addr_bytes = ip.packed
            else:
                atyp = b"\x04"
                addr_bytes = ip.packed
        except ValueError:
            raw = host.encode("idna")
            if len(raw) > 255:
                raise OSError("socks5: hostname too long")
            atyp = b"\x03"
            addr_bytes = bytes([len(raw)]) + raw
        sock.sendall(b"\x05\x01\x00" + atyp + addr_bytes + struct.pack(">H", int(port)))
        head = _recv_exact(sock, 4)
        if head[0] != 5 or head[1] != 0:
            raise OSError(f"socks5: connect failed (rep={head[1]})")
        if head[3] == 1:
            _recv_exact(sock, 4 + 2)
        elif head[3] == 4:
            _recv_exact(sock, 16 + 2)
        elif head[3] == 3:
            ln = _recv_exact(sock, 1)[0]
            _recv_exact(sock, ln + 2)
        else:
            raise OSError("socks5: bad address type in reply")
        return sock
    except OSError:
        try:
            sock.close()
        except OSError:
            pass
        raise


def http_connect(proxy_port: int, host: str, port: int, timeout: float = 10.0) -> socket.socket:
    """Open an HTTP CONNECT tunnel through 127.0.0.1:proxy_port to host:port."""
    sock = tcp_connect("127.0.0.1", proxy_port, min(timeout, 0.35))
    sock.settimeout(timeout)
    try:
        req = (
            f"CONNECT {host}:{port} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            "Proxy-Connection: keep-alive\r\n\r\n"
        ).encode("ascii", "replace")
        sock.sendall(req)
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = sock.recv(1)
            if not chunk:
                raise OSError("http proxy closed connection")
            buf += chunk
            if len(buf) > MAX_HEAD:
                raise OSError("http proxy response too large")
        status = buf.split(b"\r\n", 1)[0].decode("latin-1", "replace")
        pieces = status.split(" ")
        if len(pieces) < 2 or not pieces[1].startswith("2"):
            raise OSError(f"http proxy CONNECT failed: {status}")
        return sock
    except OSError:
        try:
            sock.close()
        except OSError:
            pass
        raise


# --------------------------------------------------------------------------- detection


def tcp_listening(host: str, port: int, timeout: float = 0.2) -> bool:
    """Fast liveness probe: is something accepting TCP connections on host:port?"""
    try:
        sock = tcp_connect(host, port, timeout)
        sock.close()
        return True
    except OSError:
        return False


def probe_socks5(port: int, timeout: float = 0.7) -> bool:
    try:
        sock = tcp_connect("127.0.0.1", port, timeout)
        try:
            sock.sendall(b"\x05\x01\x00")
            return _recv_exact(sock, 2) == b"\x05\x00"
        finally:
            sock.close()
    except OSError:
        return False


def probe_http(port: int, target: str = "www.gstatic.com:443", timeout: float = 0.9) -> bool:
    try:
        sock = tcp_connect("127.0.0.1", port, timeout)
        try:
            sock.sendall(
                f"CONNECT {target} HTTP/1.1\r\nHost: {target}\r\n\r\n".encode("ascii", "replace")
            )
            data = sock.recv(64)
            return data.startswith(b"HTTP/")
        except OSError:
            return False
        finally:
            sock.close()
    except OSError:
        return False


def detect_protocol(port: int, timeout: float = 0.6) -> str | None:
    """Return 'socks5', 'http' or None for a loopback port.

    Closed loopback ports on Windows take seconds to refuse a connection, so
    a quick liveness check with a tiny timeout runs first to skip dead ports.
    """
    if port <= 0 or port > 65535:
        return None
    if not tcp_listening("127.0.0.1", port, timeout=min(0.2, timeout)):
        return None
    if probe_socks5(port, timeout):
        return "socks5"
    if probe_http(port):
        return "http"
    return None


def parse_netstat_listeners(text: str) -> list[tuple[int, int]]:
    """Parse `netstat -ano` output into (port, pid) for TCP listening sockets.

    Listening rows are recognised by a zero foreign address (`0.0.0.0:0`,
    `[::]:0`) or an English LISTENING state, which keeps this working on
    localized Windows builds.
    """
    out: list[tuple[int, int]] = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        proto = parts[0].upper()
        if proto not in ("TCP", "TCPV6"):
            continue
        local, foreign, state, pid = parts[1], parts[2], parts[3].upper(), parts[-1]
        if not pid.isdigit():
            continue
        if not (foreign.endswith(":0") or state.startswith("LISTEN")):
            continue
        try:
            port = int(local.rsplit(":", 1)[1])
        except (IndexError, ValueError):
            continue
        if 1 <= port <= 65535:
            out.append((port, int(pid)))
    return out


def parse_tasklist(text: str) -> dict[int, str]:
    """Parse `tasklist /fo csv /nh` output into pid -> image name."""
    procs: dict[int, str] = {}
    for row in csv.reader(io.StringIO(text)):
        if len(row) >= 2 and row[1].strip().isdigit():
            procs[int(row[1].strip())] = row[0].strip()
    return procs


def select_candidate_ports(
    listeners: Iterable[tuple[int, int]],
    procs: dict[int, str],
    common: Iterable[int] = COMMON_PORTS,
) -> list[int]:
    """Ordered unique candidate ports that are actually listening right now.

    Proxy-client listeners come first (any port, e.g. a random port chosen by
    v2RayTun), then common VPN ports only if something listens on them.  Dead
    ports are never probed, so "no VPN running" resolves to direct instantly.
    """
    listeners = list(listeners)
    listening = {port for port, _pid in listeners}
    seen: set[int] = set()
    out: list[int] = []
    for port, pid in listeners:
        name = procs.get(pid, "")
        if port not in seen and PROXY_PROC_RE.search(name):
            seen.add(port)
            out.append(port)
    for port in common:
        port = int(port)
        if port not in seen and port in listening:
            seen.add(port)
            out.append(port)
    return out


def v2rayn_ports_from_config(raw: str) -> list[int]:
    """Extract inbound LocalPort values from v2rayN guiNConfig.json text."""
    try:
        data = json.loads(raw)
    except Exception:
        return []
    found: list[int] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            lp = node.get("LocalPort")
            if isinstance(lp, int) and not isinstance(lp, bool) and 1 <= lp <= 65535:
                found.append(lp)
                if node.get("SecondLocalPortEnabled"):
                    found.append(lp + 1)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(data)
    return list(dict.fromkeys(found))


def _v2rayn_config_paths() -> list[Path]:
    paths_out: list[Path] = []
    home = os.environ.get("V2RAYN_HOME")
    if home:
        paths_out.append(Path(home) / "guiConfigs" / "guiNConfig.json")
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                value, _typ = winreg.QueryValueEx(key, "v2rayN")
            exe = Path(str(value).strip().strip('"'))
            if exe.name.lower() == "v2rayn.exe":
                paths_out.append(exe.parent / "guiConfigs" / "guiNConfig.json")
        except OSError:
            pass
    local = os.environ.get("LOCALAPPDATA")
    if local:
        paths_out.append(Path(local) / "v2rayN" / "guiConfigs" / "guiNConfig.json")
    paths_out.append(Path(r"C:\v2rayN\guiConfigs\guiNConfig.json"))
    return paths_out


def v2rayn_config_ports() -> list[int]:
    for cfg in _v2rayn_config_paths():
        try:
            if cfg.is_file():
                ports = v2rayn_ports_from_config(cfg.read_text(encoding="utf-8", errors="replace"))
                if ports:
                    return ports
        except OSError:
            continue
    return []


def _run_hidden(cmd: list[str], timeout: float = 8.0) -> str:
    flags = 0x08000000 if os.name == "nt" else 0
    proc = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        timeout=timeout,
        creationflags=flags,
    )
    return (proc.stdout or b"").decode("ascii", "ignore")


def discover_candidates(extra_ports: Iterable[int] = ()) -> list[int]:
    """Live scan: listening ports of proxy clients + listening common/v2rayN ports."""
    listed: list[int] = []
    try:
        listeners = parse_netstat_listeners(_run_hidden(["netstat", "-ano"]))
        procs = parse_tasklist(_run_hidden(["tasklist", "/fo", "csv", "/nh"]))
        listed = select_candidate_ports(listeners, procs)
        alive = {port for port, _pid in listeners}
        for port in list(v2rayn_config_ports()) + [int(p) for p in extra_ports]:
            if port in alive and port not in listed:
                listed.append(port)
    except (OSError, subprocess.SubprocessError):
        # No process table: fall back to common ports; detect_protocol() skips dead ones fast.
        listed = list(COMMON_PORTS)
    return listed


# --------------------------------------------------------------------------- resolver


class UpstreamResolver:
    """Keeps the currently live local proxy upstream; None means direct."""

    def __init__(
        self,
        candidates_fn: Callable[[], list[int]] = discover_candidates,
        refresh_interval: float = 8.0,
        detector: Callable[[int], str | None] = detect_protocol,
        on_change: Callable[[tuple[int, str] | None], None] | None = None,
        clock: Callable[[], float] = time.time,
    ):
        self._candidates_fn = candidates_fn
        self._refresh_interval = float(refresh_interval)
        self._detector = detector
        self._on_change = on_change
        self._clock = clock
        self._lock = threading.Lock()
        self._upstream: tuple[int, str] | None = None
        self._published: Any = _UNSET
        self._checked_at = float("-inf")
        self._bad_until: dict[int, float] = {}

    @property
    def upstream(self) -> tuple[int, str] | None:
        return self._upstream

    def current(self) -> tuple[int, str] | None:
        with self._lock:
            now = self._clock()
            if now - self._checked_at >= self._refresh_interval:
                if self._upstream is not None and self._still_alive_locked(now):
                    # Steady state: re-verify the cached upstream only (cheap)
                    # instead of blocking the tunnel on a full netstat/tasklist scan.
                    self._checked_at = now
                else:
                    self._refresh_locked(now)
            return self._upstream

    def _still_alive_locked(self, now: float) -> bool:
        """Cheap liveness re-check of the cached upstream; False forces full discovery."""
        assert self._upstream is not None
        port, scheme = self._upstream
        if self._bad_until.get(port, 0.0) > now:
            return False
        try:
            detected = self._detector(port)
        except Exception:
            detected = None
        if detected is None:
            self._upstream = None
            self._bad_until[port] = now + 3.0
            return False
        if detected != scheme:
            self._upstream = (port, detected)
            self._published = self._upstream
            if self._on_change is not None:
                try:
                    self._on_change(self._upstream)
                except Exception:
                    pass
        return True

    def invalidate(self, port: int) -> None:
        with self._lock:
            self._bad_until[int(port)] = self._clock() + 3.0
            self._upstream = None
            self._checked_at = float("-inf")

    def _refresh_locked(self, now: float) -> None:
        self._checked_at = now
        candidates: list[int] = []
        if self._upstream is not None:
            candidates.append(self._upstream[0])
        try:
            for port in self._candidates_fn():
                if port not in candidates:
                    candidates.append(int(port))
        except Exception:
            pass
        new_upstream: tuple[int, str] | None = None
        for port in candidates:
            if self._bad_until.get(port, 0.0) > now:
                continue
            try:
                scheme = self._detector(port)
            except Exception:
                scheme = None
            if scheme:
                new_upstream = (port, scheme)
                break
        changed = self._published is _UNSET or new_upstream != self._published
        self._upstream = new_upstream
        if changed:
            self._published = new_upstream
            if self._on_change is not None:
                try:
                    self._on_change(new_upstream)
                except Exception:
                    pass


# --------------------------------------------------------------------------- relay core


def _split_hostport(target: str, default_port: int) -> tuple[str | None, int]:
    target = target.strip()
    if target.startswith("["):
        end = target.find("]")
        if end < 0:
            return None, default_port
        host = target[1:end]
        rest = target[end + 1 :]
        if rest.startswith(":") and rest[1:].isdigit():
            return host, int(rest[1:])
        return host, default_port
    if target.count(":") == 1:
        host, _, port_s = target.partition(":")
        if port_s.isdigit():
            return host or None, int(port_s)
    if target.count(":") == 0:
        return target or None, default_port
    return target.strip("[]") or None, default_port


def _read_head(sock: socket.socket) -> bytes:
    buf = b""
    while b"\r\n\r\n" not in buf:
        chunk = sock.recv(8192)
        if not chunk:
            return b""
        buf += chunk
        if len(buf) > MAX_HEAD:
            return b""
    return buf


def _strip_headers(rest: bytes, drop: tuple[bytes, ...]) -> bytes:
    lines = rest.split(b"\r\n")
    kept = []
    for idx, line in enumerate(lines):
        if idx == 0 and line == b"":
            kept.append(line)
            continue
        name = line.split(b":", 1)[0].strip().lower() if b":" in line else b""
        if name in drop:
            continue
        kept.append(line)
    return b"\r\n".join(kept)


def _http_error(cli: socket.socket, code: int, text: str, body: str = "") -> None:
    payload = body.encode("utf-8", "replace")
    head = (
        f"HTTP/1.1 {code} {text}\r\n"
        "Content-Type: text/plain; charset=utf-8\r\n"
        f"Content-Length: {len(payload)}\r\n"
        "Connection: close\r\n\r\n"
    ).encode("ascii")
    try:
        cli.sendall(head + payload)
    except OSError:
        pass


def _open_tunnel(host: str, port: int, upstream: tuple[int, str] | None, timeout: float = 10.0) -> socket.socket:
    if upstream is None:
        return tcp_connect(host, port, timeout)
    proxy_port, scheme = upstream
    if scheme == "socks5":
        return socks5_connect(proxy_port, host, port, timeout)
    return http_connect(proxy_port, host, port, timeout)


def _dial(
    host: str,
    port: int,
    resolver: UpstreamResolver | None,
    prefer_direct: bool = False,
    timeout: float = 10.0,
) -> socket.socket:
    """Connect to host:port through the live upstream or directly as fallback."""
    if prefer_direct or resolver is None:
        return tcp_connect(host, port, timeout)
    tried: set[tuple[int, str]] = set()
    last_exc: OSError | None = None
    for _ in range(5):
        upstream = resolver.current()
        if upstream is None or upstream in tried:
            break
        tried.add(upstream)
        try:
            return _open_tunnel(host, port, upstream, timeout)
        except OSError as exc:
            last_exc = exc
            resolver.invalidate(upstream[0])
    try:
        return tcp_connect(host, port, timeout)
    except OSError:
        if last_exc is not None:
            raise last_exc
        raise


def _pipe(a: socket.socket, b: socket.socket, idle_timeout: float = IDLE_TIMEOUT) -> None:
    """Bidirectional byte pump until both directions close or idle timeout."""
    for s in (a, b):
        try:
            s.settimeout(None)
        except OSError:
            pass
    active = [a, b]
    try:
        while active:
            readable, _, _ = select.select(active, [], [], idle_timeout)
            if not readable:
                return
            for sock in readable:
                try:
                    data = sock.recv(65536)
                except OSError:
                    return
                other = b if sock is a else a
                if not data:
                    try:
                        other.shutdown(socket.SHUT_WR)
                    except OSError:
                        pass
                    if sock in active:
                        active.remove(sock)
                    continue
                try:
                    other.sendall(data)
                except OSError:
                    return
    finally:
        for s in (a, b):
            try:
                s.close()
            except OSError:
                pass


class _RelayTCPServer(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr: tuple[str, int], handler: type[socketserver.BaseRequestHandler], resolver: UpstreamResolver | None):
        self.resolver = resolver
        super().__init__(addr, handler)


class _RelayHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        cli: socket.socket = self.request
        cli.settimeout(30.0)
        try:
            head = _read_head(cli)
        except OSError:
            try:
                cli.close()
            except OSError:
                pass
            return
        if not head:
            try:
                cli.close()
            except OSError:
                pass
            return
        try:
            self._dispatch(cli, head, self.server)  # type: ignore[arg-type]
        except OSError:
            _http_error(cli, 502, "Bad Gateway")
        finally:
            try:
                cli.close()
            except OSError:
                pass

    @staticmethod
    def _dispatch(cli: socket.socket, head: bytes, srv: _RelayTCPServer) -> None:
        line_end = head.find(b"\r\n")
        if line_end < 0:
            line_end = len(head)
        parts = head[:line_end].decode("latin-1", "replace").split(" ")
        if len(parts) < 3:
            _http_error(cli, 400, "Bad Request", "malformed request line")
            return
        method, target, version = parts[0].upper(), parts[1], parts[2]

        if method == "CONNECT":
            host, port = _split_hostport(target, 443)
            if not host:
                _http_error(cli, 400, "Bad Request", "bad CONNECT target")
                return
            upstream = _dial(host, port, srv.resolver, prefer_direct=is_loopback_host(host))
            cli.sendall(b"HTTP/1.1 200 Connection Established\r\nProxy-Agent: ClosedAI-BYOM-Relay\r\n\r\n")
            _pipe(cli, upstream)
            return

        if "://" not in target:
            _http_error(cli, 400, "Bad Request", "absolute-form URL expected")
            return
        split = urlsplit(target)
        host = split.hostname or ""
        if not host:
            _http_error(cli, 400, "Bad Request", "missing host")
            return
        port = split.port or (443 if split.scheme == "https" else 80)
        path = split.path or "/"
        if split.query:
            path = f"{path}?{split.query}"
        rest = _strip_headers(head[line_end:], (b"proxy-connection",))
        new_head = f"{method} {path} {version}".encode("latin-1", "replace") + rest
        upstream = _dial(host, port, srv.resolver, prefer_direct=is_loopback_host(host))
        upstream.sendall(new_head)
        _pipe(cli, upstream)


# --------------------------------------------------------------------------- server wrapper


def _default_log_path() -> Path:
    return paths.vault_path().parent / "logs" / "relay.log"


def _default_state_path() -> Path:
    return paths.vault_path().parent / "data" / "relay-state.json"


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class RelayServer:
    """Thread-friendly relay server bound to one stable loopback port."""

    def __init__(
        self,
        host: str = DEFAULT_RELAY_HOST,
        port: int = DEFAULT_RELAY_PORT,
        resolver: UpstreamResolver | None = None,
        log_path: Path | None = None,
        state_path: Path | None = None,
    ):
        self.host = host
        self.port = int(port)
        self.log_path = Path(log_path) if log_path else _default_log_path()
        self.state_path = Path(state_path) if state_path else _default_state_path()
        self._log_lock = threading.Lock()
        self._upstream: tuple[int, str] | None = None
        self.resolver = resolver or UpstreamResolver(on_change=self._set_upstream)
        self._server = _RelayTCPServer((host, self.port), _RelayHandler, self.resolver)
        self._thread: threading.Thread | None = None

    # logging / state
    def log(self, message: str) -> None:
        line = f"{_now_iso()} {message}\n"
        with self._log_lock:
            try:
                self.log_path.parent.mkdir(parents=True, exist_ok=True)
                if self.log_path.exists() and self.log_path.stat().st_size > 512 * 1024:
                    old = self.log_path.with_suffix(self.log_path.suffix + ".old")
                    try:
                        if old.exists():
                            old.unlink()
                        self.log_path.replace(old)
                    except OSError:
                        pass
                with open(self.log_path, "a", encoding="utf-8") as fh:
                    fh.write(line)
            except OSError:
                pass

    def _set_upstream(self, upstream: tuple[int, str] | None) -> None:
        self._upstream = upstream
        if upstream is None:
            self.log("upstream -> direct")
        else:
            self.log(f"upstream -> {upstream[1]}://127.0.0.1:{upstream[0]}")
        self._write_state()

    def _write_state(self) -> None:
        up = self._upstream
        state = {
            "pid": os.getpid(),
            "listen": f"{self.host}:{self.port}",
            "runner": str(paths.repo_root() / "fix.py"),
            "upstream": None if up is None else {"scheme": up[1], "port": up[0]},
            "updated": _now_iso(),
        }
        try:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            self.state_path.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass

    # lifecycle
    def start(self) -> None:
        self.log(f"listening on {self.host}:{self.port}")
        self._write_state()
        self._thread = threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.3}, daemon=True)
        self._thread.start()

    def serve_forever(self) -> None:
        self.log(f"listening on {self.host}:{self.port}")
        self._write_state()
        try:
            self._server.serve_forever(poll_interval=0.3)
        finally:
            self._server.server_close()

    def shutdown(self) -> None:
        try:
            self._server.shutdown()
        except Exception:
            pass
        try:
            self._server.server_close()
        except Exception:
            pass


def run_server(port: int = DEFAULT_RELAY_PORT) -> int:
    """Run the relay in the foreground until Ctrl+C (`fix.py api relay run`).

    Used both manually and by the HKCU Run autostart entry, so it must work
    under pythonw where sys.stdout/sys.stderr can be None.
    """
    srv = RelayServer(port=int(port))
    try:
        if sys.stdout is not None:
            sys.stdout.write(
                f"byom relay: listening on {relay_url(port=port)} -> live VPN proxy or direct (Ctrl+C to stop)\n"
            )
            sys.stdout.flush()
    except Exception:
        pass
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.shutdown()
    return 0


# --------------------------------------------------------------------------- Windows wiring


def is_listening(host: str = DEFAULT_RELAY_HOST, port: int = DEFAULT_RELAY_PORT, timeout: float = 1.0) -> bool:
    try:
        sock = tcp_connect(host, port, timeout)
        sock.close()
        return True
    except OSError:
        return False


def _broadcast_env_change() -> None:
    if os.name != "nt":
        return
    try:
        import ctypes

        result = ctypes.c_ulong()
        ctypes.windll.user32.SendMessageTimeoutW(
            0xFFFF, 0x001A, 0, "Environment", 0x0002, 5000, ctypes.byref(result)
        )
    except Exception:
        pass


def set_user_env(name: str, value: str) -> None:
    if os.name != "nt":
        os.environ[name] = value
        return
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
    _broadcast_env_change()


def delete_user_env(name: str) -> None:
    if os.name != "nt":
        os.environ.pop(name, None)
        return
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
    except FileNotFoundError:
        pass
    _broadcast_env_change()


def get_user_env(name: str) -> str | None:
    if os.name != "nt":
        return os.environ.get(name)
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
            value, _typ = winreg.QueryValueEx(key, name)
        return str(value)
    except OSError:
        return None


def _pythonw() -> Path:
    exe = Path(sys.executable)
    cand = exe.with_name("pythonw.exe")
    return cand if cand.exists() else exe


def autostart_command() -> str:
    script = paths.repo_root() / "fix.py"
    return f'"{_pythonw()}" "{script}" api relay run'


def install_autostart() -> None:
    if os.name != "nt":
        raise OSError("autostart is supported on Windows only")
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, RUN_VALUE, 0, winreg.REG_SZ, autostart_command())


def remove_autostart() -> None:
    if os.name != "nt":
        return
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, RUN_VALUE)
    except FileNotFoundError:
        pass


def get_autostart() -> str | None:
    if os.name != "nt":
        return None
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, _typ = winreg.QueryValueEx(key, RUN_VALUE)
        return str(value)
    except OSError:
        return None


def start_background(port: int = DEFAULT_RELAY_PORT) -> bool:
    """Start the relay detached (no console window) and wait until it listens."""
    if is_listening(port=port):
        return True
    script = paths.repo_root() / "fix.py"
    cmd = [str(_pythonw()), str(script), "api", "relay", "run", "--port", str(int(port))]
    flags = 0
    if os.name == "nt":
        flags = 0x00000008 | 0x00000200 | 0x08000000  # DETACHED_PROCESS | NEW_PROCESS_GROUP | NO_WINDOW
    try:
        subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=flags,
            close_fds=True,
            cwd=str(paths.repo_root()),
        )
    except OSError:
        return False
    deadline = time.time() + 8.0
    while time.time() < deadline:
        if is_listening(port=port):
            return True
        time.sleep(0.25)
    return is_listening(port=port)


def _listener_pids(port: int) -> list[int]:
    """PIDs of Python processes listening on the relay port."""
    try:
        listeners = parse_netstat_listeners(_run_hidden(["netstat", "-ano"]))
        procs = parse_tasklist(_run_hidden(["tasklist", "/fo", "csv", "/nh"]))
    except (OSError, subprocess.SubprocessError):
        return []
    pids: list[int] = []
    for p, pid in listeners:
        if p == int(port) and procs.get(pid, "").lower().startswith("python"):
            if pid not in pids:
                pids.append(pid)
    return pids


def is_managed_relay_running(port: int = DEFAULT_RELAY_PORT) -> bool:
    """True when the listener on port is the standalone relay started from this repo.

    The relay writes its pid and runner script path into relay-state.json, so a
    legacy relay from antigravity-byom (or an older copy of fix.py) is detected
    as foreign and can be replaced automatically.
    """
    pids = _listener_pids(port)
    if not pids:
        return False
    state = read_state() or {}
    try:
        state_pid = int(state.get("pid") or 0)
    except (TypeError, ValueError):
        state_pid = 0
    runner = str(state.get("runner") or "")
    if state_pid not in pids or not runner:
        return False
    expected = os.path.normcase(os.path.abspath(str(paths.repo_root() / "fix.py")))
    return os.path.normcase(os.path.abspath(runner)) == expected


def _wait_managed_relay(port: int, timeout: float = 2.5) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if is_managed_relay_running(port):
            return True
        time.sleep(0.15)
    return is_managed_relay_running(port)


def stop_background(port: int = DEFAULT_RELAY_PORT) -> bool:
    """Stop the process listening on the relay port (only if it is Python)."""
    if not is_listening(port=port):
        return True
    pids = _listener_pids(port)
    if not pids:
        return False
    ok = True
    for pid in pids:
        try:
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
                creationflags=0x08000000 if os.name == "nt" else 0,
            )
        except (OSError, subprocess.SubprocessError):
            ok = False
    deadline = time.time() + 5.0
    while time.time() < deadline:
        if not is_listening(port=port):
            return ok
        time.sleep(0.2)
    return False


def read_state(state_path: Path | None = None) -> dict[str, Any] | None:
    p = Path(state_path) if state_path else _default_state_path()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def install(port: int = DEFAULT_RELAY_PORT, restart: bool = False) -> dict[str, Any]:
    """Autostart + start relay, point AG_LS_PROXY and gateway proxyUrl at it.

    An already running standalone relay is kept (unless restart=True).  A
    foreign relay on the port (legacy antigravity-byom helper, an older copy of
    fix.py or another Python relay) is stopped and replaced, so the autostart
    entry and the live process always match.
    """
    result: dict[str, Any] = {"url": relay_url(port=port), "port": int(port)}
    try:
        install_autostart()
        result["autostart"] = True
    except OSError as exc:
        result["autostart"] = False
        result["autostart_error"] = str(exc)

    started = False
    if not is_listening(port=port):
        started = start_background(port)
    elif restart or not is_managed_relay_running(port):
        result["restarted"] = stop_background(port)
        if result["restarted"] and not is_listening(port=port):
            started = start_background(port)
        elif not result["restarted"]:
            result["error"] = f"port {port} is held by a process that is not the Python relay"
    else:
        started = True
    result["started"] = bool(started and _wait_managed_relay(port))
    result["managed"] = is_managed_relay_running(port)
    try:
        set_user_env(ENV_NAME, relay_url(port=port))
        result["env"] = True
    except OSError as exc:
        result["env"] = False
        result["env_error"] = str(exc)
    try:
        cfg = vault.load()
        old = str(cfg.get("server", {}).get("proxyUrl") or "")
        cfg.setdefault("server", {})["proxyUrl"] = relay_url(port=port)
        vault.save(cfg)
        gw_port = int(cfg.get("server", {}).get("port") or DEFAULT_PORT)
        result["gateway_proxy"] = relay_url(port=port)
        result["gateway_proxy_before"] = old
        result["reloaded"] = AgyByom.reload_gateway(gw_port)
    except Exception as exc:
        result["gateway_proxy"] = None
        result["gateway_error"] = str(exc)
    return result


def uninstall(port: int = DEFAULT_RELAY_PORT) -> dict[str, Any]:
    """Remove autostart + AG_LS_PROXY, stop relay, clear gateway proxyUrl."""
    result: dict[str, Any] = {}
    remove_autostart()
    result["autostart_removed"] = get_autostart() is None
    result["stopped"] = stop_background(port)
    try:
        delete_user_env(ENV_NAME)
        result["env_removed"] = get_user_env(ENV_NAME) is None
    except OSError:
        result["env_removed"] = False
    try:
        cfg = vault.load()
        if cfg.get("server", {}).get("proxyUrl"):
            cfg["server"]["proxyUrl"] = ""
            vault.save(cfg)
            result["reloaded"] = AgyByom.reload_gateway(int(cfg["server"].get("port") or DEFAULT_PORT))
        result["gateway_proxy"] = ""
    except Exception as exc:
        result["gateway_error"] = str(exc)
    return result


def status(port: int = DEFAULT_RELAY_PORT) -> dict[str, Any]:
    out: dict[str, Any] = {
        "url": relay_url(port=port),
        "listening": is_listening(port=port),
        "state": read_state(),
        "user_env": get_user_env(ENV_NAME),
        "autostart": get_autostart(),
    }
    try:
        cfg = vault.load()
        out["gateway_proxy"] = str(cfg.get("server", {}).get("proxyUrl") or "")
        out["gateway_port"] = int(cfg.get("server", {}).get("port") or DEFAULT_PORT)
    except Exception as exc:
        out["gateway_proxy"] = None
        out["gateway_error"] = str(exc)
    return out
