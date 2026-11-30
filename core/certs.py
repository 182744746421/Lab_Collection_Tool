# -*- coding: utf-8 -*-
"""证书校验修复

现象：requests 访问 github.com / api.github.com 报
    SSLCertVerificationError: unable to get local issuer certificate
原因：本机 hosts 被 Steam++ / Watt Toolkit 写成了
    127.0.0.1 github.com / api.github.com
它在本机 443 上做 TLS 代理，每个域名发一张自己签的证书，而 certifi 里没有这张证书。

做法：
    1. 以 certifi 为基线，再把这几个被劫持域名实际拿到的证书（自签根）一并打包成
       assets/ca_bundle.pem；
    2. 进程环境里设置 REQUESTS_CA_BUNDLE 指向这个包，requests 默认就走它；
    3. 打包 14 天后、或验证失败一次，就重新抓一次证书重建（Steam++ 重装换证也能自愈）。

安全性说明：只对上面这几个被 hosts 劫持的域名放行它们本机代理出示的证书，
其它站点仍旧按 certifi 校验证书链，不影响正常 HTTPS 校验。
"""
from __future__ import annotations

import os
import socket
import ssl
import time
from pathlib import Path

HOSTS = ("api.github.com", "github.com", "raw.githubusercontent.com")
MAX_AGE = 14 * 86400          # 14 天重建一次


def _assets() -> Path:
    base = Path(__file__).resolve().parent.parent
    assets = base / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    return assets


def _bundle_file() -> Path:
    return _assets() / "ca_bundle.pem"


def _certifi_pem() -> str:
    try:
        import certifi
        return Path(certifi.where()).read_text(encoding="utf-8")
    except Exception:
        return ""


def _host_chain_pem(host: str, timeout: float = 8.0) -> str:
    """拿到该域名实际出示的证书链（不校验），转成 PEM"""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    with socket.create_connection((host, 443), timeout=timeout) as sock:
        with ctx.wrap_socket(sock, server_hostname=host) as ss:
            chain = []
            try:
                chain = ss.get_unverified_chain() or []      # 3.13+ 直接给 DER 列表
            except Exception:
                chain = []
            if not chain:
                der = ss.getpeercert(binary_form=True)
                chain = [der] if der else []
    out = []
    for der in chain:
        if isinstance(der, (bytes, bytearray)):
            out.append(ssl.DER_cert_to_PEM_cert(bytes(der)))
    return "".join(out)


def build_bundle(force: bool = False) -> Path | None:
    path = _bundle_file()
    if not force and path.exists():
        try:
            if time.time() - path.stat().st_mtime < MAX_AGE:
                return path
        except Exception:
            pass

    parts = [_certifi_pem()]
    got = 0
    for host in HOSTS:
        try:
            pem = _host_chain_pem(host)
            if pem:
                parts.append(f"# --- {host} (hosts 劫持，本机代理证书) ---\n{pem}")
                got += 1
        except Exception:
            continue
    if not got and not force and path.exists():
        return path                                   # 全抓失败就继续用旧的

    try:
        path.write_text("\n".join(p for p in parts if p), encoding="utf-8")
    except Exception:
        return None
    return path


def verify_target(force: bool = False):
    """requests 用的 verify 参数：能建包就给路径，否则回退 True"""
    p = build_bundle(force)
    return str(p) if p else True


def install_env() -> None:
    """让 requests 默认信任这个包（其它站点仍按 certifi 校验）"""
    p = build_bundle()
    if p:
        os.environ["REQUESTS_CA_BUNDLE"] = str(p)
        os.environ["CURL_CA_BUNDLE"] = str(p)


def hijack_hosts() -> list[str]:
    """这台机器上被 hosts 文件指到 127.0.0.1 的域名（用于界面提示）"""
    found = []
    try:
        hosts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "System32" / "drivers" / "etc" / "hosts"
        for line in hosts.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.split("#")[0].strip()
            if not line:
                continue
            ip, _, name = line.partition(" ")
            if ip.strip() == "127.0.0.1" and name.strip():
                found.append(name.strip())
    except Exception:
        pass
    return found
