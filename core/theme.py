# -*- coding: utf-8 -*-
"""外观主题：深色 / 浅色 / 跟随系统 + 自定义背景（纯色 / 渐变 / 图片），全部即时生效

原理：
1. 统一调色板（page / card / field / text / muted / border / accent …）；
2. 已有页面里大量硬编码深色色值，不去逐个改造，而是在 QWidget.setStyleSheet 上加钩子：
   每次调用都把原始 QSS 记在控件上，按当前模式重着色后再交给 Qt。切主题时遍历所有控件，
   用同一份原始 QSS 重新着色 —— 因此不需要重启；
3. 页面自己用调色板生成的 QSS 打上 /* themed */ 标记，钩子不会二次翻转；页面注册
   apply_theme() 后，切主题时会重新生成自己的样式（字号/背景跟着变）；
4. 自定义背景：background_decl() 生成声明，钩子在设置控件样式时追加到对应对象选择器末尾。
"""
from __future__ import annotations

import colorsys
import os
import re
import weakref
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

# 页头 / 页脚这种“结构条”用固定配色：不跟主题变，深色主题下也一眼能认出是同一条
CHROME_BG = "#14181F"
CHROME_LINE = "#242A37"
CHROME_TITLE = "#F5F7FA"
CHROME_SUB = "#8B93A7"
CHROME_BADGE_TEXT = "#2563EB"


def fixed_qss(qss: str) -> str:
    """固定配色控件的样式：带上 themed 标记，切主题时不会被重着色"""
    return _THEMED_MARK + (qss or "")

_mode = "dark"
_settings: dict = {}
_restylers: list = []
_orig_set_style = None
_hook_installed = False


# ---------------------------------------------------------------- 基础
def resolve_mode(theme: Optional[str]) -> str:
    t = (theme or "dark").strip().lower()
    if t in ("light", "浅色", "浅色模式"):
        return "light"
    if t in ("system", "auto", "跟随系统"):
        return _system_mode()
    return "dark"


def _system_mode() -> str:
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


def current_settings() -> dict:
    """当前生效的外观设置（主题 / 背景等），供页面自己算对比色"""
    return dict(_settings)


def set_mode(mode: str) -> None:
    global _mode
    _mode = "light" if mode == "light" else "dark"


def _invert_lightness(hex6: str) -> str:
    r = int(hex6[0:2], 16) / 255.0
    g = int(hex6[2:4], 16) / 255.0
    b = int(hex6[4:6], 16) / 255.0
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    l = 1.0 - l
    if l < 0.72 and s < 0.5:
        l = 0.72
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return "#%02X%02X%02X" % (round(r * 255), round(g * 255), round(b * 255))


def _luminance(hex6: str) -> float:
    r = int(hex6[1:3], 16) / 255.0
    g = int(hex6[3:5], 16) / 255.0
    b = int(hex6[5:7], 16) / 255.0
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def recolor(qss: Optional[str]) -> Optional[str]:
    if not qss or _mode != "light" or _THEMED_MARK in qss:
        return qss

    def repl(m: re.Match) -> str:
        key = "#" + m.group(1).upper()
        if key in _COLOR_MAP:
            return _COLOR_MAP[key]
        lum = _luminance(key)
        if lum < 0.45:
            return _invert_lightness(key[1:])
        if lum > 0.86:
            return _invert_lightness(key[1:])
        return key

    def repl3(m: re.Match) -> str:
        h3 = m.group(1).upper()
        full = "#" + "".join(ch * 2 for ch in h3)
        if full in _COLOR_MAP:
            return _COLOR_MAP[full]
        if full == "#FFFFFF":
            return LIGHT["text"]
        if full == "#000000":
            return full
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


# ---------------------------------------------------------------- 背景
def _processed_bg(img_path: str) -> str:
    """把照片压一层薄雾写进 cache，保证上面文字看得清（按图片 mtime 缓存）"""
    try:
        from pathlib import Path as _P
        from core.config import app_dir as _app_dir
        src = _P(img_path)
        cache = _P(_app_dir()) / "cache"
        cache.mkdir(parents=True, exist_ok=True)
        out = cache / f"bg_{_mode}_v2.png"
        if out.exists() and out.stat().st_mtime >= src.stat().st_mtime:
            return str(out)

        from PySide6.QtCore import Qt as _Qt
        from PySide6.QtGui import QColor as _QColor
        from PySide6.QtGui import QImage as _QImage
        from PySide6.QtGui import QPainter as _QPainter

        img = _QImage(str(src))
        if img.isNull():
            return str(src)
        img = img.scaled(1920, 1080, _Qt.KeepAspectRatioByExpanding,
                         _Qt.SmoothTransformation)
        p = _QPainter(img)
        veil = _QColor(255, 255, 255, 96) if _mode == "light" else _QColor(0, 0, 0, 104)
        p.fillRect(img.rect(), veil)
        p.end()
        img.save(str(out), "PNG")
        return str(out)
    except Exception:
        return str(img_path)


def background_decl(settings: Optional[dict] = None) -> str:
    s = settings if settings is not None else _settings
    mode = (s.get("bg_mode") or "theme").strip().lower()
    if mode in ("", "theme", "跟随主题"):
        return ""
    c = palette()
    c1 = s.get("bg_color1") or c["page"]
    c2 = s.get("bg_color2") or c["card"]
    if mode == "solid":
        return f"background-color: {c1}; background-image: none;"
    if mode == "gradient":
        return (f"background: qlineargradient(x1:0, y1:0, x2:1, y2:1, "
                f"stop:0 {c1}, stop:1 {c2}); background-image: none;")
    if mode == "image":
        img = s.get("bg_image") or ""
        if img and os.path.exists(img):
            url = _processed_bg(img).replace("\\", "/")
            return (f'background-color: {c1}; background-image: url("{url}"); '
                    "background-position: center; background-repeat: no-repeat; "
                    "background-size: cover;")
        return f"background-color: {c1}; background-image: none;"
    return ""


