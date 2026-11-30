# -*- coding: utf-8 -*-
"""外观主题：深色 / 浅色 / 跟随系统

做法：
1. 统一调色板（background / card / text / muted / border / accent …）；
2. 已有页面（侧栏、代理页、菜单页）里硬编码了大量深色色值，不去逐个改造，
   而是在 setStyleSheet 上加一层钩子：浅色模式下把深色 QSS 自动重着色成浅色版本
   （先按常用色映射表替换，表里没有的按 HSL 亮度翻转，保证对比度仍成立）；
3. 页面自己用调色板生成的 QSS 打上 /* themed */ 标记，钩子不会二次翻转。

对外接口：
    resolve_mode(theme)          -> "dark" / "light"
    palette(mode)                -> dict
    recolor(qss)                 -> str       浅色模式下重着色，深色原样返回
    apply_appearance(app, st)    -> None      设置全局字体 / 缩放 / 基础控件样式
    install_recolor_hook()       -> None      给 QWidget.setStyleSheet 挂钩子（只挂一次）
    current_mode()               -> str
"""
from __future__ import annotations

import colorsys
import re
from typing import Optional

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication, QWidget

DARK = {
    "page": "#111419",
    "card": "#181C24",
    "card2": "#151922",
    "field": "#1B202B",
    "border": "#242A37",
    "border2": "#2A3140",
    "text": "#ECEFF4",
    "text2": "#C7D1E3",
    "muted": "#8B93A7",
    "accent": "#3B5BDB",
    "accent2": "#5B7DF0",
    "accent_text": "#FFFFFF",
    "ok": "#5BD08B",
    "warn": "#E0A33E",
    "error": "#FF6B6B",
    "sidebar": "#171B23",
    "shadow": "#000000",
    "icon": "#8B93A7",
    "switch_off": "#232B3A",
}

LIGHT = {
    "page": "#F2F4F8",
    "card": "#FFFFFF",
    "card2": "#FAFBFD",
    "field": "#FFFFFF",
    "border": "#D5DCE8",
    "border2": "#C3CDDD",
    "text": "#1F2430",
    "text2": "#333B4B",
    "muted": "#5F6879",
    "accent": "#2563EB",
    "accent2": "#2563EB",
    "accent_text": "#FFFFFF",
    "ok": "#12855B",
    "warn": "#A8701A",
    "error": "#C7362F",
    "sidebar": "#E7EBF2",
    "shadow": "#94A3B8",
    "icon": "#5A6478",
    "switch_off": "#DCE4F0",
}

# 常用深色色值 -> 浅色色值（覆盖不上的再按亮度翻转）
_COLOR_MAP = {
    # 背景
    "#0F1218": LIGHT["page"], "#111419": LIGHT["page"], "#11141A": LIGHT["page"],
    "#0B0D12": "#E9EDF4", "#0C0F14": "#E9EDF4", "#10141C": LIGHT["card"],
    "#151922": LIGHT["card2"], "#171B23": LIGHT["sidebar"],
    "#181C24": LIGHT["card"], "#1B202B": LIGHT["field"], "#1B2230": "#EDF1F8",
    "#1C2130": LIGHT["card"], "#1E2433": LIGHT["card2"], "#222838": "#EDF1F7",
    "#232A38": "#E9EDF4", "#243049": "#E3EBFB", "#2C3446": "#DCE4F2",
    # 边框 / 分隔
    "#242A37": LIGHT["border"], "#2A3140": LIGHT["border2"], "#2E3647": LIGHT["border2"],
    "#2F3646": LIGHT["border2"], "#33405A": "#98AAC6", "#343B4B": LIGHT["border2"],
    "#384052": LIGHT["border2"], "#3A404C": LIGHT["border2"],
    # 文字
    "#E4E7ED": LIGHT["text"], "#ECEFF4": LIGHT["text"], "#F2F5FA": "#0F1218",
    "#F5F7FA": "#0F1218", "#DCE2EE": LIGHT["text2"], "#D8DEE8": LIGHT["text2"],
    "#C7D1E3": LIGHT["text2"], "#C7D0E0": LIGHT["text2"],
    "#B0B8CC": "#4B5566", "#9AA6BA": "#5F6879", "#8B93A7": LIGHT["muted"],
    "#8A94A6": "#5F6879", "#7C879B": "#66707F", "#7A9BFF": LIGHT["accent"],
    "#6F7A8D": "#66707F", "#6B8AFF": LIGHT["accent"], "#5A6478": "#66707F",
    "#5F6879": "#6B7385", "#525B70": "#66707F", "#888888": "#66707F",
    # 强调 / 状态
    "#3B5BDB": LIGHT["accent"], "#4567F0": LIGHT["accent"], "#5078E8": LIGHT["accent"],
    "#5B7DF0": LIGHT["accent"], "#2F4BC7": LIGHT["accent"],
    "#5BD08B": LIGHT["ok"], "#86C993": LIGHT["ok"], "#5E8F73": LIGHT["ok"],
    "#E0A33E": LIGHT["warn"], "#B58A44": LIGHT["warn"],
    "#FF6B6B": LIGHT["error"], "#8F5A54": LIGHT["error"],
}

