"""按需提权：程序本体按普通用户跑，只有真需要管理员的那一步才弹一次 UAC。

之前的做法是整个程序在启动时自我提权（exe 清单里也是 requireAdministrator），
结果是每开一次软件就弹一次 UAC；其实界面上的代理读写（HKCU 注册表）不需要管理员，
只有 `netsh winhttp` 这类机器级设置才要。这里提供一个“只为单条命令提权”的入口。
"""
from __future__ import annotations

import ctypes
import os
import subprocess
from ctypes import wintypes

_NO_WINDOW = 0x08000000
_SEE_MASK_NOCLOSEPROCESS = 0x00000040


def is_admin() -> bool:
    """当前进程是否已经有管理员权限"""
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


class _ShellExecuteInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("fMask", ctypes.c_ulong),
        ("hwnd", wintypes.HWND),
        ("lpVerb", wintypes.LPCWSTR),
        ("lpFile", wintypes.LPCWSTR),
        ("lpParameters", wintypes.LPCWSTR),
        ("lpDirectory", wintypes.LPCWSTR),
        ("nShow", ctypes.c_int),
        ("hInstApp", wintypes.HINSTANCE),
        ("lpIDList", ctypes.c_void_p),
        ("lpClass", wintypes.LPCWSTR),
        ("hkeyClass", wintypes.HKEY),
        ("dwHotKey", wintypes.DWORD),
        ("hIcon", wintypes.HANDLE),
        ("hProcess", wintypes.HANDLE),
    ]


def run_elevated(cmdline: str, wait: bool = True, timeout_ms: int = 30000) -> bool:
    """用管理员身份单独跑一条命令（cmd /c），成功返回 True。

    - 已经是管理员：直接跑，不弹 UAC
    - 不是管理员：弹一次 UAC，只提权这一条命令，主程序保持普通权限
    - 用户点了“否”：返回 False，调用方照常继续（不做系统级修改）
    """
    if not cmdline:
        return False
    if is_admin():
        try:
            return subprocess.run(cmdline, shell=True, capture_output=True,
                                  timeout=timeout_ms / 1000).returncode == 0
        except Exception:
            return False

    info = _ShellExecuteInfo()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = _SEE_MASK_NOCLOSEPROCESS
    info.lpVerb = "runas"
    info.lpFile = "cmd.exe"
    info.lpParameters = f"/c {cmdline}"
    info.lpDirectory = os.environ.get("SystemRoot") or "C:\\Windows"
    info.nShow = 0                                   # SW_HIDE，别闪黑框

    try:
        ok = ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(info))
    except Exception:
        return False
    if not ok:
        return False                                  # 用户拒绝提权
    if not wait or not info.hProcess:
        return True
    try:
        ctypes.windll.kernel32.WaitForSingleObject(info.hProcess, int(timeout_ms))
        code = wintypes.DWORD()
        ctypes.windll.kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(code))
        return code.value == 0
    finally:
        try:
            ctypes.windll.kernel32.CloseHandle(info.hProcess)
        except Exception:
            pass
