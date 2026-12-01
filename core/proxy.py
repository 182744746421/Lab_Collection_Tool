# -*- coding: utf-8 -*-
"""代理核心：读取/写入 Windows 系统代理 + 三种代理策略 + 连通探测

策略 mode：
  system  跟随系统代理（读注册表，系统没开就直连）
  direct  强制直连（requests 不带 proxies）
  custom  自定义代理（http/https/socks5，SOCKS 自动转 socks5h 由代理解析 DNS）

固定白名单（永远直连，不参与代理）：127.0.0.1 / localhost / ::1 / 0.0.0.0
"""
from __future__ import annotations

import ctypes
import ipaddress
import socket
import subprocess
import time
import urllib.parse
import winreg
from typing import Optional

import requests

try:
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
except Exception:
    pass

REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
FIXED_BYPASS = ("127.0.0.1", "localhost", "::1", "0.0.0.0")
MODES = ("system", "direct", "custom")
MODE_LABELS = {"system": "跟随系统", "direct": "直连", "custom": "自定义代理"}


# ---------------- 系统代理读写 ---------------------------

def _reg_open(write: bool = False):
    return winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, REG_PATH, 0,
        winreg.KEY_WRITE if write else winreg.KEY_READ,
    )


def read_system_proxy() -> dict:
    """返回 {'enable':bool,'http','https','socks','ftp','raw','bypass'}"""
    data = {"enable": False, "http": "", "https": "", "socks": "", "ftp": "",
            "raw": "", "bypass": ""}
    try:
        with _reg_open() as key:
            data["enable"] = bool(winreg.QueryValueEx(key, "ProxyEnable")[0])
            data["raw"] = winreg.QueryValueEx(key, "ProxyServer")[0] or ""
            try:
                data["bypass"] = winreg.QueryValueEx(key, "ProxyOverride")[0] or ""
            except FileNotFoundError:
                data["bypass"] = ""
    except Exception:
        return data

    raw = data["raw"].strip()
    if raw:
        if "=" in raw:
            for part in raw.split(";"):
                if "=" not in part:
                    continue
                k, v = part.split("=", 1)
                k = k.strip().lower()
                if k in ("http", "https", "socks", "socks5", "ftp"):
                    data["https" if k == "socks5" else k] = v.strip()
        else:
            data["http"] = data["https"] = raw
    return data


def _refresh_wininet() -> None:
    """通知 WinINET 配置变更，让浏览器/终端立刻生效"""
    for opt in (37, 42, 95):
        try:
            ctypes.windll.wininet.InternetSetOptionW(0, opt, 0, 0)
        except Exception:
            pass


def _netsh(args: list) -> bool:
    """netsh winhttp 是机器级设置，只有管理员改得动。

    没管理员权限时只为这一条命令弹一次 UAC，不把整个程序拖成管理员。
    """
    cmdline = "netsh " + " ".join(str(a) for a in args)
    try:
        try:
            from .elevate import run_elevated
        except Exception:
            from core.elevate import run_elevated
        return bool(run_elevated(cmdline, wait=True))
    except Exception:
        return False


def set_windows_proxy(server: str, override: str) -> tuple[bool, str]:
    try:
        key = _reg_open(write=True)
        winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, server)
        winreg.SetValueEx(key, "ProxyOverride", 0, winreg.REG_SZ, override)
        winreg.CloseKey(key)
        _refresh_wininet()
        _netsh(["winhttp", "import", "proxy", "source=ie"])
        return True, "ok"
    except Exception as e:
        return False, str(e)


def disable_windows_proxy() -> tuple[bool, str]:
    try:
        key = _reg_open(write=True)
        winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 0)
        winreg.CloseKey(key)
        _refresh_wininet()
        _netsh(["winhttp", "reset", "proxy"])
        return True, "ok"
    except Exception as e:
        return False, str(e)


def clear_windows_proxy() -> tuple[bool, str]:
    try:
        key = _reg_open(write=True)
        winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 0)
        winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, "")
        winreg.SetValueEx(key, "ProxyOverride", 0, winreg.REG_SZ, "")
        winreg.CloseKey(key)
        _refresh_wininet()
        _netsh(["winhttp", "reset", "proxy"])
        return True, "ok"
    except Exception as e:
        return False, str(e)