_BG_SELECTORS = {
    "PageSetting": "QWidget#PageSetting",
    "SettingContent": "QWidget#SettingContent",
    "PageMenu": "QWidget#PageMenu",
    "PageProxy": "QWidget#PageProxy",
    "root": "QWidget#root",
}


def _bg_rules(widget: QWidget) -> str:
    decl = background_decl()
    if not decl:
        return ""
    name = widget.objectName()
    if name == "cards":                       # 侧栏：别固定深色，让它跟页面背景走
        mode = (_settings.get("bg_mode") or "theme")
        if mode == "image":
            overlay = ("rgba(255,255,255,0.80)" if _mode == "light"
                       else "rgba(8,10,14,0.66)")
            return f"\nQFrame#cards {{ background: {overlay}; }}\n"
        if mode in ("solid", "gradient"):
            return "\nQFrame#cards { background: transparent; }\n"
        return ""

    sel = _BG_SELECTORS.get(name)
    if not sel:
        return ""
    # 整页统一上背景：同一个 QSS 里把几个页面选择器一起写，滚动区域里的内容层也能吃到
    group = ("QWidget#PageSetting, QWidget#SettingContent, QWidget#PageMenu, "
             "QWidget#PageProxy, QWidget#root")
    rules = (f"\n{sel} {{ {decl} }}\n"
             f"{group} {{ {decl} }}\n")
    if (_settings.get("bg_mode") or "") == "image":
        # 卡片半透明，照片能透出来一点，字还看得清
        card = ("rgba(255,255,255,0.86)" if _mode == "light"
                else "rgba(24,28,36,0.84)")
        chip = ("rgba(255,255,255,0.72)" if _mode == "light"
                else "rgba(21,25,34,0.72)")
        rules += (
            f"QFrame#SettingsCard {{ background: {card}; }}\n"
            f"QFrame#ProxyCard {{ background: {card}; }}\n"
            f"QPushButton#MenuButton {{ background: {card}; }}\n"
            f"QFrame#Chip {{ background: {chip}; }}\n"
        )
    return rules


# ---------------------------------------------------------------- 钩子
def install_recolor_hook() -> None:
    """接管 setStyleSheet：记录原始 QSS + 按当前模式重着色 + 追加背景规则"""
    global _orig_set_style, _hook_installed
    if _hook_installed:
        return
    _hook_installed = True
    _orig_set_style = QWidget.setStyleSheet

    def patched(self, qss):
        try:
            self._theme_src = qss
        except Exception:
            pass
        return _orig_set_style(self, (recolor(qss) or "") + _bg_rules(self))

    QWidget.setStyleSheet = patched  # type: ignore[assignment]


def register_restyler(obj) -> None:
    """页面注册 apply_theme()，切主题时会被重新调用"""
    if obj is None:
        return
    _restylers.append(weakref.ref(obj))


def refresh_all() -> None:
    """不重启刷新整个界面：所有控件按新主题重着色，页面重建自己的样式"""
    app = QApplication.instance()
    if app is None or _orig_set_style is None:
        return
    for w in app.allWidgets():
        src = getattr(w, "_theme_src", None)
        if src is None:
            continue
        try:
            _orig_set_style(w, (recolor(src) or "") + _bg_rules(w))
        except Exception:
            pass

    alive = []
    for ref in _restylers:
        obj = ref()
        if obj is None:
            continue
        alive.append(ref)
        fn = getattr(obj, "apply_theme", None)
        if callable(fn):
            try:
                fn()
            except Exception:
                pass
    _restylers[:] = alive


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
QDialog {{ background: {c['card']}; }}
QColorDialog {{ background: {c['card']}; }}
QColorDialog QLabel {{ color: {c['text']}; background: transparent; }}
QColorDialog QLineEdit, QColorDialog QSpinBox {{
    background: {c['field']}; color: {c['text']};
    border: 1px solid {c['border2']}; border-radius: 6px; padding: 3px 6px;
}}
QColorDialog QPushButton {{
    background: {c['field']}; color: {c['text']};
    border: 1px solid {c['border2']}; border-radius: 7px; padding: 4px 14px;
}}
QColorDialog QPushButton:hover {{ border-color: {c['accent2']}; }}
QColorDialog QPushButton:default {{
    background: {c['accent']}; color: {c['accent_text']}; border: none;
}}
QMenu {{ background: {c['card']}; color: {c['text']}; border: 1px solid {c['border']}; }}
"""


def apply_appearance(app: Optional[QApplication], settings: dict) -> None:
    global _settings
    if app is None:
        app = QApplication.instance()
    if app is None:
        return
    _settings = dict(settings or {})

    set_mode(resolve_mode(_settings.get("theme")))
    c = palette()

    zoom = float(_settings.get("zoom", 1.0) or 1.0)
    base_pt = int(_settings.get("font_size", 12) or 12)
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


def apply_all(settings: dict) -> None:
    """设置页调用：保存/预览时一次性把字体、主题、背景全刷新（无需重启）"""
    app = QApplication.instance()
    apply_appearance(app, settings)
    refresh_all()
