# -*- coding: utf-8 -*-
"""本地 HTTP 代理桥

Windows 系统代理（Edge / Chrome / 多数桌面程序）只认 HTTP 代理，
但 v2rayN 这类客户端常常只监听 SOCKS5（默认 10808）。
本模块在 127.0.0.1 上再开一个 HTTP 代理端口（15800 起找空位），
把收到的 CONNECT / 普通 HTTP 请求转交给上游 SOCKS5 或 HTTP 代理。

这样系统代理只填 http://127.0.0.1:15800，就能用上只有 SOCKS 的节点。

用法：
    bridge = HttpProxyBridge({"proto": "socks5", "host": "127.0.0.1", "port": 10808})
    bridge.start()
    bridge.port    # 实际端口
    bridge.stop()
"""
from __future__ import annotations

import base64
import ipaddress
import socket
import socketserver
import threading
from typing import Optional

DEFAULT_PORT = 15800
MAX_PORT = 15900


# ---------------- 基础工具 ----------------

def _recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("连接被对端关闭")
        buf += chunk
    return buf


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except Exception:
        return False


def _socks5_tunnel(up, dst_host: str, dst_port: int, timeout: float = 10.0) -> socket.socket:
    """通过上游 SOCKS5 建立到 dst 的隧道"""
    s = socket.create_connection((up["host"], int(up["port"]),), timeout=timeout)
    try:
        s.settimeout(timeout)
        user, pwd = up.get("user") or "", up.get("pwd") or ""
        methods = b"\x00\x02" if user else b"\x00"
        s.sendall(b"\x05" + bytes([len(methods)]) + methods)
        ver, method = _recv_exact(s, 2)
        if ver != 0x05:
            raise ConnectionError("上游不是 SOCKS5 服务")
        if method == 0x02:
            u, p = user.encode(), pwd.encode()
            s.sendall(b"\x01" + bytes([len(u)]) + u + bytes([len(p)]) + p)
            if _recv_exact(s, 2)[1] != 0x00:
                raise ConnectionError("SOCKS5 账号或密码错误")
        elif method != 0x00:
            raise ConnectionError("上游 SOCKS5 没有可用的认证方式")

        if _is_ip(dst_host):
            ip = ipaddress.ip_address(dst_host)
            atyp = b"\x01" if ip.version == 4 else b"\x04"
            addr = ip.packed
        else:
            atyp = b"\x03"
            try:
                raw_host = dst_host.encode("idna")
            except Exception:
                raw_host = dst_host.encode("utf-8", "ignore")
            raw_host = raw_host[:255]
            addr = bytes([len(raw_host)]) + raw_host
        s.sendall(b"\x05\x01\x00" + atyp + addr + dst_port.to_bytes(2, "big"))

        rep = _recv_exact(s, 2)          # VER + REP
        if rep[1] != 0x00:
            raise ConnectionError(f"SOCKS5 连接目标失败，错误码 {rep[1]}")
        _recv_exact(s, 1)                # RSV
        atyp_reply = _recv_exact(s, 1)[0]
        if atyp_reply == 0x01:
            _recv_exact(s, 4)
        elif atyp_reply == 0x04:
            _recv_exact(s, 16)
        elif atyp_reply == 0x03:
            n = _recv_exact(s, 1)[0]
            _recv_exact(s, n)
        _recv_exact(s, 2)  # 端口
        s.settimeout(None)
        return s
    except Exception:
        try:
            s.close()
        except Exception:
            pass
        raise