_HEX_RE = re.compile(r"#([0-9A-Fa-f]{6})(?![0-9A-Fa-f])")
_HEX3_RE = re.compile(r"#([0-9A-Fa-f]{3})(?![0-9A-Fa-f])")
_RGBA_RE = re.compile(
    r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*(?:,\s*([0-9.]+)\s*)?\)")
_THEMED_MARK = "/* themed */"

_mode = "dark"
_hook_installed = False


# ---------------------------------------------------------------- 基础
def resolve_mode(theme: Optional[str]) -> str:
    """theme: dark / light / system"""
    t = (theme or "dark").strip().lower()
    if t in ("light", "浅色", "浅色模式"):
        return "light"
    if t in ("system", "auto", "跟随系统"):
        return _system_mode()
    return "dark"


def _system_mode() -> str:
    """读 Windows 个性化设置：AppsUseLightTheme=0 表示系统是深色"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return "light" if winreg.QueryValueEx(k, "AppsUseLightTheme")[0] else "dark"
    except Exception:
        return "dark"


def palette(mode: Optional[str] = None) -> dict:
    return dict(LIGHT if (mode or _mode) == "light" else DARK)


def current_mode() -> str:
    return _mode


def set_mode(mode: str) -> None:
    global _mode
    _mode = "light" if mode == "light" else "dark"


def _invert_lightness(hex6: str) -> str:
    r = int(hex6[0:2], 16) / 255.0
    g = int(hex6[2:4], 16) / 255.0
    b = int(hex6[4:6], 16) / 255.0
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    l = 1.0 - l
    # 暗色提到足够亮，亮色压到足够暗，避免糊成一片
    if l < 0.72 and s < 0.5:
        l = 0.72
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return "#%02X%02X%02X" % (round(r * 255), round(g * 255), round(b * 255))


def recolor(qss: Optional[str]) -> Optional[str]:
    """浅色模式下把一段深色 QSS 重着色；深色模式或已 themed 的串原样返回"""
    if not qss or _mode != "light" or _THEMED_MARK in qss:
        return qss

    def repl(m: re.Match) -> str:
        hex6 = m.group(1).upper()
        key = "#" + hex6
        if key in _COLOR_MAP:
            return _COLOR_MAP[key]
        lum = _luminance(key)
        if lum < 0.45:                       # 深底 / 深边框 -> 变浅
            return _invert_lightness(hex6)
        if lum > 0.86:                       # 近白文字 -> 变深
            return _invert_lightness(hex6)
        return key

    def repl3(m: re.Match) -> str:
        h3 = m.group(1).upper()
        full = "#" + "".join(ch * 2 for ch in h3)
        if full in _COLOR_MAP:
            return _COLOR_MAP[full]
        if full == "#FFFFFF":
            return LIGHT["text"]        # 纯白多用于文字/高亮，浅色下必须压深
        if full == "#000000":
            return full                 # 纯黑多用于浅色色块上的字，保持不动
        if _luminance(full) < 0.45:
            return _invert_lightness(full[1:])
        return full

    def repl_rgba(m: re.Match) -> str:
        r, g, b = (int(m.group(i)) for i in (1, 2, 3))
        alpha = m.group(4)
        hex6 = "#%02X%02X%02X" % (r, g, b)
        if hex6 in _COLOR_MAP:
            new = _COLOR_MAP[hex6]
        elif _luminance(hex6) < 0.45:
            new = _invert_lightness(hex6[1:])
        elif _luminance(hex6) > 0.86:
            new = LIGHT["text"]
        else:
            new = hex6
        nr, ng, nb = int(new[1:3], 16), int(new[3:5], 16), int(new[5:7], 16)
        return f"rgba({nr}, {ng}, {nb}, {alpha})" if alpha else f"rgb({nr}, {ng}, {nb})"

    out = _RGBA_RE.sub(repl_rgba, qss)
    out = _HEX_RE.sub(repl, out)
    return _HEX3_RE.sub(repl3, out)


def _luminance(hex6: str) -> float:
    r = int(hex6[1:3], 16) / 255.0
    g = int(hex6[3:5], 16) / 255.0
    b = int(hex6[5:7], 16) / 255.0
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


# ---------------------------------------------------------------- 全局样式
def base_qss(mode: Optional[str] = None) -> str:
    c = palette(mode)
    return _THEMED_MARK + f"""
