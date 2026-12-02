# -*- coding: utf-8 -*-
"""本地靶场「一键配置」引擎。

每个本地靶场按三步走：
    1) 备份   —— 记录本次要改动的环境现场（端口占用、同名容器、启动前状态），写进 cache/lab_state.json
    2) 修改   —— 起容器 / 起进程（docker、php 内置服务器、自定义命令），等端口就绪后打开靶场
    3) 还原   —— 停了我们起的容器/进程，删掉本次创建的痕迹，把环境退回启动前

另外有监视：运行中每秒探一次端口，靶场被外部关掉（容器退出 / 进程被杀 / 端口没了）
会自动触发还原；工具退出时也会统一还原（含上次崩掉留下的残留）。

对外的用法：
    from core import local_lab
    m = local_lab.manager()
    m.changed.connect(fn)              # fn(key, state, message)
    m.start(key, recipe)
    m.stop(key)                        # 退出靶场 → 自动还原
    local_lab.shutdown_all()           # 程序退出时兜底
"""
from __future__ import annotations

import json
import os
import re
import zipfile
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QTimer, Signal

from core.config import app_dir

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

# ---------------------------------------------------------------- 靶场配方
# docker: 镜像 + 容器名 + 宿主机端口 + 访问地址
# php:    源码目录关键字 + 端口 + 访问地址（php -S 内置服务器）
# 已有服务：探测到 url 能打开就直接用，不动任何配置
LAB_RECIPES: dict[str, dict] = {
    "dvwa": {
        "title": "DVWA",
        "url": "http://127.0.0.1/dvwa/",
        "port": 80,
        "docker": {"image": "vulnerables/web-dvwa", "container": "lab_dvwa",
                   "ports": "80:80", "url": "http://127.0.0.1/"},
        "php": {"dirs": ("dvwa", "DVWA", "dvwa-master"), "port": 8081,
                "url": "http://127.0.0.1:8081/"},
        "tips": "DVWA 需要 PHP + MySQL。推荐 Docker：docker run -d -p 80:80 vulnerables/web-dvwa；"
                "或 phpStudy 把 DVWA 放进 WWW 目录。",
    },
    "pikachu": {
        "title": "Pikachu",
        "url": "http://127.0.0.1/pikachu/",
        "port": 80,
        "docker": {"image": "area39/pikachu", "container": "lab_pikachu",
                   "ports": "8082:80", "url": "http://127.0.0.1:8082/"},
        "php": {"dirs": ("pikachu", "Pikachu"), "port": 8082,
                "url": "http://127.0.0.1:8082/"},
        "tips": "Pikachu 需要 PHP + MySQL。一键配置会直接用 Docker 起容器（首次拉镜像慢一些）；"
                "也可以把 pikachu 目录放进 phpStudy 的 WWW。",
    },
    "sqli": {
        "title": "SQLi-Labs",
        "url": "http://127.0.0.1/sqlilabs/",
        "port": 80,
        "docker": {"image": "acgpiano/sqli-labs", "container": "lab_sqli",
                   "ports": "8083:80", "url": "http://127.0.0.1:8083/"},
        "php": {"dirs": ("sqli-labs", "sqlilabs", "sqli-labs-master"), "port": 8083,
                "url": "http://127.0.0.1:8083/"},
        "tips": "SQLi-Labs 需要 PHP + MySQL。一键配置会直接用 Docker 起容器。",
    },
    "upload": {
        "title": "Upload-Labs",
        "url": "http://127.0.0.1/upload-labs/",
        "port": 80,
        "docker": {"image": "c0ny1/upload-labs", "container": "lab_upload",
                   "ports": "8084:80", "url": "http://127.0.0.1:8084/"},
        "php": {"dirs": ("upload-labs", "upload-labs-master", "uploadlabs"), "port": 8084,
                "url": "http://127.0.0.1:8084/"},
        "tips": "Upload-Labs 需要 PHP。一键配置会直接用 Docker 起容器。",
    },
    "xss": {
        "title": "XSS-Labs",
        "url": "http://127.0.0.1/xss-labs/",
        "port": 80,
        "php": {"dirs": ("xss-labs", "xss-labs-master", "xsslabs"), "port": 8085,
                "url": "http://127.0.0.1:8085/"},
        "tips": "XSS-Labs 纯 PHP，不需要数据库。点「一键下载靶场源码」+「一键配置环境」就绪。",
    },
    "juice": {
        "title": "OWASP Juice Shop",
        "url": "http://127.0.0.1:3000/",
        "port": 3000,
        "docker": {"image": "bkimminich/juice-shop", "container": "lab_juice",
                   "ports": "3000:3000", "url": "http://127.0.0.1:3000/"},
        "tips": "Juice Shop 推荐 Docker：docker run -d -p 3000:3000 bkimminich/juice-shop；"
                "或装 Node.js 后 npm start。",
    },
}

SEARCH_ROOTS = [
    app_dir() / "labs",
    app_dir() / "local_labs",
    Path.home() / "Desktop",
    Path.home() / "Downloads",
]
for _dr in ("C", "D", "E", "F", "G"):
    for _sub in ("phpstudy_pro/WWW", "phpStudy/WWW", "phpstudy/WWW", "PhpStudy/WWW",
                 "PhpStudy/PHPTutorial/WWW", "xampp/htdocs", "wamp64/www", "wamp/www",
                 "laragon/www", "phpstudy/www"):
        SEARCH_ROOTS.append(Path(f"{_dr}/{_sub}"))

STATE_DIR = app_dir() / "cache"
STATE_FILE = STATE_DIR / "lab_state.json"

RUNTIME_DIR = app_dir() / "runtime" / "php"
LABS_DIR = app_dir() / "labs"

# ---------------------------------------------------------------- 环境安装包
# 本地靶场要跑起来，最省事的是 Docker（自带 PHP/MySQL/一切）或自带的 PHP 运行时
DOWNLOAD_DIR = Path.home() / "Downloads"

PACKAGES: dict[str, dict] = {
    "docker": {
        "label": "Docker Engine（WSL2）",
        "filename": "Docker Desktop Installer.exe",   # 仅 Desktop 兜底时用，正常路径不下载
        "url": "https://desktop.docker.com/win/stable/amd64/Docker%20Desktop%20Installer.exe",
        "urls": [
            "https://desktop.docker.com/win/stable/amd64/Docker%20Desktop%20Installer.exe",
            "https://desktop.docker.com/win/main/amd64/Docker%20Desktop%20Installer.exe",
        ],
        "page": "https://docs.docker.com/engine/install/ubuntu/",
        "size": "约 80 MB（WSL Ubuntu 里 apt 装 docker.io，不下载 600 MB 的 Desktop）",
        "note": "原生 docker-ce/docker.io 装在 WSL2 Ubuntu 里，Windows 侧不装 Desktop",
    },
    "phpstudy": {
        "label": "phpStudy 面板（小皮）",
        "filename": "phpstudy-panel-setup.exe",
        "url": "https://dl.xp.cn/client-updates/3.5.1/xp-term-win-x64-3.5.1.exe",
        "page": "https://www.xp.cn/download",
        "size": "约 100 MB，含 Apache + PHP + MySQL，图形界面建站",
    },
    "php": {
        "label": "PHP 8.4 运行时（免安装）",
        "filename": "php-runtime.zip",
        "url": "https://windows.php.net/downloads/releases/latest/php-8.4-nts-Win32-vs17-x64-latest.zip",
        "page": "https://windows.php.net/download/",
        "size": "约 30 MB，软件自己解压就能用，不用装面板",
    },
}