def _http_tunnel(up, dst_host: str, dst_port: int, timeout: float = 10.0) -> socket.socket:
    """通过上游 HTTP 代理建立 CONNECT 隧道"""
    s = socket.create_connection((up["host"], int(up["port"])), timeout=timeout)
    try:
        s.settimeout(timeout)
        req = f"CONNECT {dst_host}:{dst_port} HTTP/1.1\r\nHost: {dst_host}:{dst_port}\r\n"
        if up.get("user"):
            token = base64.b64encode(f"{up['user']}:{up.get('pwd', '')}".encode()).decode()
            req += f"Proxy-Authorization: Basic {token}\r\n"
        req += "Proxy-Connection: keep-alive\r\n\r\n"
        s.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = s.recv(4096)
            if not chunk:
                raise ConnectionError("上游 HTTP 代理提前断开")
            buf += chunk
            if len(buf) > 65536:
                raise ConnectionError("上游 HTTP 代理响应异常")
        head = buf.split(b"\r\n\r\n", 1)[0]
        status = head.split(b"\r\n", 1)[0].decode("latin-1", "ignore")
        if " 200" not in status:
            raise ConnectionError(f"上游 HTTP 代理拒绝：{status}")
        s.settimeout(None)
        return s
    except Exception:
        try:
            s.close()
        except Exception:
            pass
        raise


def open_tunnel(up: dict, dst_host: str, dst_port: int, timeout: float = 10.0) -> socket.socket:
    proto = (up.get("proto") or "socks5").lower()
    if proto.startswith("socks"):
        return _socks5_tunnel(up, dst_host, dst_port, timeout)
    return _http_tunnel(up, dst_host, dst_port, timeout)


def _relay(a: socket.socket, b: socket.socket) -> None:
    """双向搬运，任意一方结束就收尾"""
    def pump(src: socket.socket, dst: socket.socket):
        try:
            while True:
                data = src.recv(65536)
                if not data:
                    break
                dst.sendall(data)
        except Exception:
            pass
        finally:
            try:
                dst.shutdown(socket.SHUT_WR)
            except Exception:
                pass

    t1 = threading.Thread(target=pump, args=(a, b), daemon=True)
    t2 = threading.Thread(target=pump, args=(b, a), daemon=True)
    t1.start()
    t2.start()
    t1.join()
    t2.join()


def _read_head(conn: socket.socket, limit: int = 131072) -> bytes:
    conn.settimeout(20)
    buf = b""
    while b"\r\n\r\n" not in buf:
        chunk = conn.recv(4096)
        if not chunk:
            raise ConnectionError("客户端提前断开")
        buf += chunk
        if len(buf) > limit:
            raise ConnectionError("请求头过大")
    return buf


# ---------------- 处理器 ----------------

class _Handler(socketserver.BaseRequestHandler):
    def handle(self):
        conn = self.request
        try:
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            head = _read_head(conn)
            head_only, sep, rest = head.partition(b"\r\n\r\n")
            lines = head_only.split(b"\r\n")
            request_line = lines[0].decode("latin-1", "ignore")
            method = request_line.split(" ")[0].upper() if request_line else ""
            headers = {}
            for line in lines[1:]:
                if b":" in line:
                    k, v = line.split(b":", 1)
                    headers[k.strip().lower().decode("latin-1", "ignore")] = v.strip().decode("latin-1", "ignore")

            if method == "CONNECT":
                target = request_line.split(" ")[1]
                host, _, port = target.rpartition(":")
                port = int(port) if port.isdigit() else 443
                up = self.server.upstream  # type: ignore[attr-defined]
                tunnel = open_tunnel(up, host.strip("[]"), port)
                conn.sendall(b"HTTP/1.1 200 Connection Established\r\nProxy-Agent: LocalBridge\r\n\r\n")
                if rest:
                    tunnel.sendall(rest)
                _relay(conn, tunnel)
                tunnel.close()
            else:
                # 普通 HTTP：把绝对 URI 改写成 origin-form，再走隧道
                parts = request_line.split(" ")
                url = parts[1] if len(parts) > 1 else ""
                if url.lower().startswith("http://"):
                    scheme, _, remainder = url.partition("://")
                    host_port, _, path = remainder.partition("/")
                    path = "/" + path if path else "/"
                    host, _, port_s = host_port.partition(":")
                    port = int(port_s) if port_s.isdigit() else 80
                else:
                    host = headers.get("host", "")
                    host, _, port_s = host.partition(":")
                    port = int(port_s) if port_s.isdigit() else 80
                    path = url or "/"
                if not host:
                    raise ConnectionError("缺少 Host")
                up = self.server.upstream  # type: ignore[attr-defined]
                tunnel = open_tunnel(up, host.strip("[]"), port)

                new_lines = [f"{parts[0]} {path} {parts[2] if len(parts) > 2 else 'HTTP/1.1'}"]
                for k, v in headers.items():
                    if k in ("proxy-connection", "connection", "keep-alive"):
                        continue
                    new_lines.append(f"{k}: {v}")
                new_lines.append("Connection: close")
                payload = ("\r\n".join(new_lines) + "\r\n\r\n").encode("latin-1", "ignore") + rest
                tunnel.sendall(payload)
                _relay(conn, tunnel)
                tunnel.close()
        except Exception:
            try:
                conn.sendall(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            except Exception:
                pass
        finally:
            try:
                conn.close()
            except Exception:
                pass


class _Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, addr, handler, upstream):
        self.upstream = upstream
        super().__init__(addr, handler)


