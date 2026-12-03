# -*- coding: utf-8 -*-
"""靶场打开时的「DNS 守护 + 标签页监控」。

所有靶场（国内在线 / 国外在线 / 本地一键起环境）打开时都走这一套：

    1) 备份：只读，把每块网卡当前的 DNS 记下来（DHCP 的记成 DHCP，手动的把全部 IP
       都用 re.findall 抓全，避免丢了备用 DNS）
    2) 切换：起一个管理员助手（一次 UAC），把 IPv4/IPv6 的 DNS 全切成 DHCP 默认
    3) 打开：自动识别系统默认浏览器，用它打开靶场；Chromium 系（Edge/Chrome/Brave 等）
       带 DevTools 端口启动，按「标签页」级别监控；其它浏览器退回窗口级监控
    4) 还原：标签页全部关掉 → 写还原信号 → 助手把 DNS 恢复成备份
    5) 兜底：助手还盯着主程序 PID 与 6 小时超时，程序被关掉或超时也会自动还原，
       不会把机器留在 DHCP 状态

对外的用法：
    from core import lab_session
    lab_session.open_lab("https://buuoj.cn/", "BUUCTF")
"""
from __future__ import annotations

import atexit
import ctypes
import json
import os
import re
import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

from core.config import app_dir
from core.logbus import log as _log

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

STATE_DIR = app_dir() / "cache"
STATE_DIR.mkdir(parents=True, exist_ok=True)
FLAG_PATH = STATE_DIR / "dns_restore.flag"
PS1_PATH = STATE_DIR / "dns_guard.ps1"
GUARD_LOG = STATE_DIR / "dns_guard.log"
PORT_FILE = STATE_DIR / "lab_browser_port.txt"
PROFILE_DIR = STATE_DIR / "lab_browser_profile"

_lock = threading.RLock()
_state = {"guard": False, "chromium": False, "port": 0, "targets": {}, "watch": None}

_CHROMIUM_NAMES = {
    "chrome.exe", "msedge.exe", "brave.exe", "opera.exe", "vivaldi.exe",
    "chromium.exe", "thorium.exe", "360chrome.exe", "360chromex.exe",
    "qqbrowser.exe", "sogouexplorer.exe",
}

_PRETTY = {
    "msedge.exe": "Microsoft Edge", "chrome.exe": "Google Chrome", "firefox.exe": "Firefox",
    "brave.exe": "Brave", "opera.exe": "Opera", "vivaldi.exe": "Vivaldi",
    "chromium.exe": "Chromium", "360chrome.exe": "360 极速浏览器",
    "360chromex.exe": "360 极速浏览器", "qqbrowser.exe": "QQ 浏览器",
    "sogouexplorer.exe": "搜狗浏览器", "iexplore.exe": "Internet Explorer",
}


# ---------------------------------------------------------------- 小工具
def _run(cmd, timeout: int = 25):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                              errors="ignore", timeout=timeout,
                              creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0)
    except Exception:
        return None


def _basename(path: str) -> str:
    return os.path.basename(path or "").strip().lower()


# ---------------------------------------------------------------- 默认浏览器
def _exe_from_command(cmd: str) -> str:
    cmd = (cmd or "").strip()
    if not cmd:
        return ""
    if cmd[0] == '"':
        end = cmd.find('"', 1)
        return cmd[1:end] if end > 0 else ""
    for token in cmd.split():
        if token.lower().endswith(".exe"):
            return token
    return ""


def default_browser() -> dict:
    """读注册表拿系统默认浏览器：{name, exe, progid, chromium}"""
    progid, exe = "", ""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice") as k:
            progid = str(winreg.QueryValueEx(k, "ProgId")[0])
    except Exception:
        progid = ""
    if progid:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, progid + r"\shell\open\command") as k:
                exe = _exe_from_command(str(winreg.QueryValueEx(k, "")[0]))
        except Exception:
            exe = ""
    if not exe or not Path(exe).exists():
        for cand in (
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files\Mozilla Firefox\firefox.exe",
        ):
            if Path(cand).exists():
                exe = cand
                break
    base = _basename(exe)
    return {"name": _PRETTY.get(base, base.replace(".exe", "") or "未知浏览器"),
            "exe": exe, "progid": progid, "chromium": base in _CHROMIUM_NAMES}