# 靶场源码（GitHub 仓库，走国内加速前缀依次尝试）
LAB_SOURCES: dict[str, tuple] = {
    "dvwa": ("digininja/DVWA", "dvwa"),
    "pikachu": ("zhuifengshaonianhanlu/pikachu", "pikachu"),
    "sqli": ("Audi-1/sqli-labs", "sqli-labs"),
    "upload": ("c0ny1/upload-labs", "upload-labs"),
    "xss": ("do0dl3/xss-labs", "xss-labs"),
}

_GH_PREFIXES = ("https://ghfast.top/", "https://ghproxy.net/", "")


def lab_source_urls(repo: str, branch: str = "master") -> list:
    tail = f"https://github.com/{repo}/archive/refs/heads/{branch}.zip"
    return [_GH_PREFIXES[0] + tail, _GH_PREFIXES[1] + tail,
            f"https://codeload.github.com/{repo}/zip/refs/heads/{branch}"]


def _phpstudy_client() -> str:
    """小皮/phpStudy 面板客户端装在哪（装了客户端但没装 PHP 套件时用来提示）"""
    drives = [os.environ.get("SystemDrive", "C:")[:2]] + ["D:", "E:", "F:", "G:"]
    for dr in drives:
        for sub in ("phpstudy/xp-term", "phpStudy/xp-term", "phpstudy_pro", "phpStudy",
                    "phpstudy", "PhpStudy"):
            try:
                p = Path(f"{dr}/{sub}")
                if p.exists():
                    return str(p)
            except Exception:
                continue
    return ""


def detect_env(force: bool = False, log=None) -> dict:
    """本机现成的运行环境（force=True 时重新扫描，不读缓存）

    log：可选回调，检测过程每一步都会回调一句中文说明（界面拿去当实时日志显示）。
    """
    t0 = time.time()

    def say(msg: str) -> None:
        if not log:
            return
        try:
            log(f"[{time.strftime('%H:%M:%S')}] {msg}")
        except Exception:
            pass

    say("① 检查 WSL Ubuntu 里的 Docker Engine（比赛机推荐的唯一后端）")
    dex = _docker_exe(force)
    wsl_ok = bool(wsl_exe())
    eng_ver = ""
    distro = False
    running = False
    if wsl_ok:
        eng_ver = wsl_docker_version(force)
        if eng_ver:
            say(f"　✓ WSL {WSL_DISTRO}：Docker Engine {eng_ver}（/usr/bin/docker）")
        else:
            distro = wsl_has_distro()
            say(f"　✗ WSL 在，但 {WSL_DISTRO} 里还没有原生 docker（{'发行版在' if distro else '发行版也不在'}）")
    else:
        say("　✗ 本机没装 WSL（wsl.exe 不存在）")

    say("② 查 Windows 侧的 Docker（Desktop 只是备选）")
    if dex:
        say(f"　· 找到 docker.exe：{dex}")
    else:
        say("　· 没装 Docker Desktop（不影响，装了 WSL 引擎也够）")

    say("③ 检查引擎是否在运行（docker info）")
    running = _docker_ok()
    if running:
        say("　✓ 引擎已响应，可以直接跑容器")
    elif eng_ver:
        say("　✗ WSL 里的 docker 服务没起来（点「一键配置环境」会自动启）")
    elif dex:
        say("　✗ 引擎没响应 —— Docker Desktop 装了但没启动")
    else:
        say("　✗ 没有可用引擎")

    say("④ 查找 PHP 运行时（软件自带 runtime / PATH / phpstudy·xampp·wamp·laragon）")
    pex = _php_exe(force)
    ver = ""
    if pex:
        ver = php_runs(pex)
        say(f"　{'✓ PHP ' + ver if ver else '✗ 文件在但跑不起来（php -v 失败）'}：{pex}")
    else:
        say("　✗ 没找到能跑的 php.exe")

    say(f"⑤ 检测完成，用时 {time.time() - t0:.1f}s")
    return {
        "docker": running,
        "docker_installed": bool(eng_ver) or bool(dex),
        "docker_exe": dex,
        "docker_running": running,
        "docker_backend": "wsl" if eng_ver else ("desktop" if dex else ""),
        "engine_version": eng_ver,
        "wsl": wsl_ok,
        "wsl_distro": distro,
        "desktop_exe": _docker_desktop_exe(),
        "php": bool(pex),
        "php_exe": pex,
        "php_version": ver,
        "php_bundled": bool(pex) and Path(pex).parent == RUNTIME_DIR,
        "phpstudy_client": _phpstudy_client(),
    }


_cancel_flags: dict[str, threading.Event] = {}
_NO_WINDOW = 0x08000000


def _curl_exe() -> str:
    """优先用系统自带 curl.exe 下载（比 Python 直连快得多，且能断点续传）"""
    for p in (shutil.which("curl.exe"), shutil.which("curl"),
              os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "curl.exe")):
        if p and os.path.isfile(p):
            return p
    return ""


def _probe_total(url: str) -> int:
    curl = _curl_exe()
    if not curl:
        return 0
    try:
        out = subprocess.run([curl, "-sIL", "--max-time", "8", url], capture_output=True,
                             text=True, timeout=15, creationflags=_NO_WINDOW).stdout or ""
        lens = re.findall(r"(?im)^content-length:\s*(\d+)", out)
        return int(lens[-1]) if lens else 0
    except Exception:
        return 0