# ---------------- 对外接口 ----------------

class HttpProxyBridge:
    """本地 HTTP -> 上游（SOCKS5 / HTTP）桥"""

    def __init__(self, upstream: dict, preferred_port: int = DEFAULT_PORT):
        self.upstream = dict(upstream or {})
        self.preferred_port = int(preferred_port or DEFAULT_PORT)
        self.port = 0
        self._server: Optional[_Server] = None
        self._thread: Optional[threading.Thread] = None

    @property
    def running(self) -> bool:
        return self._server is not None

    def start(self, timeout: float = 2.0) -> tuple[bool, str]:
        if self.running:
            return True, f"已在运行 127.0.0.1:{self.port}"
        up = self.upstream
        if not up.get("host") or not up.get("port"):
            return False, "上游代理地址不完整"
        try:
            socket.create_connection((up["host"], int(up["port"])), timeout=timeout).close()
        except Exception as e:
            return False, f"上游 {up['host']}:{up['port']} 连不上：{e}"

        last_err = ""
        for port in range(self.preferred_port, MAX_PORT):
            try:
                self._server = _Server(("127.0.0.1", port), _Handler, self.upstream)
            except OSError as e:
                last_err = str(e)
                continue
            self.port = self._server.server_address[1]
            self._thread = threading.Thread(target=self._server.serve_forever,
                                            kwargs={"poll_interval": 0.3}, daemon=True)
            self._thread.start()
            return True, f"本地 HTTP 桥已启动 127.0.0.1:{self.port} → {up.get('proto')} {up['host']}:{up['port']}"
        return False, f"找不到可用端口（{last_err}）"

    def stop(self) -> None:
        if not self._server:
            return
        try:
            self._server.shutdown()
            self._server.server_close()
        except Exception:
            pass
        self._server = None
        self._thread = None
        self.port = 0


# ---------------- 全局共享一个桥（代理页 / 菜单页复用同一端口） ----------------

_shared: Optional[HttpProxyBridge] = None


def _key(up: dict) -> tuple:
    return (str(up.get("proto")), str(up.get("host")), str(up.get("port")),
            str(up.get("user")), str(up.get("pwd")))


def get_shared_bridge(upstream: dict) -> HttpProxyBridge:
    """拿到全局桥：上游相同就复用，不同就换一个"""
    global _shared
    up = dict(upstream or {})
    if _shared and _shared.running and getattr(_shared, "_key", None) == _key(up):
        return _shared
    if _shared and _shared.running:
        _shared.stop()
    _shared = HttpProxyBridge(up)
    _shared._key = _key(up)
    return _shared


def shared_bridge() -> Optional[HttpProxyBridge]:
    return _shared