# ---------------------------------------------------------------- DNS 备份 / 切换 / 还原
def adapters() -> list:
    """所有网卡别名（含已断开的），顺序稳定"""
    r = _run(['powershell', '-NoProfile', '-Command',
              '[Console]::OutputEncoding=[Text.Encoding]::UTF8; '
              'Get-NetAdapter | Select-Object -ExpandProperty InterfaceAlias'])
    if not r or r.returncode != 0:
        return []
    return [x.strip() for x in (r.stdout or "").splitlines() if x.strip()]


def backup_dns() -> dict:
    """{网卡: (是否DHCP, [全部DNS])}，只读，不需要管理员"""
    result = {}
    for name in adapters():
        r = _run(['netsh', 'interface', 'ipv4', 'show', 'dns', name])
        out = (r.stdout or "") if r else ""
        if not out:
            continue
        if re.search(r"DHCP", out, re.I):
            result[name] = (True, [])
        else:
            # 全局抓取，主备 DNS 一个都不丢
            ips = re.findall(r"\d+\.\d+\.\d+\.\d+", out)
            result[name] = (False, ips)
    return result


def _netsh_set(alias: str, source: str = "dhcp", ip: str = "", index: int = 0, v6: bool = False) -> str:
    a = alias.replace('"', "'")
    ver = "ipv6" if v6 else "ipv4"
    if source == "dhcp" and not ip:
        return f'netsh interface {ver} set dnsservers name="{a}" source=dhcp'
    if index <= 1:
        return f'netsh interface {ver} set dnsservers name="{a}" static {ip}'
    return f'netsh interface {ver} add dnsservers name="{a}" address={ip} index={index}'


def _build_ps1(backup: dict, parent_pid: int) -> str:
    """管理员助手脚本：切 DHCP → 等还原信号（或超时/主程序退出）→ 按备份还原"""
    lines = [
        "$ErrorActionPreference = 'SilentlyContinue'",
        f"function L($m) {{ Add-Content -LiteralPath '{GUARD_LOG}' -Value ('[' + (Get-Date -Format 'HH:mm:ss') + '] ' + $m) -Encoding UTF8 }}",
        "L 'DNS 守护启动（管理员）'",
        f"Remove-Item -LiteralPath '{FLAG_PATH}' -Force",
        "# ---- 切成 DHCP 默认 DNS",
    ]
    for alias in backup.keys():
        lines.append(_netsh_set(alias, "dhcp"))
        lines.append(_netsh_set(alias, "dhcp", v6=True))
    lines += [
        "ipconfig /flushdns > $null",
        "L '已切到 DHCP 默认 DNS'",
        "$deadline = (Get-Date).AddMinutes(360)",
        f"while (-not (Test-Path -LiteralPath '{FLAG_PATH}') -and (Get-Date) -lt $deadline "
        f"-and (Get-Process -Id {parent_pid} -ErrorAction SilentlyContinue)) {{ Start-Sleep -Milliseconds 1200 }}",
        "L '收到还原信号（标签页关闭 / 主程序退出 / 超时），开始恢复'",
        "# ---- 按备份还原",
    ]
    for alias, (is_dhcp, ips) in backup.items():
        if is_dhcp:
            lines.append(_netsh_set(alias, "dhcp"))
            lines.append(_netsh_set(alias, "dhcp", v6=True))
        elif ips:
            lines.append(_netsh_set(alias, ip=ips[0], index=1))
            for i, ip in enumerate(ips[1:], start=2):
                lines.append(_netsh_set(alias, ip=ip, index=i))
    lines += [
        "ipconfig /flushdns > $null",
        "ipconfig /registerdns > $null",
        "L 'DNS 已恢复为打开前的配置'",
        f"Remove-Item -LiteralPath '{FLAG_PATH}' -Force",
    ]
    return "\r\n".join(lines) + "\r\n"