def backup_system_proxy() -> dict:
    info = read_system_proxy()
    return {
        "enable": info["enable"],
        "raw": info["raw"],
        "bypass": info["bypass"],
    }


def restore_system_proxy(backup: dict) -> tuple[bool, str]:
    """用备份恢复系统代理"""
    if not backup:
        return False, "没有可恢复的备份"
    try:
        key = _reg_open(write=True)
        winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD,
                          1 if backup.get("enable") else 0)
        winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, backup.get("raw", "") or "")
        winreg.SetValueEx(key, "ProxyOverride", 0, winreg.REG_SZ, backup.get("bypass", "") or "")
        winreg.CloseKey(key)
        _refresh_wininet()
        if backup.get("raw"):
            _netsh(["winhttp", "import", "proxy", "source=ie"])
        else:
            _netsh(["winhttp", "reset", "proxy"])
        return True, "ok"
    except Exception as e:
        return False, str(e)


# ---------------- 地址解析 ----------------

def parse_addr(addr: str, proto: str, user: str = "", pwd: str = "") -> dict:
    """把用户输入整理成 host/port/user/pwd/proto。兼容 带协议前缀 或 user:pass@host:port"""
    raw = (addr or "").strip()
    u_name, u_pwd = (user or "").strip(), (pwd or "").strip()
    scheme = (proto or "http").strip().lower()

    if "://" in raw:
        p = urllib.parse.urlsplit(raw if "://" in raw else f"//{raw}")
        scheme = p.scheme or scheme
        if p.username:
            u_name = u_name or (p.username or "")
            u_pwd = u_pwd or (p.password or "")
        raw = p.netloc.split("@")[-1]
    elif "@" in raw:
        cred, raw = raw.rsplit("@", 1)
        if ":" in cred:
            u_name, u_pwd = cred.split(":", 1)

    host, port = raw, ""
    if raw.startswith("["):  # ipv6
        host, _, rest = raw.partition("]")
        host = host.lstrip("[")
        port = rest.lstrip(":").strip()
    elif ":" in raw:
        host, port = raw.rsplit(":", 1)

    return {
        "proto": scheme,
        "host": host.strip(),
        "port": port.strip(),
        "user": u_name,
        "pwd": u_pwd,
    }


def addr_url(policy: dict) -> str:
    p = parse_addr(policy.get("addr", ""), policy.get("proto", "http"),
                   policy.get("user", ""), policy.get("pwd", ""))
    if not p["host"] or not p["port"]:
        raise ValueError("代理地址未填写完整（示例 127.0.0.1:7890）")
    proto = p["proto"]
    if proto in ("socks5", "socks5h"):
        proto = "socks5h"  # 交给代理端解析 DNS，避免本机 DNS 污染/失败
    elif proto in ("http", "https"):
        pass
    else:
        proto = "http"
    cred = f"{p['user']}:{p['pwd']}@" if p["user"] else ""
    host = p["host"]
    if ":" in host and not host.startswith("["):  # ipv6
        host = f"[{host}]"
    return f"{proto}://{cred}{host}:{p['port']}"


def proxy_port(addr: str, proto: str, user="", pwd="") -> tuple[str, int] | None:
    p = parse_addr(addr, proto, user, pwd)
    try:
        return p["host"], int(p["port"])
    except Exception:
        return None


# ---------------- 白名单 ----------------

def merge_bypass(extra: str = "") -> list[str]:
    items = [x.strip() for x in (extra or "").replace(";", ",").split(",") if x.strip()]
    out = list(FIXED_BYPASS)
    for it in items:
        if it and it not in out:
            out.append(it)
    return out


def _ip_in_net(host: str, token: str) -> bool:
    try:
        return ipaddress.ip_address(host) in ipaddress.ip_network(token, strict=False)
    except Exception:
        return False


