# -*- coding: utf-8 -*-
"""Windows 窗口原生边框 / 标题栏配色

默认系统在深色界面上会留一条亮白的 1px 上边框 + 亮色标题栏，
这里用 DWM 把这层抹成和界面同色，深浅主题切换时重新调用即可。
"""
from __future__ import annotations

import ctypes
import sys

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_USE_IMMERSIVE_DARK_MODE_OLD = 19
DWMWA_BORDER_COLOR = 34
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36


def _colorref(hex_color: str) -> int:
    """#RRGGBB -> COLORREF(0x00BBGGRR)"""
    h = (hex_color or "#000000").lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except ValueError:
        r = g = b = 0
    return r | (g << 8) | (b << 16)


def _set(hwnd: int, attr: int, value: int) -> bool:
    data = ctypes.c_int(value)
    try:
        ret = ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd, attr, ctypes.byref(data), ctypes.sizeof(data))
    except Exception:
        return False
    return ret == 0


def apply_frame(widget, dark: bool, bg: str, text: str) -> bool:
    """把窗口上边框 / 标题栏刷成界面底色；返回是否成功"""
    if sys.platform != "win32" or widget is None:
        return False
    try:
        hwnd = int(widget.winId())
    except Exception:
        return False
    if hwnd <= 0:
        return False

    ok = False
    for attr in (DWMWA_USE_IMMERSIVE_DARK_MODE, DWMWA_USE_IMMERSIVE_DARK_MODE_OLD):
        if _set(hwnd, attr, 1 if dark else 0):
            ok = True
    col = _colorref(bg)
    # 边框色 = 标题栏色 = 界面底色：上边那条亮线就看不见了
    for attr in (DWMWA_BORDER_COLOR, DWMWA_CAPTION_COLOR):
        if _set(hwnd, attr, col):
            ok = True
    if _set(hwnd, DWMWA_TEXT_COLOR, _colorref(text)):
        ok = True
    return ok