def start_guard() -> bool:
    """备份 + 提权切 DHCP；返回 False 表示没切（用户拒绝 UAC 或备份为空）"""
    try:
        backup = backup_dns()
    except Exception:
        return False
    if not backup:
        return False
    detail = "；".join(f"{k}={'DHCP' if v[0] else ('/'.join(v[1]) or '空')}" for k, v in backup.items())
    _log(f"[DNS] 已备份 {len(backup)} 块网卡：{detail}", "info")
    try:
        PS1_PATH.write_text(_build_ps1(backup, os.getpid()), encoding="utf-8-sig")
    except Exception:
        return False
    try:
        from core import elevate
        args = ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                '-WindowStyle', 'Hidden', '-File', str(PS1_PATH)]
        if elevate.is_admin():
            # 已经是管理员：直接起助手，run_elevated 那条路会同步等，助手要待命几小时
            subprocess.Popen(args, creationflags=CREATE_NO_WINDOW)
            ok = True
        else:
            ok = elevate.run_elevated('powershell -NoProfile -ExecutionPolicy Bypass '
                                      f'-WindowStyle Hidden -File "{PS1_PATH}"',
                                      wait=False, timeout_ms=15000)
    except Exception:
        ok = False
    if ok:
        _state["guard"] = True
        _log("[DNS] 已把网卡 DNS 切成 DHCP 默认（管理员助手在后台待命）", "ok")
    else:
        _log("[DNS] 未获得管理员权限，DNS 保持原样，继续打开靶场", "warn")
    return ok


def request_restore(reason: str = "标签页已关闭") -> None:
    """写还原信号：管理员助手看到后立刻恢复备份"""
    if not _state.get("guard"):
        return
    try:
        FLAG_PATH.write_text(reason + "\n", encoding="utf-8")
        _log(f"[DNS] {reason}，正在恢复备份 DNS", "ok")
    except Exception:
        pass


atexit.register(lambda: request_restore("主程序退出") if _state.get("guard") else None)


def _is_local(host: str) -> bool:
    """本机地址（本地靶场）不需要切 DNS"""
    return (host in ("127.0.0.1", "localhost", "::1", "") or host.startswith("127."))


# ---------------------------------------------------------------- 浏览器：打开 + 标签页监控
def _free_port() -> int:
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]
    finally:
        s.close()


def _cdp_pages(port: int):
    """DevTools 的标签页列表；连不上返回 None"""
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/json/list",
                                     headers={"Host": f"127.0.0.1:{port}"})
        with urllib.request.urlopen(req, timeout=2) as r:
            data = json.loads(r.read().decode("utf-8", "ignore"))
        return [str(t.get("url", "")) for t in data if t.get("type") == "page"]
    except Exception:
        return None


def _cdp_port() -> int:
    """沿用上次的调试端口（浏览器还活着就直接复用），否则挑一个空闲端口"""
    try:
        port = int(PORT_FILE.read_text(encoding="utf-8").strip())
        if _cdp_pages(port) is not None:
            return port
    except Exception:
        pass
    port = _free_port()
    try:
        PORT_FILE.write_text(str(port), encoding="utf-8")
    except Exception:
        pass
    return port


def _host_of(url: str) -> str:
    m = re.match(r"https?://([^/:]+)", url or "", re.I)
    return (m.group(1) if m else "").lower()


def _launch_chromium(exe: str, url: str, port: int) -> bool:
    args = [exe, f"--remote-debugging-port={port}", f"--user-data-dir={PROFILE_DIR}",
            "--no-first-run", "--no-default-browser-check", url]
    try:
        subprocess.Popen(args, creationflags=CREATE_NO_WINDOW)
        return True
    except Exception:
        return False


def _windows_of(exe_name: str) -> int:
    """该浏览器进程当前有几个可见窗口（非 Chromium 的回退监控）"""
    if os.name != "nt":
        return 0
    user32 = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def _cb(hwnd, _):
        try:
            if not user32.IsWindowVisible(hwnd):
                return True
            pid = ctypes.c_ulong()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if not pid.value:
                return True
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid.value)
            if not h:
                return True
            try:
                buf = ctypes.create_unicode_buffer(1024)
                size = ctypes.c_ulong(1024)
                if ctypes.windll.kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                    if _basename(buf.value) == exe_name:
                        found.append(1)
            finally:
                ctypes.windll.kernel32.CloseHandle(h)
        except Exception:
            pass
        return True

    user32.EnumWindows(_cb, 0)
    return len(found)