def should_bypass(host: str, bypass_list: list[str]) -> bool:
    if not host:
        return True
    host = host.strip("[]").lower()
    for token in bypass_list:
        t = token.strip().lower().lstrip("*").lstrip(".").lstrip("/")
        if not t:
            continue
        if t == "<local>":
            if "." not in host:
                return True
            continue
        if host == t or host.endswith("." + t):
            return True
        if "/" in token and _ip_in_net(host, token):
            return True
    return False


# ---------------- 策略 -> requests 代理 ----------------

def build_proxies(policy: dict, target_url: str) -> tuple[Optional[dict], str]:
    """返回 (proxies, 说明)。proxies=None 表示直连"""
    mode = (policy or {}).get("mode", "system")
    host = urllib.parse.urlsplit(target_url).hostname or ""
    bypass = merge_bypass(policy.get("bypass", ""))

    if mode == "direct":
        return None, "策略=直连，不走代理"
    if should_bypass(host, bypass):
        return None, f"目标 {host} 命中白名单，强制直连"

    if mode == "custom":
        if not policy.get("addr"):
            raise ValueError("自定义代理未填写地址")
        url = addr_url(policy)
        return {"http": url, "https": url}, f"策略=自定义 {url}"

    # system
    info = read_system_proxy()
    if not info["enable"]:
        return None, "系统代理未开启，直连"
    sys_bypass = merge_bypass(info["bypass"])
    if should_bypass(host, sys_bypass):
        return None, "系统代理白名单命中，直连"
    scheme = "https" if target_url.startswith("https://") else "http"
    server = info.get(scheme) or info.get("http") or info.get("socks")
    if not server:
        return None, "系统代理未配置有效地址，直连"
    if info.get("socks") and not info.get("http"):
        url = f"socks5h://{server}"
    else:
        url = f"http://{server}"
    return {"http": url, "https": url}, f"策略=跟随系统 {url}"


def policy_summary(policy: dict) -> str:
    mode = (policy or {}).get("mode", "system")
    if mode == "custom":
        try:
            return f"自定义 {addr_url(policy)}"
        except Exception:
            return "自定义（未填地址）"
    return MODE_LABELS.get(mode, mode)


# ---------------- 应用到系统代理（供外部浏览器使用） ----------------

SYS_PROTOCOLS = ("http", "https", "ftp", "socks")
DEFAULT_SYS_PROTOCOLS = ["http", "https", "ftp", "socks"]


def normalize_protocols(protocols=None) -> list[str]:
    """把用户勾选的协议规整成 http/https/ftp/socks 的有序子集（保持固定顺序）。"""
    if protocols is None:
        return list(DEFAULT_SYS_PROTOCOLS)
    if isinstance(protocols, bool):                     # 兼容旧参数
        return list(SYS_PROTOCOLS) if protocols else ["http", "https"]
    if isinstance(protocols, str):
        protocols = [protocols]
    picked = {str(x).strip().lower() for x in protocols if str(x).strip()}
    return [k for k in SYS_PROTOCOLS if k in picked]