def _curl_parallel(curl: str, url: str, part: Path, total: int, flag: threading.Event,
                   on_progress, n: int = 6) -> None:
    """用 curl 分段并发下载（单连接会被服务器限速，6 路能快一个数量级）"""
    seg_dir = part.parent / (part.name + ".segs")
    shutil.rmtree(seg_dir, ignore_errors=True)
    seg_dir.mkdir(parents=True, exist_ok=True)

    def size(p: Path) -> int:
        try:
            return p.stat().st_size
        except Exception:
            return 0

    if not total:
        proc = subprocess.Popen([curl, "-sL", "--fail", "-o", str(part), url],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                creationflags=_NO_WINDOW)
        try:
            while proc.poll() is None:
                if flag.is_set():
                    raise RuntimeError("已取消")
                if on_progress:
                    on_progress(size(part), 0, 0)
                time.sleep(0.4)
        finally:
            if proc.poll() is None:
                try:
                    proc.terminate()
                except Exception:
                    pass
        if proc.returncode != 0:
            raise RuntimeError("下载失败")
        return

    plan = [(total * i // n, total * (i + 1) // n - 1) for i in range(n)]
    files = [seg_dir / f"{i}.bin" for i in range(n)]
    procs: list = [None] * n
    tries = [0] * n
    try:
        while True:
            if flag.is_set():
                raise RuntimeError("已取消")
            pending = False
            for i, (s, e) in enumerate(plan):
                if size(files[i]) >= e - s + 1:
                    continue
                p = procs[i]
                if p is not None and p.poll() is None:
                    pending = True
                    continue
                if p is not None:
                    tries[i] += 1
                    if tries[i] >= 3:
                        raise RuntimeError("网络反复中断，下载失败 —— 可以点「用浏览器下载」")
                procs[i] = subprocess.Popen(
                    [curl, "-sL", "--fail", "--max-time", "90", "-r", f"{s}-{e}",
                     "-o", str(files[i]), url],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_NO_WINDOW)
                pending = True
            got = sum(size(f) for f in files)
            if on_progress:
                on_progress(min(got, total), total, int(min(got, total) * 100 / total))
            if not pending:
                break
            time.sleep(0.4)

        with open(part, "wb") as out:
            for i in range(n):
                with open(files[i], "rb") as r:
                    shutil.copyfileobj(r, out)
    finally:
        for p in procs:
            if p is not None and p.poll() is None:
                try:
                    p.terminate()
                except Exception:
                    pass
        for p in procs:
            if p is not None:
                try:
                    p.wait(timeout=3)
                except Exception:
                    try:
                        p.kill()
                    except Exception:
                        pass
        for _ in range(3):
            shutil.rmtree(seg_dir, ignore_errors=True)
            if not seg_dir.exists():
                break
            time.sleep(0.4)


def download_async(key: str, on_progress=None, on_done=None, on_note=None) -> threading.Event:
    """后台把安装包下到「下载」文件夹，返回取消开关。

    on_progress(received, total, percent)；on_done(path, error)，用户取消时 error="已取消"。
    on_note(str)：下载源的说明（试过的地址、最终用哪个），界面拿去写日志。
    """
    flag = threading.Event()
    _cancel_flags[key] = flag

    def worker() -> None:
        pkg = PACKAGES.get(key) or {}
        cands = [u for u in (pkg.get("urls") or []) if u] or ([pkg["url"]] if pkg.get("url") else [])
        url = cands[0] if cands else ""
        name = pkg.get("filename") or (key + ".exe")
        target = DOWNLOAD_DIR / name
        part = DOWNLOAD_DIR / (name + ".part")
        ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126 Safari/537.36"
        total = 0
        fails = 0

        def size(p):
            try:
                return p.stat().st_size
            except Exception:
                return 0

        try:
            DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
            curl = _curl_exe()
            if curl:
                # 多个地址时按顺序探一下谁真的能连（镜像站 / 官网 CDN 自动选择）
                if len(cands) > 1:
                    for u in cands:
                        if flag.is_set():
                            raise RuntimeError("已取消")
                        total = _probe_total(u)
                        if total:
                            url = u
                            if on_note:
                                try:
                                    on_note(f"下载源可用：{u.split('/')[2]}（{total / 1048576:.0f} MB）")
                                except Exception:
                                    pass
                            break
                    else:
                        if on_note:
                            try:
                                on_note("所有下载源都没响应，按第一个地址重试")
                            except Exception:
                                pass
                total = _probe_total(url)
                _curl_parallel(curl, url, part, total, flag, on_progress)
            else:
                while True:
                    if flag.is_set():
                        raise RuntimeError("已取消")
                    have = size(part)
                    if total and have >= total:
                        break
                    if fails >= 8:
                        raise RuntimeError("网络反复中断，下载失败（可点「用浏览器下载」）")
                    headers = {"User-Agent": ua}
                    if have:
                        headers["Range"] = f"bytes={have}-"
                    try:
                        req = urllib.request.Request(url, headers=headers)
                        with urllib.request.urlopen(req, timeout=20) as r:
                            if have and getattr(r, "status", 200) != 206:
                                have = 0                     # 服务器不支持续传，从头下
                            cr = r.headers.get("Content-Range") or ""
                            if have and "/" in cr:
                                total = int(cr.split("/")[-1])
                            elif not total:
                                total = have + int(r.headers.get("Content-Length") or 0)
                            mode = "ab" if have else "wb"
                            with open(part, mode) as f:
                                while True:
                                    if flag.is_set():
                                        raise RuntimeError("已取消")
                                    chunk = r.read(256 * 1024)
                                    if not chunk:
                                        break
                                    f.write(chunk)
                                    have += len(chunk)
                                    fails = 0
                                    if on_progress:
                                        try:
                                            on_progress(have, total, int(have * 100 / total) if total else 0)
                                        except Exception:
                                            pass
                    except Exception:
                        if flag.is_set():
                            raise RuntimeError("已取消")
                        fails += 1
                        time.sleep(min(3.0, 0.6 * fails))
                        continue
                    if size(part) >= (total or 1):
                        break
                    fails += 1

            if flag.is_set():
                raise RuntimeError("已取消")
            if part.exists():
                if target.exists():
                    try:
                        target.unlink()
                    except Exception:
                        pass
                part.replace(target)
            if on_done:
                on_done(str(target), "")
        except Exception as e:
            try:
                if part.exists():
                    part.unlink()
            except Exception:
                pass
            err = "已取消" if flag.is_set() else str(e)
            if err != "已取消" and pkg.get("page"):
                err += f"\n可以到官网用浏览器下：{pkg['page']}"
            if on_done:
                on_done("", err)
        finally:
            _cancel_flags.pop(key, None)

    threading.Thread(target=worker, daemon=True).start()
    return flag


# ---------------------------------------------------------------- 解压安装
def _install_zip(zpath: Path, dest: Path) -> bool:
    """把 zip 解到 dest；zip 里只有一层顶层目录时自动剥掉它"""
    try:
        with zipfile.ZipFile(zpath) as z:
            names = [n for n in z.namelist() if n]
            tops = {n.split("/")[0] for n in names if not n.startswith("__MACOSX")}
            strip = len(tops) == 1
            dest.mkdir(parents=True, exist_ok=True)
            for n in names:
                if n.startswith("__MACOSX"):
                    continue
                rel = n.split("/", 1)[1] if (strip and "/" in n) else n
                if not rel:
                    continue
                target = dest / rel
                if n.endswith("/"):
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(n) as src, open(target, "wb") as out:
                    shutil.copyfileobj(src, out)
        return True
    except Exception:
        return False


def _fetch_first(urls: list, dest_zip: Path, flag: threading.Event, on_progress=None) -> str:
    """按顺序试多个下载地址，成功返回用到的 url"""
    curl = _curl_exe()
    if not curl:
        return ""
    part = dest_zip.with_name(dest_zip.name + ".part")
    for u in urls:
        if flag.is_set():
            return ""
        total = _probe_total(u)
        try:
            _curl_parallel(curl, u, part, total, flag, on_progress)
            if part.exists() and part.stat().st_size > 4096:
                if dest_zip.exists():
                    dest_zip.unlink()
                part.replace(dest_zip)
                return u
        except Exception:
            try:
                if part.exists():
                    part.unlink()
            except Exception:
                pass
            continue
    return ""


def install_php_runtime(on_progress=None, on_done=None) -> threading.Event:
    """下载 PHP 免安装 zip 并解压到 runtime/php（不依赖任何面板）"""
    flag = threading.Event()
    _cancel_flags["php"] = flag

    def worker() -> None:
        pkg = PACKAGES["php"]
        zip_path = DOWNLOAD_DIR / pkg["filename"]
        try:
            DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
            url = _fetch_first([pkg["url"]], zip_path, flag, on_progress)
            if not url:
                raise RuntimeError("PHP 安装包没下下来（检查网络或点「重新检测」重试）")
            if flag.is_set():
                raise RuntimeError("已取消")
            if not _install_zip(zip_path, RUNTIME_DIR):
                raise RuntimeError("解压失败")
            try:
                zip_path.unlink()
            except Exception:
                pass
            _PHP_CACHE.clear()
            _PHP_RUN_CACHE.clear()
            exe = _php_exe(force=True)
            if on_done:
                if exe:
                    on_done(exe, "")
                else:
                    on_done("", "解压完成但没找到 php.exe")
        except Exception as e:
            err = "已取消" if flag.is_set() else str(e)
            if on_done:
                on_done("", err)
        finally:
            _cancel_flags.pop("php", None)

    threading.Thread(target=worker, daemon=True).start()
    return flag


def install_lab_source(key: str, on_progress=None, on_done=None) -> threading.Event:
    """下载靶场源码 zip 并解压到 labs/<slug>"""
    flag = threading.Event()
    _cancel_flags[f"src:{key}"] = flag
    repo, slug = LAB_SOURCES.get(key, ("", ""))

    def worker() -> None:
        zip_path = DOWNLOAD_DIR / f"lab-{key}.zip"
        try:
            if not repo:
                raise RuntimeError("这个靶场没有源码包")
            DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
            url = _fetch_first(lab_source_urls(repo), zip_path, flag, on_progress)
            if not url:
                raise RuntimeError("源码没下下来（GitHub 加速通道都试过了）")
            if flag.is_set():
                raise RuntimeError("已取消")
            dest = LABS_DIR / slug
            if not _install_zip(zip_path, dest):
                raise RuntimeError("解压失败")
            try:
                zip_path.unlink()
            except Exception:
                pass
            if on_done:
                on_done(str(dest), "")
        except Exception as e:
            err = "已取消" if flag.is_set() else str(e)
            if on_done:
                on_done("", err)
        finally:
            _cancel_flags.pop(f"src:{key}", None)

    threading.Thread(target=worker, daemon=True).start()
    return flag


def lab_source_ready(key: str) -> str:
    """这台机器上已经有这个靶场的源码了吗（返回目录）"""
    slug = (LAB_SOURCES.get(key) or ("", ""))[1]
    if slug and (LABS_DIR / slug).is_dir():
        return str(LABS_DIR / slug)
    if key == "xss":
        d = _find_php_dir(("xss-labs", "xss-labs-master", "xsslabs"))
        return str(d) if d else ""
    return ""
def _run(cmd, timeout: float = 20.0) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, shell=True, capture_output=True, timeout=timeout,
                           creationflags=CREATE_NO_WINDOW)
        out = (p.stdout or b"") + (p.stderr or b"")
        try:
            text = out.decode("utf-8", "ignore")
        except Exception:
            text = str(out)
        return p.returncode, text.strip()
    except Exception as e:
        return 999, str(e)


def _popen(cmd: str, cwd: Optional[str] = None) -> Optional[subprocess.Popen]:
    try:
        return subprocess.Popen(cmd, shell=True, cwd=cwd,
                                creationflags=CREATE_NO_WINDOW,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                stdin=subprocess.DEVNULL)
    except Exception:
        return None


def _probe(url: str, timeout: float = 2.0) -> bool:
    if not url:
        return False
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return int(getattr(r, "status", 200)) < 500
    except Exception:
        return False


def _port_open(port: int, timeout: float = 0.6) -> bool:
    if not port:
        return False
    try:
        with socket.create_connection(("127.0.0.1", int(port)), timeout=timeout):
            return True
    except Exception:
        return False


def _port_owner(port: int) -> str:
    """看看端口现在归谁（还原时的取证用，不动它）"""
    if not port:
        return ""
    code, out = _run(f'netstat -ano | findstr LISTENING | findstr :{port}', timeout=8)
    first = next((ln for ln in out.splitlines() if f":{port}" in ln), "")
    return first.strip()


def _kill_tree(pid: int) -> None:
    if not pid:
        return
    _run(f"taskkill /PID {int(pid)} /T /F", timeout=12)


def _docker_ok() -> bool:
    argv = docker_argv()
    if not argv:
        return False
    try:
        p = subprocess.run(argv + ["info"], capture_output=True, timeout=25,
                           creationflags=_NO_WINDOW)
        return p.returncode == 0
    except Exception:
        return False


def ensure_docker(notify=None, timeout: float = 180.0) -> bool:
    """Docker 引擎没跑就把它拉起来（WSL 引擎 / Desktop 两条路）"""
    if _docker_ok():
        return True
    if use_wsl_docker():
        if notify:
            notify(f"正在启动 WSL {WSL_DISTRO} 里的 Docker 服务…")
        wsl_run(["bash", "-lc", "systemctl start docker 2>/dev/null || service docker start"], 90)
        end = time.time() + timeout
        while time.time() < end:
            if _docker_ok():
                return True
            time.sleep(6)
        return _docker_ok()
    exe = _docker_desktop_exe()
    if not exe:
        return False
    if notify:
        notify("正在启动 Docker Desktop…（第一次启动要 1~2 分钟，请稍等）")
    try:
        os.startfile(exe)
    except Exception:
        try:
            subprocess.Popen([exe], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=CREATE_NO_WINDOW)
        except Exception:
            return False
    end = time.time() + timeout
    while time.time() < end:
        if _docker_ok():
            return True
        time.sleep(6)
    return _docker_ok()


# 国内可信 Docker 镜像站（按可信度与服务稳定性排序，均已实测可拉取官方镜像）
#   DaoCloud 是 Docker 官方合作伙伴；1Panel 是国内开源面板官方源；1ms.run 为社区加速源
_DOCKER_MIRRORS = ("docker.m.daocloud.io", "docker.1panel.live", "docker.1ms.run")
_DOCKER_MIRROR_NAMES = {
    "docker.m.daocloud.io": "DaoCloud 道客（Docker 官方合作伙伴）",
    "docker.1panel.live": "1Panel 官方镜像加速",
    "docker.1ms.run": "1ms.run 社区镜像加速",
}


def docker_mirror_label(host: str) -> str:
    """镜像站的中文说明，给界面写日志用"""
    h = (host or "").split("/")[0]
    return _DOCKER_MIRROR_NAMES.get(h, h)


def _image_candidates(image: str) -> list:
    if not image:
        return []
    # 国内可信镜像站优先（docker.io 直连基本拉不动），最后再试官方名
    return [f"{m}/{image}" for m in _DOCKER_MIRRORS] + [image]


def _docker_pull(image: str, notify=None, timeout: float = 1200.0) -> bool:
    """docker pull，把进度行回抛给界面（不然拉镜像时界面一片空白）"""
    argv = docker_argv()
    if not argv:
        return False
    try:
        proc = subprocess.Popen(argv + ["pull", image], stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, bufsize=1,
                                creationflags=CREATE_NO_WINDOW)
    except Exception:
        return False
    last = {"line": "", "t": 0.0}

    def reader() -> None:
        try:
            for line in proc.stdout:
                s = (line or "").strip()
                if not s:
                    continue
                last["line"] = s
                if notify and time.time() - last["t"] > 1.0:
                    last["t"] = time.time()
                    try:
                        notify(s[:120])
                    except Exception:
                        pass
        except Exception:
            pass

    threading.Thread(target=reader, daemon=True).start()
    end = time.time() + timeout
    while proc.poll() is None:
        if time.time() > end:
            try:
                proc.terminate()
            except Exception:
                pass
            break
        time.sleep(0.8)
    try:
        proc.wait(timeout=5)
    except Exception:
        pass
    return proc.returncode == 0


_DOCKER_CACHE: list = []


def _docker_exe(force: bool = False) -> str:
    """docker 命令：PATH 里没有就去 Docker Desktop 的常见安装目录找"""
    if _DOCKER_CACHE and not force:
        return _DOCKER_CACHE[0]
    _DOCKER_CACHE.clear()
    exe = shutil.which("docker.exe") or shutil.which("docker") or ""
    if not exe:
        local = os.environ.get("LOCALAPPDATA") or ""
        pf = os.environ.get("PROGRAMFILES") or r"C:\Program Files"
        cands = []
        if local:
            cands.append(Path(local) / "Programs" / "DockerDesktop" / "resources" / "bin" / "docker.exe")
            cands.append(Path(local) / "Programs" / "Docker" / "resources" / "bin" / "docker.exe")
        cands.append(Path(pf) / "Docker" / "Docker" / "resources" / "bin" / "docker.exe")
        for drive in ("C", "D", "E", "F", "G"):
            cands.append(Path(f"{drive}:/Program Files/Docker/Docker/resources/bin/docker.exe"))
        for p in cands:
            try:
                if p.is_file():
                    exe = str(p)
                    break
            except Exception:
                continue
    _DOCKER_CACHE.append(exe)
    if exe:
        # 把 docker 所在目录（同时放着 docker-credential-desktop.exe）放进 PATH，
        # 否则 docker 会报 "error getting credentials"
        _dir = os.path.dirname(exe)
        if _dir and _dir not in os.environ.get("PATH", "").split(os.pathsep):
            os.environ["PATH"] = _dir + os.pathsep + os.environ.get("PATH", "")
    return exe


def _docker_desktop_exe() -> str:
    """Docker Desktop 主程序（用来把引擎拉起来）"""
    local = os.environ.get("LOCALAPPDATA") or ""
    pf = os.environ.get("PROGRAMFILES") or r"C:\Program Files"
    cands = []
    if local:
        cands.append(Path(local) / "Programs" / "DockerDesktop" / "Docker Desktop.exe")
    cands.append(Path(pf) / "Docker" / "Docker" / "Docker Desktop.exe")
    for p in cands:
        try:
            if p.is_file():
                return str(p)
        except Exception:
            continue
    return ""


# ---------------------------------------------------------------- WSL2 里的原生 Docker Engine
# 比赛机推荐：Windows 只装 WSL2 + Ubuntu，Docker Engine（docker.io / docker-ce）装在 Ubuntu 里，
# 不装 Docker Desktop（省内存、无 GUI），本软件通过 `wsl -d Ubuntu -u root -- /usr/bin/docker` 调它。
WSL_DISTRO = "Ubuntu"
_ENGINE_MIRRORS = '{"registry-mirrors":["https://docker.m.daocloud.io","https://docker.1panel.live","https://docker.1ms.run"]}'
_WSL_CACHE: dict[str, object] = {}

ENGINE_INSTALL_SCRIPT = r"""set -u
export DEBIAN_FRONTEND=noninteractive
echo "STEP 1/5 更新软件源"
apt-get update -qq || echo "WARN apt update 有失败项，继续装"
echo "STEP 2/5 安装 Docker Engine（docker.io，约 80 MB）"
apt-get install -y --no-install-recommends docker.io || { echo "ERR apt 装 docker.io 失败"; exit 12; }
echo "STEP 3/5 写入国内镜像加速"
mkdir -p /etc/docker
printf '%s\n' '""" + _ENGINE_MIRRORS + """' > /etc/docker/daemon.json
echo "STEP 4/5 启动 Docker 服务并设为开机自启"
systemctl enable --now docker >/dev/null 2>&1 || service docker start >/dev/null 2>&1 || true
echo "STEP 5/5 把默认用户加进 docker 组（免 sudo）"
U=$(getent passwd 1000 | cut -d: -f1); [ -n "${U:-}" ] && usermod -aG docker "$U" >/dev/null 2>&1 || true
echo "VERIFY 版本："
/usr/bin/docker --version || { echo "ERR /usr/bin/docker 不存在"; exit 13; }
/usr/bin/docker info --format "VERIFY 引擎服务端 {{.ServerVersion}}" || { echo "ERR Docker 引擎没起来"; exit 14; }
echo "DONE"
"""


def wsl_exe() -> str:
    """wsl.exe 的路径"""
    for p in (shutil.which("wsl.exe"),
              os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "wsl.exe")):
        if p and os.path.isfile(p):
            return p
    return ""


