# -*- coding: utf-8 -*-
"""应用设置（比代理配置更“外壳”的一层）

统一读写 config.json 里的 settings 子键 —— 绝不覆盖 global_custom_proxy / ranges /
range_list 这些业务配置（老版设置页是整文件覆盖，会把代理设置清空）。

包含：
    读写设置、开机自启（注册表 Run 项）、目录约定、版本号、
    检查更新（对比 GitHub 最新提交）、缓存统计与清理。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

from core.config import app_dir, load_config, save_config

APP_NAME = "LabCollectionTool"
APP_TITLE = "靶场工具"
APP_VERSION = "1.2.7"
REPO = "182744746421/Lab_Collection_Tool"
REPO_URL = f"https://github.com/{REPO}"
ISSUES_URL = f"{REPO_URL}/issues"

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

DEFAULTS = {
    "auto_run": False,          # 开机自启
    "start_min": False,         # 启动时最小化
    "check_update": False,      # 启动时检查更新
    "theme": "dark",            # dark / light / system
    "zoom": 1.0,                # 1.0 / 1.25 / 1.5 / 2.0
    "font_size": 12,            # 基础字号，最终字号 = font_size * zoom
    "timeout": 8,               # 连通/代理验证超时（秒）
    "bg_mode": "theme",         # theme / solid / gradient / image
    "bg_color1": "#111419",     # 纯色 / 渐变起始 / 图片模式下的底色
    "bg_color2": "#1B2230",     # 渐变结束色
    "bg_image": "",             # 背景图片绝对路径
}


# ---------------------------------------------------------------- 路径
def paths() -> dict:
    base = Path(app_dir())
    return {
        "base": base,
        "config": Path(base) / "config.json",
        "cache": Path(base) / "cache",
        "log": Path(base) / "log",
        "data": Path(base) / "data",
    }


def ensure_dirs() -> None:
    for key in ("cache", "log", "data"):
        try:
            paths()[key].mkdir(parents=True, exist_ok=True)
        except Exception:
            pass


# ---------------------------------------------------------------- 设置读写
def get_settings() -> dict:
    cfg = load_config() or {}
    saved = cfg.get("settings") or {}
    out = dict(DEFAULTS)
    for k, v in saved.items():
        if k in DEFAULTS:
            try:
                out[k] = type(DEFAULTS[k])(v) if not isinstance(DEFAULTS[k], bool) else bool(v)
            except Exception:
                out[k] = DEFAULTS[k]
    return out


def save_settings(values: dict) -> bool:
    cfg = load_config() or {}
    merged = get_settings()
    for k, v in values.items():
        if k in DEFAULTS:
            merged[k] = v
    cfg["settings"] = merged
    return save_config(cfg)


def reset_settings() -> bool:
    return save_settings(dict(DEFAULTS))


# ---------------------------------------------------------------- 开机自启
def launch_command() -> str:
    """自启命令行：打包成 exe 就直接跑 exe，源码模式用 pythonw 跑 main.py（不弹黑框）"""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.exists(pyw):
        exe = pyw
    return f'"{exe}" "{Path(app_dir()) / "main.py"}"'


def auto_run_enabled() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, APP_NAME)
        return True
    except Exception:
        return False


def set_auto_run(enabled: bool) -> tuple[bool, str]:
    if sys.platform != "win32":
        return False, "仅支持 Windows"
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if enabled:
                winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, launch_command())
            else:
                try:
                    winreg.DeleteValue(k, APP_NAME)
                except OSError:
                    pass
        return True, "已写入开机自启" if enabled else "已取消开机自启"
    except Exception as e:
        return False, f"注册表写入失败：{e}"


# ---------------------------------------------------------------- 缓存 / 日志
def _dir_size(p: Path) -> int:
    total = 0
    try:
        for root, _dirs, files in os.walk(p):
            for f in files:
                try:
                    total += os.path.getsize(os.path.join(root, f))
                except OSError:
                    pass
    except Exception:
        pass
    return total


def human_size(n: int) -> str:
    step = 1024.0
    for unit in ("B", "KB", "MB", "GB"):
        if n < step:
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= step
    return f"{n:.1f} TB"


def cache_size() -> int:
    return _dir_size(paths()["cache"])


def log_size() -> int:
    return _dir_size(paths()["log"])


def clear_cache() -> tuple[bool, str]:
    """清空 cache 目录内容（保留目录本身）"""
    cdir = paths()["cache"]
    freed = 0
    errs = 0
    if cdir.exists():
        for item in cdir.iterdir():
            try:
                if item.is_dir():
                    freed += _dir_size(item)
                    shutil.rmtree(item, ignore_errors=True)
                else:
                    freed += item.stat().st_size
                    item.unlink()
            except Exception:
                errs += 1
    msg = f"已清理缓存 {human_size(freed)}"
    if errs:
        msg += f"，{errs} 项被占用未能删除"
    return errs == 0, msg


def clear_logs() -> tuple[bool, str]:
    ldir = paths()["log"]
    freed = 0
    errs = 0
    if ldir.exists():
        for item in ldir.iterdir():
            try:
                if item.is_dir():
                    freed += _dir_size(item)
                    shutil.rmtree(item, ignore_errors=True)
                else:
                    freed += item.stat().st_size
                    item.unlink()
            except Exception:
                errs += 1
    msg = f"已清理日志 {human_size(freed)}"
    if errs:
        msg += f"，{errs} 项正在使用"
    return errs == 0, msg


# ---------------------------------------------------------------- 检查更新
def local_commit() -> str:
    """源码模式读本地 git HEAD；打包模式返回空"""
    if getattr(sys, "frozen", False):
        return ""
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                             cwd=str(app_dir()), capture_output=True, text=True, timeout=6)
        return out.stdout.strip() if out.returncode == 0 else ""
    except Exception:
        return ""


def check_update(timeout: float = 10.0) -> dict:
    """检查更新

    这个仓库是私有的，GitHub API 匿名访问会 404，所以优先走本地 git：
        git fetch origin  ->  git rev-parse origin/master  ->  git log -1
    git 不可用时退回 GitHub API；API 走 core.certs 的证书包，绕开 hosts 劫持导致的
    「unable to get local issuer certificate」。
    """
    if not getattr(sys, "frozen", False):
        g = _git_latest(timeout)
        if g:
            return g

    import requests
    from core.certs import verify_target

    api = f"https://api.github.com/repos/{REPO}/commits?per_page=1"
    last_err = ""
    for force in (False, True):
        try:
            r = requests.get(api, timeout=timeout, verify=verify_target(force),
                             headers={"User-Agent": f"{APP_NAME}/{APP_VERSION}"})
            if r.status_code == 404:
                return {"ok": False,
                        "error": "私有仓库匿名 API 不可见；本地 git 可用时会自动改用 git（见上）"}
            if r.status_code != 200:
                return {"ok": False, "error": f"GitHub 返回 HTTP {r.status_code}"}
            data = r.json()
            if not data:
                return {"ok": False, "error": "仓库还没有提交"}
            c = data[0]
            return {
                "ok": True,
                "sha": (c.get("sha") or "")[:7],
                "date": ((c.get("commit") or {}).get("committer") or {}).get("date", ""),
                "message": ((c.get("commit") or {}).get("message") or "").splitlines()[0],
                "url": c.get("html_url", REPO_URL),
                "source": "api",
            }
        except Exception as e:
            last_err = type(e).__name__
            if last_err != "SSLError":
                break

    if last_err == "SSLError":
        try:
            from core.certs import hijack_hosts
            hosts = hijack_hosts()
        except Exception:
            hosts = []
        if hosts:
            return {"ok": False,
                    "error": "证书仍校验失败：本机 hosts 把 GitHub 指到了 127.0.0.1"
                             "（Steam++ / Watt Toolkit 的本机代理），已在 assets 里补证书包，"
                             "若仍未通过请重启软件或关掉 Steam++ 的「本地加速」"}
    return {"ok": False, "error": f"网络请求失败：{last_err}"}


def _git_latest(timeout: float) -> dict | None:
    try:
        cwd = str(app_dir())
        sub = dict(cwd=cwd, capture_output=True, text=True, timeout=timeout)
        subprocess.run(["git", "fetch", "--quiet", "origin"], **sub)
        rev = subprocess.run(["git", "rev-parse", "--short", "origin/master"], **sub)
        sha = rev.stdout.strip()
        if not sha:
            return None
        info = subprocess.run(
            ["git", "log", "-1", "--format=%cs|%s", "origin/master"], **sub)
        date, _, msg = info.stdout.strip().partition("|")
        branch_sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], **sub).stdout.strip()
        return {
            "ok": True,
            "sha": sha,
            "date": date,
            "message": msg,
            "url": REPO_URL,
            "source": "git",
            "local": branch_sha,
        }
    except Exception:
        return None


# ---------------------------------------------------------------- 重启
def restart_program() -> tuple[bool, str]:
    """重启自己：源码模式起 pythonw main.py；打包模式直接起 exe"""
    try:
        from PySide6.QtCore import QProcess
        if getattr(sys, "frozen", False):
            QProcess.startDetached(sys.executable, [], str(app_dir()))
        else:
            entry = str(Path(app_dir()) / "main.py")
            QProcess.startDetached(sys.executable, [entry], str(app_dir()))
        return True, "正在重启…"
    except Exception as e:
        return False, f"重启失败：{e}"