def apply_policy_to_system(policy: dict, save_backup_cb=None,
                           bridge_port: int | None = None,
                           protocols=None) -> tuple[bool, str]:
    """把策略写到 Windows 系统代理。外部浏览器（Edge/Chrome）只认系统代理。
    写之前会先备份当前系统代理，通过 save_backup_cb 交给调用方保存。

    bridge_port：本地 HTTP 桥端口。给了就把 HTTP 类条目指向桥，
    这样只有 SOCKS 的上游也能被浏览器使用。
    protocols：要写进注册表 ProxyServer 的协议子集，可选 http/https/ftp/socks。
        Windows 的 ProxyServer 支持这四种（设置界面只暴露 HTTP）：
        - http/https/ftp 交给「HTTP 代理（或本地桥）」处理；
        - socks= 直接写上上游 SOCKS 地址，只有 Edge/Chrome(WinINET) 认，
          WinHTTP / .NET 读不到。
        不传 = 全写。"""
    mode = (policy or {}).get("mode", "system")
    backup = backup_system_proxy()
    if save_backup_cb:
        try:
            save_backup_cb(backup)
        except Exception:
            pass

    if mode == "system":
        return True, "跟随系统，无需改动"

    if mode == "direct":
        ok, ret = disable_windows_proxy()
        return ok, ("已切换为直连（系统代理已关闭）" if ok else ret)

    p = parse_addr(policy.get("addr", ""), policy.get("proto", "http"),
                   policy.get("user", ""), policy.get("pwd", ""))
    if not p["host"] or not p["port"]:
        return False, "自定义代理地址不完整，请按 127.0.0.1:7890 填写"

    protos = normalize_protocols(protocols)
    if not protos:
        return False, "至少要勾选一个协议（http / https / ftp / socks）"

    override = ",".join(merge_bypass(policy.get("bypass", "")))
    is_socks = p["proto"].startswith("socks")

    # HTTP 类条目指向谁：SOCKS 上游必须经桥；HTTP 上游直接指向上游
    http_target = f"127.0.0.1:{bridge_port}" if (is_socks and bridge_port) else f"{p['host']}:{p['port']}"

    parts: list[str] = []
    skipped: list[str] = []
    for key in protos:
        if key == "socks":
            if is_socks:
                parts.append(f"socks={p['host']}:{p['port']}")
            else:
                skipped.append("socks（上游是 HTTP 代理，不是 SOCKS 服务，写不了）")
            continue
        # http / https / ftp
        if is_socks and not bridge_port:
            skipped.append(f"{key}（SOCKS 上游要先启动本地桥才写得了）")
            continue
        parts.append(f"{key}={http_target}")

    if not parts:
        return False, ("勾选的协议都写不了：\n" + "\n".join("- " + s for s in skipped) +
                       "\n请勾选 socks，或先「启动本地桥」再勾 http/https/ftp。")

    server = ";".join(parts)
    ok, ret = set_windows_proxy(server, override)
    if not ok:
        return False, ret
    msg = f"已写入系统代理 {server}"
    if skipped:
        msg += "\n（跳过：" + "；".join(skipped) + "）"
    return True, msg


# ---------------- 连通探测 ----------------

def _port_open(host: str, port: int, timeout: float = 1.5) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False


def missing_socks() -> bool:
    try:
        import socks  # noqa: F401
        return False
    except Exception:
        return True


def probe(policy: dict, target: str, timeout: float = 8.0, check_exit_ip: bool = False) -> dict:
    """完整链路探测：策略解析 -> 代理端口 -> 目标站点 -> 延迟"""
    res = {
        "ok": False, "stage": "init", "code": None, "ms": None,
        "detail": "", "proxies": None, "desc": "", "insecure": False,
        "exit_ip": "", "target": target,
    }
    t0 = time.perf_counter()
    try:
        proxies, desc = build_proxies(policy, target)
    except Exception as e:
        res.update(stage="policy", detail=f"策略无效：{e}")
        return res
    res["proxies"], res["desc"] = proxies, desc

    # 代理模式下先查端口，快速定位"没开代理"
    if proxies:
        url = proxies.get("https") or proxies.get("http")
        if url.startswith("socks5h://"):
            missing = missing_socks()
            if missing:
                res.update(stage="dependency",
                           detail='缺少 SOCKS 依赖：在项目 venv 里执行 pip install "requests[socks]"')
                return res
        parts = urllib.parse.urlsplit(url)
        h, p = parts.hostname, parts.port
        if h and p:
            if not _port_open(h, p):
                res.update(stage="proxy_port",
                           detail=f"代理端口 {h}:{p} 没有监听（代理软件没启动/端口写错）")
                return res

    try:
        resp = requests.get(target, proxies=proxies, timeout=timeout, allow_redirects=True,
                            verify=not policy.get("insecure", False))
    except requests.exceptions.SSLError as e:
        # 抓包代理/Burp 证书不受信任，降级重试
        try:
            resp = requests.get(target, proxies=proxies, timeout=timeout,
                                allow_redirects=True, verify=False)
            res["insecure"] = True
        except Exception as e2:
            res.update(stage="ssl", detail=f"TLS 失败：{e2}")
            return res
    except requests.exceptions.ProxyError as e:
        res.update(stage="proxy", detail=f"代理转发失败（节点失效/规则拦截）：{e}")
        return res
    except requests.exceptions.ConnectTimeout:
        res.update(stage="timeout", detail="连接超时：代理或目标不可达")
        return res
    except requests.exceptions.ReadTimeout:
        res.update(stage="timeout", detail="读取超时：链路慢或目标无响应")
        return res
    except Exception as e:
        res.update(stage="request", detail=f"请求失败：{e}")
        return res

    res["ms"] = int((time.perf_counter() - t0) * 1000)
    res["code"] = resp.status_code
    if 200 <= resp.status_code < 400:
        res["ok"] = True
        res["stage"] = "done"
        res["detail"] = f"HTTP {resp.status_code}，{res['ms']} ms"
    else:
        res["stage"] = "http"
        res["detail"] = f"HTTP {resp.status_code}（站点可达但返回异常码）"

    if check_exit_ip and proxies:
        try:
            r = requests.get("https://httpbin.org/ip", proxies=proxies,
                             timeout=timeout, verify=False)
            res["exit_ip"] = r.json().get("origin", "")
        except Exception:
            res["exit_ip"] = ""

    return res