def wsl_run(args, timeout: float = 60.0) -> tuple[int, str]:
    """在 WSL 的 Ubuntu 里以 root 跑一条 Linux 命令，返回 (returncode, 输出)"""
    w = wsl_exe()
    if not w:
        return 1, "没有找到 wsl.exe（本机没装 WSL）"
    try:
        p = subprocess.run([w, "-d", WSL_DISTRO, "-u", "root", "--", *args],
                           capture_output=True, timeout=timeout, creationflags=_NO_WINDOW)
        out = ((p.stdout or b"") + (p.stderr or b"")).decode("utf-8", "ignore")
        return p.returncode, out
    except Exception as e:
        return 1, str(e)


def wsl_has_distro() -> bool:
    """WSL 里有没有 Ubuntu（wsl -l 的输出是 UTF-16，不能直接信解码）"""
    w = wsl_exe()
    if not w:
        return False
    try:
        p = subprocess.run([w, "-l", "-q"], capture_output=True, timeout=20,
                           creationflags=_NO_WINDOW)
        raw = (p.stdout or b"")
        txt = raw.decode("utf-16-le", "ignore") + raw.decode("utf-8", "ignore")
        return WSL_DISTRO.lower() in txt.lower()
    except Exception:
        return False


def wsl_docker_version(force: bool = False) -> str:
    """WSL Ubuntu 里原生 docker 的版本号（如 29.1.3）；没装/跑不起来返回 "" """
    if not force and "engine_ver" in _WSL_CACHE:
        return str(_WSL_CACHE.get("engine_ver") or "")
    ver = ""
    code, out = wsl_run(["/usr/bin/docker", "--version"], timeout=25)
    if code == 0:
        m = re.search(r"Docker version ([0-9]+\.[0-9]+\.[0-9]+)", out)
        if m:
            ver = m.group(1)
    _WSL_CACHE["engine_ver"] = ver
    return ver