QToolTip {{
    background: {c['card']}; color: {c['text']};
    border: 1px solid {c['border']}; padding: 4px 8px;
}}
QScrollBar:vertical {{ width: 9px; background: transparent; margin: 0; }}
QScrollBar::handle:vertical {{
    background: {c['border2']}; border-radius: 4px; min-height: 28px;
}}
QScrollBar::handle:vertical:hover {{ background: {c['accent2']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ height: 9px; background: transparent; margin: 0; }}
QScrollBar::handle:horizontal {{
    background: {c['border2']}; border-radius: 4px; min-width: 28px;
}}
QMessageBox {{ background: {c['card']}; }}
QMessageBox QLabel {{ color: {c['text']}; }}
QMenu {{ background: {c['card']}; color: {c['text']}; border: 1px solid {c['border']}; }}
"""


def apply_appearance(app: Optional[QApplication], settings: dict) -> None:
    """按 settings（theme / zoom / font_size）设置全局字体、调色板、基础样式"""
    if app is None:
        app = QApplication.instance()
    if app is None:
        return

    set_mode(resolve_mode(settings.get("theme")))
    c = palette()

    zoom = float(settings.get("zoom", 1.0) or 1.0)
    base_pt = int(settings.get("font_size", 12) or 12)
    pt = max(9, round(base_pt * zoom))
    font = QFont("Microsoft YaHei UI", pt)
    font.setStyleStrategy(QFont.PreferAntialias)
    app.setFont(font)

    pal = QPalette()
    pal.setColor(QPalette.Window, QColor(c["page"]))
    pal.setColor(QPalette.WindowText, QColor(c["text"]))
    pal.setColor(QPalette.Base, QColor(c["field"]))
    pal.setColor(QPalette.AlternateBase, QColor(c["card2"]))
    pal.setColor(QPalette.Text, QColor(c["text"]))
    pal.setColor(QPalette.Button, QColor(c["card"]))
    pal.setColor(QPalette.ButtonText, QColor(c["text"]))
    pal.setColor(QPalette.ToolTipBase, QColor(c["card"]))
    pal.setColor(QPalette.ToolTipText, QColor(c["text"]))
    pal.setColor(QPalette.Highlight, QColor(c["accent"]))
    pal.setColor(QPalette.HighlightedText, QColor(c["accent_text"]))
    app.setStyle("Fusion")
    app.setPalette(pal)
    app.setStyleSheet(base_qss())


def install_recolor_hook() -> None:
    """给 QWidget.setStyleSheet 装重着色钩子（只装一次）"""
    global _hook_installed
    if _hook_installed:
        return
    _hook_installed = True
    original = QWidget.setStyleSheet

    def patched(self, qss):
        return original(self, recolor(qss))

    QWidget.setStyleSheet = patched  # type: ignore[assignment]