# ---------------- 常用代理预设 / 本机自动检测 ----------------

# 常见客户端默认端口：v2rayN / Clash / Burp / ss-local
PRESETS = [
    {"name": "v2rayN SOCKS5", "proto": "socks5", "addr": "127.0.0.1:10808",
     "note": "v2rayN 默认本地端口"},
    {"name": "v2rayN HTTP", "proto": "http", "addr": "127.0.0.1:10809",
     "note": "v2rayN 开启第二个端口时"},
    {"name": "Clash 混合", "proto": "socks5", "addr": "127.0.0.1:7890",
     "note": "Clash / Verge 混合端口"},
    {"name": "Clash HTTP", "proto": "http", "addr": "127.0.0.1:7891",
     "note": "Clash HTTP 端口"},
    {"name": "Burp Suite", "proto": "http", "addr": "127.0.0.1:8080",
     "note": "只抓包，不翻墙"},
    {"name": "SS / SSR 本地", "proto": "socks5", "addr": "127.0.0.1:1080",
     "note": "shadowsocks 本地端口"},
]

CANDIDATE_PORTS = (10808, 10809, 7890, 7891, 7897, 2080, 1080, 20171, 20172, 8080)

DEFAULT_OVERSEAS = "https://tryhackme.com/"
DEFAULT_DOMESTIC = "https://www.baidu.com/"


_IP_RE = None


def _exit_ip_via(proxies: Optional[dict], timeout: float = 4.0) -> str:
    """查出口 IP：国内接口优先（快、不受墙影响），再用国外接口兜底"""
    global _IP_RE
    if _IP_RE is None:
        import re
        _IP_RE = re.compile(r"\d{1,3}(?:\.\d{1,3}){3}")
    urls = (
        "https://www.taobao.com/help/getip.php",
        "https://myip.ipip.net",
        "https://ip.useragentinfo.com/json",
        "https://ipinfo.io/ip",
        "https://api.ipify.org",
        "https://httpbin.org/ip",
    )
    for url in urls:
        try:
            r = requests.get(url, proxies=proxies, timeout=timeout, verify=False,
                             headers={"User-Agent": "Mozilla/5.0"})
            text = r.text.strip()
            m = _IP_RE.search(text)
            if m:
                return m.group(0)
        except Exception:
            continue
    return ""