def use_wsl_docker() -> bool:
    """优先用 WSL 里的原生引擎（装了就用它，比赛机不装 Docker Desktop）"""
    return bool(wsl_docker_version())


def docker_argv(force: bool = False) -> list:
    """dockerd 的调用前缀：WSL 引擎 -> [wsl.exe,-d,Ubuntu,-u,root,--,/usr/bin/docker]"""
    if use_wsl_docker():
        return [wsl_exe() or "wsl.exe", "-d", WSL_DISTRO, "-u", "root", "--", "/usr/bin/docker"]
    exe = _docker_exe(force)
    return [exe] if exe else []


def install_docker_engine(log=None, cancel=None, timeout: float = 1800.0) -> tuple[bool, str]:
    """在 WSL Ubuntu 里装原生 Docker Engine（不下载 600 MB 的 Docker Desktop）

    log(str)：一行一行的安装日志；cancel：threading.Event，置位即中断。
    """
    w = wsl_exe()
    if not w:
        return False, ("本机没装 WSL。先用管理员 PowerShell 执行 `wsl --install -d Ubuntu`，"
                       "重启后回来再点这个按钮。")
    if not wsl_has_distro():
        return False, (f"WSL 里没有 {WSL_DISTRO} 发行版。先执行 `wsl --install -d {WSL_DISTRO}`，"
                       "装好再点这个按钮。")

    def say(s: str) -> None:
        if log:
            try:
                log(s)
            except Exception:
                pass

    try:
        proc = subprocess.Popen([w, "-d", WSL_DISTRO, "-u", "root", "--",
                                 "bash", "-lc", ENGINE_INSTALL_SCRIPT],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, bufsize=1, creationflags=_NO_WINDOW)
    except Exception as e:
        return False, f"启动 WSL 安装进程失败：{e}"

    tail: list = []
    end = time.time() + timeout
    ok = False
    try:
        for line in proc.stdout:
            line = (line or "").strip()
            if not line:
                continue
            tail.append(line)
            tail = tail[-40:]
            say(line)
            if cancel is not None and cancel.is_set():
                try:
                    proc.kill()
                except Exception:
                    pass
                return False, "已取消"
            if time.time() > end:
                try:
                    proc.kill()
                except Exception:
                    pass
                return False, "安装超时（网络太慢？可以在 WSL 里手动执行 apt 安装）"
        proc.wait(timeout=30)
        ok = proc.returncode == 0 and "DONE" in tail[-3:]
    except Exception as e:
        return False, f"安装过程出错：{e}"
    finally:
        _WSL_CACHE.pop("engine_ver", None)

    if not ok:
        return False, ("安装没跑完，最后几行：\n" + "\n".join(tail[-6:]))
    ver = wsl_docker_version(force=True)
    if not ver:
        return False, "装完但 docker --version 还是拿不到版本，检查 WSL 里 /usr/bin/docker 是否存在。"
    return True, f"Docker Engine {ver} 已装好（WSL2 · {WSL_DISTRO}）"