def _add_target(url: str, title: str) -> None:
    host = _host_of(url)
    with _lock:
        _state["targets"][url] = {"host": host, "title": title, "seen": False, "t0": time.time()}


def _watch_loop() -> None:
    """每秒一轮：标签页还在不在；全部关掉就还原 DNS"""
    misses = 0
    while True:
        time.sleep(1.0)
        with _lock:
            targets = dict(_state["targets"])
        if not targets:
            break
        if _state["chromium"]:
            pages = _cdp_pages(_state["port"])
            if pages is None:                    # 浏览器整个被关掉
                misses += 1
                if misses >= 3:
                    with _lock:
                        _state["targets"].clear()
                    break
                continue
            misses = 0
            now = time.time()
            for url, info in list(targets.items()):
                hosts = {_host_of(p) for p in pages}
                if info["host"] in hosts:
                    info["seen"] = True
                elif info["seen"]:
                    with _lock:
                        _state["targets"].pop(url, None)
                    _log(f"[监控] 标签页已关闭：{info['title'] or url}", "info")
                elif now - info.get("t0", now) > 40:
                    with _lock:              # 40 秒都没等到这个标签页，别拿它卡住还原
                        _state["targets"].pop(url, None)
                    _log(f"[监控] 没等到标签页，停止监控：{info['title'] or url}", "warn")
        else:
            still = _windows_of(_basename(default_browser()["exe"]))
            if still:
                for info in targets.values():
                    info["seen"] = True
            elif any(i["seen"] for i in targets.values()):
                with _lock:
                    _state["targets"].clear()
                break
    with _lock:
        rest = bool(_state["targets"])
        _state["watch"] = None
    if not rest:
        request_restore("靶场标签页已全部关闭")


def _open_tab(url: str, title: str, track: bool = True) -> bool:
    b = default_browser()
    exe = b["exe"]
    if not exe:
        _log("[打开] 没找到默认浏览器，改用系统关联打开（无法做标签页监控）", "warn")
        try:
            os.startfile(url)                                    # noqa: S606
        except Exception:
            return False
        return True
    if b["chromium"]:
        with _lock:
            if not _state["port"]:
                _state["port"] = _cdp_port()
                _state["chromium"] = True
            port = _state["port"]
        ok = _launch_chromium(exe, url, port)
        if not ok:
            _log("[打开] 浏览器启动失败，改用系统关联打开", "warn")
            try:
                os.startfile(url)                                # noqa: S606
            except Exception:
                return False
            return True
        _log(f"[打开] {b['name']}（DevTools {port}）已打开：{url}", "info")
    else:
        with _lock:
            _state["chromium"] = False
        try:
            subprocess.Popen([exe, url], creationflags=CREATE_NO_WINDOW)
        except Exception:
            try:
                os.startfile(url)                                # noqa: S606
            except Exception:
                return False
        _log(f"[打开] {b['name']}（该浏览器不支持标签级监控，按窗口监控）：{url}", "warn")
    if track:
        _add_target(url, title)
    return True


def _begin_session(url: str, title: str) -> None:
    if not start_guard():
        _state["guard"] = False
    _open_tab(url, title)
    _ensure_watch()


def _ensure_watch() -> None:
    with _lock:
        if _state["watch"] is None:
            t = threading.Thread(target=_watch_loop, daemon=True, name="lab-tab-watch")
            _state["watch"] = t
            t.start()


def open_lab(url: str, title: str = "") -> bool:
    """统一入口：在线靶场（国内/国外）首次调用做备份+切 DHCP+开浏览器；
    本机靶场不切 DNS，只做打开；后续调用只开新标签。"""
    if not url:
        return False
    if _is_local(_host_of(url)):
        _open_tab(url, title, track=False)      # 本机靶场：只打开，不进 DNS 守护与标签监控
        return True
    if not _state.get("guard_attempted"):
        _state["guard_attempted"] = True
        threading.Thread(target=_begin_session, args=(url, title), daemon=True,
                         name="lab-session-start").start()
    else:
        _open_tab(url, title)
        _ensure_watch()
    return True