def scan_local_proxies(target: str = DEFAULT_OVERSEAS, timeout: float = 4.0,
                       ports: tuple = CANDIDATE_PORTS) -> list[dict]:
    """扫描本机常见代理端口，逐个用 http / socks5 试连目标站，返回可用清单。"""
    from concurrent.futures import ThreadPoolExecutor

    socks_ok = not missing_socks()

    def check(port: int, proto: str) -> Optional[dict]:
        if not _port_open("127.0.0.1", port, 0.5):
            return None
        if proto.startswith("socks") and not socks_ok:
            return {"port": port, "proto": proto, "ok": False, "ms": None,
                    "detail": "缺少 PySocks 依赖", "exit_ip": ""}
        url = f"{proto}://127.0.0.1:{port}"
        proxies = {"http": url, "https": url}
        t0 = time.perf_counter()
        try:
            r = requests.get(target, proxies=proxies, timeout=timeout, verify=False,
                             headers={"User-Agent": "Mozilla/5.0"})
            ms = int((time.perf_counter() - t0) * 1000)
            ok = 200 <= r.status_code < 400
            if not ok:
                return {"port": port, "proto": proto, "ok": False, "ms": ms,
                        "detail": f"HTTP {r.status_code}", "exit_ip": ""}
            return {"port": port, "proto": proto, "ok": True, "ms": ms,
                    "detail": f"HTTP {r.status_code}", "exit_ip": _exit_ip_via(proxies, timeout)}
        except Exception as e:
            return {"port": port, "proto": proto, "ok": False,
                    "ms": int((time.perf_counter() - t0) * 1000),
                    "detail": type(e).__name__, "exit_ip": ""}

    jobs = [(p, "socks5") for p in ports] + [(p, "http") for p in ports]
    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for r in pool.map(lambda x: check(*x), jobs):
            if r:
                results.append(r)
    results.sort(key=lambda r: (not r["ok"], r["ms"] if r["ms"] else 99999))
    return results


def verify_policy(policy: dict, overseas: str = DEFAULT_OVERSEAS,
                  domestic: str = DEFAULT_DOMESTIC,
                  timeout: float = 8.0) -> dict:
    """验证代理是否真的起作用：出口 IP 对比 + 海外/国内站点可达性"""
    out = {
        "ok": False, "verdict": "", "level": "error",
        "direct_ip": "", "proxy_ip": "",
        "overseas": {}, "domestic": {}, "policy": policy_summary(policy),
    }
    out["direct_ip"] = _exit_ip_via(None, timeout)
    out["overseas"] = probe(policy, overseas, timeout)
    out["domestic"] = probe(policy, domestic, timeout)
    if out["overseas"].get("proxies"):
        out["proxy_ip"] = _exit_ip_via(out["overseas"]["proxies"], timeout)
    if not out["proxy_ip"] and out["domestic"].get("proxies"):
        out["proxy_ip"] = _exit_ip_via(out["domestic"]["proxies"], timeout)

    ov = out["overseas"]
    if not ov.get("ok"):
        if policy.get("mode") != "direct" and not out["domestic"].get("ok"):
            out["level"] = "error"
            out["verdict"] = "上游代理不可用：连国内站点都没通（端口没在监听，或节点已失效）"
        else:
            out["level"] = "error"
            out["verdict"] = (f"海外站点不可达：{ov.get('detail') or ov.get('stage')}"
                              "（代理链路是通的，换节点或换规则再试）")
        return out

    if out["proxy_ip"] and out["direct_ip"] and out["proxy_ip"] != out["direct_ip"]:
        out["ok"] = True
        out["level"] = "ok"
        out["verdict"] = f"代理生效：出口 {out['direct_ip']} → {out['proxy_ip']}"
    elif policy.get("mode") == "direct":
        out["ok"] = True
        out["level"] = "warn"
        out["verdict"] = "当前是直连策略，海外站点竟然可达（可能本机网络已能直连）"
    elif not out["proxy_ip"]:
        out["level"] = "warn"
        out["verdict"] = "海外站点已返回，但查不到出口 IP，无法确认是否走代理"
    else:
        out["level"] = "warn"
        out["verdict"] = "海外站点可达，但出口 IP 没变：上游代理规则把该域名走了直连"
    return out


def system_proxy_text() -> str:
    """给界面显示用的一句话系统代理状态"""
    info = read_system_proxy()
    if not info["enable"]:
        return "未开启（直连）"
    bits = []
    for name, key in (("http", "http"), ("https", "https"), ("socks", "socks"), ("ftp", "ftp")):
        if info.get(key):
            bits.append(f"{name}={info[key]}")
    if bits:
        return "；".join(bits) + (f"（绕过 {info['bypass']}）" if info["bypass"] else "")
    return "已开启但地址为空"