def wsl_engine_status() -> dict:
    """给界面用：WSL/引擎各自到不到位"""
    return {
        "wsl": bool(wsl_exe()),
        "distro": wsl_has_distro(),
        "engine_version": wsl_docker_version(),
        "backend": "wsl" if use_wsl_docker() else "",
    }


_PHP_CACHE: list = []
_PHP_RUN_CACHE: dict[str, str] = {}


def php_runs(exe: str) -> str:
    """真的能跑起来才算 PHP 就绪：返回版本号（如 "8.4.11"），跑不起来返回 ""
    只判“文件存在”会把残缺运行时、面板里没装好的 php.exe 也算成就绪
    """
    if not exe:
        return ""
    exe = str(exe)
    if not Path(exe).is_file():           # 文件被删/被换掉，缓存作废
        _PHP_RUN_CACHE.pop(exe, None)
        return ""
    if exe in _PHP_RUN_CACHE:
        return _PHP_RUN_CACHE[exe]
    ver = ""
    try:
        r = subprocess.run([exe, "-v"], capture_output=True, timeout=8,
                           creationflags=_NO_WINDOW)
        out = (r.stdout or b"") + (r.stderr or b"")
        txt = out.decode("utf-8", "ignore")
        if r.returncode == 0:
            m = re.search(r"PHP\s+([0-9]+\.[0-9]+\.[0-9]+)", txt)
            if m:
                ver = m.group(1)
    except Exception:
        ver = ""
    _PHP_RUN_CACHE[exe] = ver
    return ver


def _php_exe(force: bool = False) -> str:
    """php 命令：优先用软件自装的运行时，其次 PATH，最后翻各盘面板目录
    每个候选都要 `php -v` 真跑通才认，避免“没装也提示已就绪”
    """
    if _PHP_CACHE and not force:
        return _PHP_CACHE[0]
    _PHP_CACHE.clear()
    if force:
        _PHP_RUN_CACHE.clear()
    exe = ""
    try:                                  # ① 软件自己装的免安装运行时（最快最稳）
        local = RUNTIME_DIR / "php.exe"
        if local.is_file() and php_runs(str(local)):
            exe = str(local)
    except Exception:
        pass
    if not exe:
        cand = shutil.which("php.exe") or shutil.which("php") or ""
        if cand and php_runs(cand):
            exe = cand
    if not exe:
        drives = [os.environ.get("SystemDrive", "C:")[:2]]
        for d in ("D", "E", "F", "G"):
            if Path(f"{d}:/").exists():
                drives.append(f"{d}:")
        roots = []
        for dr in drives:
            for name in ("phpstudy_pro", "phpStudy", "phpstudy", "xampp", "wamp64", "wamp",
                         "laragon", "phpstudy_pro/WWW", "PhpStudy/PHPTutorial"):
                roots.append(Path(f"{dr}/{name}"))
        for root in roots:
            try:
                if not root.is_dir():
                    continue
            except Exception:
                continue
            try:
                for dirpath, dirnames, filenames in os.walk(str(root)):
                    depth = os.path.relpath(dirpath, str(root)).count(os.sep)
                    if depth > 5:
                        dirnames[:] = []
                        continue
                    dirnames[:] = [d for d in dirnames
                                   if d.lower() not in ("resources", "node_modules", "cache", "tmp", "log")]
                    if "php.exe" in [f.lower() for f in filenames]:
                        cand = os.path.join(dirpath, "php.exe")
                        if php_runs(cand):        # 面板里半装/残缺的 php.exe 不算数
                            exe = cand
                            break
            except Exception:
                pass
            if exe:
                break
    _PHP_CACHE.append(exe)
    return exe


def _dk() -> str:
    """docker 命令前缀（shell 字符串形式）：WSL 引擎优先，否则用 Windows 上的 docker.exe"""
    if use_wsl_docker():
        w = wsl_exe() or "wsl.exe"
        return f'"{w}" -d {WSL_DISTRO} -u root -- /usr/bin/docker'
    exe = _docker_exe()
    return f'"{exe}"' if exe else "docker"


def _docker_exists(name: str) -> bool:
    code, out = _run(f'{_dk()} ps -a --filter name=^/{name}$ --format "{{{{.Names}}}}"', timeout=15)
    return code == 0 and name in out


def _find_php_dir(dirs) -> Optional[Path]:
    wanted = {d.lower() for d in dirs}
    for root in SEARCH_ROOTS:
        try:
            if not root.exists():
                continue
            for child in root.iterdir():
                if child.is_dir() and child.name.lower() in wanted:
                    return child
        except Exception:
            continue
    return None


# ---------------------------------------------------------------- 状态存档
def _load_state() -> dict:
    try:
        if STATE_FILE.exists():
            return json.loads(STATE_FILE.read_text(encoding="utf-8")) or {}
    except Exception:
        pass
    return {}


def _save_state(data: dict) -> None:
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


# ---------------------------------------------------------------- 管理器
class LocalLabManager(QObject):
    """一键启动 / 监视 / 退出还原。start() 是异步的，结果通过 changed 信号回传。"""

    changed = Signal(str, str, str)     # key, state, message

    def __init__(self, parent=None):
        super().__init__(parent)
        self._sessions: dict[str, dict] = {}
        self._lock = threading.Lock()
        self._timer = QTimer(self)
        self._timer.setInterval(1500)
        self._timer.timeout.connect(self._tick)
        self.recover_stale()

    # ---- 对外查询
    def status(self, key: str) -> dict:
        with self._lock:
            return dict(self._sessions.get(key) or {"state": "idle", "message": ""})

    def is_running(self, key: str) -> bool:
        return self.status(key).get("state") in ("running", "starting")

    def url_of(self, key: str) -> str:
        return str(self.status(key).get("url") or "")

    # ---- 备份
    def _backup(self, key: str, recipe: dict, mode: str) -> dict:
        port = int(recipe.get("port") or 0)
        dk = recipe.get("docker") or {}
        name = str(dk.get("container") or "")
        info = {
            "key": key,
            "mode": mode,
            "url": recipe.get("url") or "",
            "port": port,
            "created": {"container": "", "pids": []},
            "before": {
                "port_owner": _port_owner(port),
                "container_existed": _docker_exists(name) if (name and _docker_ok()) else False,
                "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            },
        }
        state = _load_state()
        state[key] = info
        _save_state(state)
        return info

    def _patch_state(self, key: str, **kw) -> None:
        state = _load_state()
        info = state.get(key) or {}
        info.update(kw)
        state[key] = info
        _save_state(state)

    # ---- 启动（后台线程做重活）
    def start(self, key: str, recipe: dict) -> None:
        if self.is_running(key):
            return
        with self._lock:
            self._sessions[key] = {"state": "starting", "message": "正在准备…", "url": recipe.get("url", "")}
        self._timer.start()
        self.changed.emit(key, "starting", "正在准备环境…")
        threading.Thread(target=self._start_worker, args=(key, dict(recipe)), daemon=True).start()

    def _start_worker(self, key: str, recipe: dict) -> None:
        url = str(recipe.get("url") or "")
        docker = recipe.get("docker") or {}
        php = recipe.get("php") or {}
        cmd_start = recipe.get("cmd_start") or ""

        # ① 本来就能打开 → 不碰任何配置
        if url and _probe(url):
            with self._lock:
                self._sessions[key] = {"state": "running", "message": "检测到本机已有服务，直接进入", "url": url}
            self.changed.emit(key, "running", "检测到本机已有服务，直接进入")
            return

        self.changed.emit(key, "starting", "第 1/3 步：备份当前环境…")
        info = self._backup(key, recipe, "docker" if docker else ("php" if php else "cmd"))

        # ② 起环境
        if docker:
            self.changed.emit(key, "starting", "第 2/3 步：检查 Docker 引擎…")
            if not ensure_docker(lambda m: self.changed.emit(key, "starting", m)):
                if php and _php_exe() and lab_source_ready(key):
                    self.changed.emit(key, "starting", "Docker 引擎没起来，改用本机 PHP 直接启动…")
                    return self._start_php(key, recipe)
                self._restore(key, silent=True)
                if use_wsl_docker():
                    msg = ("WSL 里的 Docker Engine 装了，但服务没起来。\n\n"
                           "在 Windows 里执行一次：wsl -d Ubuntu -u root service docker start\n"
                           "再点「一键配置环境」；或者先点「一键安装 PHP 运行时」，这条路线不需要 Docker。\n\n"
                           + (recipe.get("tips") or ""))
                elif wsl_exe():
                    msg = ("WSL 里还没装 Docker Engine。\n\n"
                           "点菜单页那个「一键安装 Docker Engine（WSL2）」按钮（apt 装，约 80 MB），"
                           "装完再点「一键配置环境」；或者先装 PHP 运行时走 PHP 路线。\n\n"
                           + (recipe.get("tips") or ""))
                else:
                    msg = ("Docker 引擎没起来（本机也没有 WSL）。\n\n"
                           "开管理员 PowerShell 执行 wsl --install -d Ubuntu，重启后点「一键安装 Docker Engine」；"
                           "或者先点「一键安装 PHP 运行时」，这条路线不需要 Docker。\n\n"
                           + (recipe.get("tips") or ""))
                with self._lock:
                    self._sessions[key] = {"state": "failed", "message": msg, "url": url}
                self.changed.emit(key, "failed", msg)
                return

            name = docker.get("container")
            image = docker.get("image")
            ports = docker.get("ports") or ""
            want_url = docker.get("url") or url
            got_image = ""
            for cand in _image_candidates(image):
                host = cand.split("/")[0]
                src = (f"· {docker_mirror_label(host)}" if "." in host
                       else "· Docker 官方源（国内通常连不上）")
                self.changed.emit(key, "starting", f"正在拉镜像 {cand} {src}…（首次较慢，能看到进度就不算卡住）")
                if _docker_pull(cand, lambda m: self.changed.emit(key, "starting", m)):
                    got_image = cand
                    break
            if not got_image:
                if php and _php_exe() and lab_source_ready(key):
                    self.changed.emit(key, "starting", "镜像拉不到，改用本机 PHP 直接启动…")
                    return self._start_php(key, recipe)
                self._restore(key, silent=True)
                hint_dk = ("wsl -d Ubuntu -u root /usr/bin/docker" if use_wsl_docker() else "docker")
                msg = ("三个国内镜像站都没拉到镜像（网络抖动或镜像名不对）。\n\n"
                       f"可以手动试：{hint_dk} pull docker.1ms.run/{image}\n"
                       "镜像加速源已经写进 daemon.json（DaoCloud / 1Panel / 1ms 三个）。\n\n"
                       + (recipe.get("tips") or ""))
                with self._lock:
                    self._sessions[key] = {"state": "failed", "message": msg, "url": url}
                self.changed.emit(key, "failed", msg)
                return

            self.changed.emit(key, "starting", "第 3/3 步：启动容器…")
            if _docker_exists(name):
                _run(f"{_dk()} rm -f {name}", timeout=30)      # 上次残留，先清掉（不删镜像）
            code, out = _run(f"{_dk()} run -d --name {name} -p {ports} {got_image}", timeout=180)
            if code == 0:
                self._patch_state(key, created={"container": name, "pids": []})
                ok = self._wait_url(want_url, 180)
                if ok:
                    with self._lock:
                        self._sessions[key] = {"state": "running", "message": "容器已启动", "url": want_url}
                    self.changed.emit(key, "running", "容器已启动")
                    return
                _run(f"{_dk()} rm -f {name}", timeout=30)
                out = "容器起来了但网站没响应（端口被占用？）"
            else:
                out = out[-300:]
        elif php and _php_exe():
            if self._start_php(key, recipe):
                return
        elif cmd_start:
            self.changed.emit(key, "starting", "第 2/3 步：执行启动命令…")
            proc = _popen(cmd_start)
            if proc is not None:
                self._patch_state(key, created={"container": "", "pids": [proc.pid]})
                if (url and self._wait_url(url, 30)) or (not url):
                    with self._lock:
                        self._sessions[key] = {"state": "running", "message": "启动命令已执行",
                                               "url": url, "proc": proc}
                    self.changed.emit(key, "running", "启动命令已执行")
                    return
                _kill_tree(proc.pid)

        # ③ 起不来 → 还原已做的部分，提示自行配置
        self._restore(key, silent=True)
        tips = recipe.get("tips") or ("先点详情页上的「一键安装 PHP 运行时」和「一键下载靶场源码」，"
                                      "再点「一键配置环境」。")
        msg = "这个靶场还起不来。\n\n" + tips
        with self._lock:
            self._sessions[key] = {"state": "failed", "message": msg, "url": url}
        self.changed.emit(key, "failed", msg)

    def _start_php(self, key: str, recipe: dict) -> bool:
        """用本机（或软件自带）PHP 内置服务器起靶场；成功返回 True"""
        php = recipe.get("php") or {}
        url = str(recipe.get("url") or "")
        self.changed.emit(key, "starting", "第 3/3 步：启动 PHP 内置服务器…")
        dirs = php.get("dirs") or ()
        src = _find_php_dir(dirs)
        port = int(php.get("port") or 0)
        exe = _php_exe()
        if not src:
            msg = (f"找到 PHP 了（{Path(exe).name}），但还没下载这个靶场的源码。\n\n"
                   "点详情页上的「一键下载靶场源码」，会自动下到本软件自己的 labs 目录，"
                   "下完再点「一键配置环境」即可。\n\n"
                   + (recipe.get("tips") or ""))
            with self._lock:
                self._sessions[key] = {"state": "failed", "message": msg, "url": url}
            self.changed.emit(key, "failed", msg)
            return False
        if exe and src and port:
            proc = _popen(f'"{exe}" -S 127.0.0.1:{port} -t "{src}"')
            if proc is not None:
                self._patch_state(key, created={"container": "", "pids": [proc.pid]})
                want_url = php.get("url") or url
                if self._wait_url(want_url, 20):
                    with self._lock:
                        self._sessions[key] = {"state": "running",
                                               "message": f"PHP 内置服务器已启动（{src.name}）",
                                               "url": want_url, "proc": proc}
                    self.changed.emit(key, "running", f"PHP 内置服务器已启动（{src.name}）")
                    return True
                _kill_tree(proc.pid)
        return False

    def _wait_url(self, url: str, seconds: float) -> bool:
        end = time.time() + seconds
        while time.time() < end:
            if _probe(url, timeout=1.5):
                return True
            time.sleep(1.2)
        return bool(url) and _probe(url, timeout=2.0)

    # ---- 停 / 还原
    def stop(self, key: str) -> None:
        threading.Thread(target=self._restore, args=(key, False), daemon=True).start()

    def _restore(self, key: str, silent: bool = False) -> None:
        info = _load_state().get(key) or {}
        created = info.get("created") or {}
        name = created.get("container") or ""
        if name:
            _run(f"{_dk()} rm -f {name}", timeout=30)
        for pid in created.get("pids") or []:
            try:
                _kill_tree(int(pid))
            except Exception:
                pass
        with self._lock:
            sess = self._sessions.get(key) or {}
            proc = sess.get("proc")
        if proc is not None:
            try:
                _kill_tree(proc.pid)
            except Exception:
                pass
        state = _load_state()
        state.pop(key, None)
        _save_state(state)
        with self._lock:
            cur = self._sessions.get(key) or {}
            url = cur.get("url") or info.get("url") or ""
            self._sessions[key] = {"state": "idle", "message": "已还原到启动前状态", "url": url}
        self.changed.emit(key, "idle", "已退出靶场，环境已还原")
        if not silent and not any(v.get("state") == "running" for v in self._sessions.values()):
            self._timer.stop()

    def _tick(self) -> None:
        """监视：谁还在跑？端口没了 / 容器没了 → 自动还原"""
        with self._lock:
            keys = [k for k, v in self._sessions.items()
                    if v.get("state") in ("running", "starting")]
        if not keys:
            self._timer.stop()
            return
        for key in keys:
            s = self.status(key)
            if s.get("state") != "running":     # 还在准备中的不监视
                continue
            url = s.get("url") or ""
            info = _load_state().get(key) or {}
            if not info:            # 外部已有服务，不用管
                continue
            if url and not _probe(url, timeout=1.5):
                self.changed.emit(key, "running", "靶场已关闭，正在自动还原…")
                self._restore(key, silent=True)

    # ---- 上次异常退出的残留清理
    def recover_stale(self) -> None:
        state = _load_state()
        if not state:
            return
        for key, info in list(state.items()):
            created = (info or {}).get("created") or {}
            name = created.get("container") or ""
            if name and _docker_ok():
                _run(f"{_dk()} rm -f {name}", timeout=30)
            for pid in created.get("pids") or []:
                try:
                    _kill_tree(int(pid))
                except Exception:
                    pass
        _save_state({})

    def stop_all(self) -> None:
        keys = list(_load_state().keys())
        for key in keys:
            self._restore(key, silent=True)
        self._timer.stop()


_manager: Optional[LocalLabManager] = None


def manager() -> LocalLabManager:
    global _manager
    if _manager is None:
        _manager = LocalLabManager()
    return _manager


def shutdown_all() -> None:
    """程序退出时兜底：所有开着的本地靶场一律还原"""
    if _manager is not None:
        try:
            _manager.stop_all()
        except Exception:
            pass


def build_recipe(item: dict) -> Optional[dict]:
    """把靶场条目换成引擎能认的配方；不是本地靶场就返回 None"""
    lab = item.get("lab")
    if lab and lab in LAB_RECIPES:
        return dict(LAB_RECIPES[lab])
    start = (item.get("start_cmd") or "").strip()
    if start:
        return {
            "title": item.get("name") or "",
            "url": (item.get("url") or "").strip(),
            "port": int(item.get("port") or 0),
            "cmd_start": start,
            "cmd_stop": (item.get("stop_cmd") or "").strip(),
            "tips": "可以检查启动命令、端口是否被占用，或手动在命令行执行一次看看报错。",
        }
    return None
