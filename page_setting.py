# -*- coding: utf-8 -*-
"""设置中心

真正落地的设置项（每一项都对应实际行为，不做“假按钮”）：

通用
    开机自启动    -> HKCU\\...\\Run 写入/删除（源码模式用 pythonw，打包模式用 exe）
    启动时最小化  -> 主窗口启动时读设置，直接最小化
    启动时检查更新 -> 主窗口启动后静默请求 GitHub 最新提交
    验证超时      -> 代理页连通验证 / 靶场探测的秒数
外观
    主题          -> core.theme 全局调色板（深色 / 浅色 / 跟随系统），改完重启生效
    界面缩放      -> 字号整体倍率（100/125/150/200%）
    字号          -> 基准字号
配置与数据
    配置文件路径 / 打开目录 / 导出 / 导入 / 清缓存 / 清日志 / 打开日志与数据目录
关于与操作
    版本与依赖信息、仓库链接、检查更新（真实请求 GitHub API）、反馈（GitHub Issues）、
    使用指南（打开本地网页）、重启程序
"""
from __future__ import annotations

import os
import sys

from PySide6.QtCore import QThread, Signal, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QColorDialog, QComboBox, QFileDialog, QFrame, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPushButton, QScrollArea, QSlider,
    QVBoxLayout, QWidget,
)

from core import settings as S
from core import theme as T
from core.widgets import ToggleSwitch
from core.config import load_config, save_config
from core.logbus import log

ZOOM_LABELS = ["100%", "125%", "150%", "200%"]
ZOOM_VALUES = [1.0, 1.25, 1.5, 2.0]
THEME_LABELS = ["深色模式", "浅色模式", "跟随系统"]
THEME_VALUES = ["dark", "light", "system"]
TIMEOUT_VALUES = [3, 5, 8, 10, 15, 20, 30]
BG_MODES = [("跟随主题", "theme"), ("纯色", "solid"), ("渐变", "gradient"), ("图片", "image")]


def _luma(hex_color: str) -> float:
    """#RRGGBB 的相对亮度，用来决定页头该用浅字还是深字"""
    h = (hex_color or "").lstrip("#")
    if len(h) != 6:
        return 0.0
    try:
        r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return 0.0
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


class _UpdateThread(QThread):
    done = Signal(dict)

    def run(self) -> None:
        self.done.emit(S.check_update())


class PageSetting(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("PageSetting")
        self._dirty = False
        self._loading = False
        self._bg = {"color1": "#111419", "color2": "#1B2230", "image": ""}
        S.ensure_dirs()

        self._build_ui()
        self.load_from_config()
        self._refresh_cache_info()
        T.register_restyler(self)

    def apply_theme(self) -> None:
        """切主题 / 换背景时由 core.theme 回调，重建本页样式"""
        self._apply_style()

    # ================================================================ 构建 UI
    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ---------- 顶部标题栏（和菜单页同一套边框） ----------
        nav = QFrame()
        nav.setObjectName("NavBar")
        nav.setFixedHeight(64)
        head = QHBoxLayout(nav)
        head.setContentsMargins(22, 0, 22, 0)
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("设置中心")
        title.setObjectName("SettingTitle")
        sub = QLabel("外观、启动行为、配置与数据维护 —— 改完点右下角「保存设置」生效")
        sub.setObjectName("SettingSub")
        title_box.addWidget(title)
        title_box.addWidget(sub)
        head.addLayout(title_box)
        head.addStretch()
        badge = QLabel(f"v{S.APP_VERSION}")
        badge.setObjectName("Badge")
        head.addWidget(badge, 0, Qt.AlignVCenter)
        outer.addWidget(nav)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QScrollArea.NoFrame)
        # 让滚动区域自身不铺底色，自定义背景图才能透上来
        scroll.viewport().setAutoFillBackground(False)
        self._scroll = scroll

        content = QWidget()
        content.setObjectName("SettingContent")
        content.setAutoFillBackground(False)
        body = QVBoxLayout(content)
        body.setContentsMargins(22, 16, 22, 16)
        body.setSpacing(14)

        # ---------- 主体：左 3 / 右 2 ----------
        cols = QHBoxLayout()
        cols.setSpacing(14)
        left = QVBoxLayout()
        left.setSpacing(14)
        right = QVBoxLayout()
        right.setSpacing(14)

        left.addWidget(self._group_general())
        left.addWidget(self._group_appearance())
        right.addWidget(self._group_config())
        right.addWidget(self._group_about())
        right.addStretch()

        cols.addLayout(left, 3)
        cols.addLayout(right, 2)
        body.addLayout(cols)
        body.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll, 1)

        # ---------- 底部操作栏（固定在下方，不随滚动） ----------
        footer = QWidget()
        footer.setObjectName("FooterBar")
        self.widget_footer = footer
        fbar = QHBoxLayout(footer)
        fbar.setContentsMargins(22, 10, 22, 12)
        self.lab_state = QLabel("没有未保存的修改")
        self.lab_state.setObjectName("FooterState")
        fbar.addWidget(self.lab_state)
        fbar.addStretch()

        self.btn_reset = QPushButton("恢复默认")
        self.btn_reset.setObjectName("Ghost")
        self.btn_reset.clicked.connect(self.on_reset)
        self.btn_save = QPushButton("保存设置")
        self.btn_save.setObjectName("Primary")
        self.btn_save.clicked.connect(self.on_save)
        fbar.addWidget(self.btn_reset)
        fbar.addWidget(self.btn_save)
        outer.addWidget(footer)

        self._apply_style()

    # ---------------------------------------------------------------- 卡片
    def _style_chrome(self) -> None:
        """页头 + 页脚固定深色（不随主题变），按第一张图的标准来"""
        nav = self.findChild(QFrame, "NavBar")
        if nav is not None:
            nav.setStyleSheet(T.fixed_qss(f"""
QFrame#NavBar {{ background: {T.CHROME_BG}; border-bottom: 1px solid {T.CHROME_LINE}; }}
QLabel#SettingTitle {{ color: {T.CHROME_TITLE}; font-weight: 800; }}
QLabel#SettingSub {{ color: {T.CHROME_SUB}; }}
QLabel#Badge {{
    color: {T.CHROME_BADGE_TEXT}; background: #FFFFFF;
    border: none; border-radius: 8px;
    padding: 3px 10px; font-weight: 600;
}}
"""))
        footer = self.widget_footer
        if footer is not None:
            footer.setStyleSheet(T.fixed_qss(f"""
QWidget#FooterBar {{ background: {T.CHROME_BG}; border-top: 1px solid {T.CHROME_LINE}; }}
QLabel#FooterState {{ color: {T.CHROME_SUB}; }}
QPushButton {{
    background: #232A38; color: #DCE2EE;
    border: 1px solid #2E3647; border-radius: 8px;
    padding: 7px 14px;
}}
QPushButton:hover {{ border-color: #5B7DF0; color: #FFFFFF; }}
QPushButton#Ghost {{ background: transparent; color: #C7D1E3; }}
QPushButton#Primary {{
    background: #3B5BDB; color: #FFFFFF; border: none; font-weight: 700;
}}
QPushButton#Primary:hover {{ background: #5B7DF0; }}
"""))
    def _card(self, title: str):
        """白底圆角卡片，标题放进卡片内部（不再像 QGroupBox 那样压在边框上）"""
        card = QFrame()
        card.setObjectName("SettingsCard")
        outer_v = QVBoxLayout(card)
        outer_v.setContentsMargins(18, 14, 18, 16)
        outer_v.setSpacing(12)

        lab = QLabel(title)
        lab.setObjectName("CardTitle")
        outer_v.addWidget(lab)

        v = QVBoxLayout()
        v.setSpacing(10)
        outer_v.addLayout(v)
        return card, v

    # ---------------------------------------------------------------- 通用
    def _group_general(self):
        g, v = self._card("通用")

        self.chk_auto_run, row = self._switch_row(
            "开机自动启动",
            "登录 Windows 后自动拉起本工具；源码模式用 pythonw，不弹黑框")
        v.addLayout(row)

        self.chk_start_min, row = self._switch_row(
            "启动时最小化", "启动后只留任务栏图标，不挡桌面")
        v.addLayout(row)

        self.chk_check_update, row = self._switch_row(
            "启动时检查更新", "后台静默请求 GitHub，发现新提交只在日志里提示")
        v.addLayout(row)

        trow = QHBoxLayout()
        tlab = QVBoxLayout()
        tlab.setSpacing(1)
        t1 = QLabel("验证超时")
        t1.setObjectName("RowTitle")
        t2 = QLabel("代理「开始验证」和靶场探测等待的秒数，网络慢就调大")
        t2.setObjectName("RowDesc")
        tlab.addWidget(t1)
        tlab.addWidget(t2)
        trow.addLayout(tlab, 1)
        self.combo_timeout = QComboBox()
        for sec in TIMEOUT_VALUES:
            self.combo_timeout.addItem(f"{sec} 秒", sec)
        self.combo_timeout.setFixedWidth(120)
        self.combo_timeout.currentIndexChanged.connect(self._mark_dirty)
        trow.addWidget(self.combo_timeout, 0, Qt.AlignVCenter)
        v.addLayout(trow)

        return g

    # ---------------------------------------------------------------- 外观
    def _group_appearance(self):
        g, v = self._card("外观")

        self.combo_theme = QComboBox()
        self.combo_theme.addItems(THEME_LABELS)
        self.combo_theme.currentIndexChanged.connect(self._on_theme_changed)
        v.addLayout(self._field_row("主题", "深色 / 浅色 / 跟随系统，点一下立即全界面换色", self.combo_theme))

        self.combo_zoom = QComboBox()
        self.combo_zoom.addItems(ZOOM_LABELS)
        self.combo_zoom.setFixedWidth(120)
        self.combo_zoom.currentIndexChanged.connect(self._on_zoom_changed)
        v.addLayout(self._field_row("界面缩放", "整体字号倍率，立即预览", self.combo_zoom))

        srow = QHBoxLayout()
        slab = QVBoxLayout()
        slab.setSpacing(1)
        s1 = QLabel("字号")
        s1.setObjectName("RowTitle")
        s2 = QLabel("基准字号，最终字号 = 字号 × 缩放")
        s2.setObjectName("RowDesc")
        slab.addWidget(s1)
        slab.addWidget(s2)
        srow.addLayout(slab, 1)

        self.slider_font = QSlider(Qt.Horizontal)
        self.slider_font.setRange(9, 24)
        self.slider_font.setFixedWidth(170)
        self.slider_font.valueChanged.connect(self._on_font_changed)
        self.lab_font = QLabel("12")
        self.lab_font.setObjectName("Value")
        self.lab_font.setFixedWidth(34)
        srow.addWidget(self.slider_font)
        srow.addWidget(self.lab_font)
        v.addLayout(srow)

        # ---- 背景 ----
        self.combo_bg = QComboBox()
        for text, val in BG_MODES:
            self.combo_bg.addItem(text, val)
        self.combo_bg.currentIndexChanged.connect(self._on_bg_mode_changed)
        v.addLayout(self._field_row(
            "背景", "跟随主题 = 用主题底色；也可以纯色、双色渐变，或直接放一张照片", self.combo_bg))

        brow = QHBoxLayout()
        self.btn_bg1 = QPushButton("颜色 1")
        self.btn_bg1.clicked.connect(lambda: self._pick_bg_color(1))
        self.btn_bg2 = QPushButton("颜色 2")
        self.btn_bg2.clicked.connect(lambda: self._pick_bg_color(2))
        brow.addWidget(self.btn_bg1)
        brow.addWidget(self.btn_bg2)
        brow.addStretch()
        v.addLayout(brow)

        irow = QHBoxLayout()
        self.btn_bg_img = QPushButton("选择图片")
        self.btn_bg_img.clicked.connect(self._pick_bg_image)
        self.btn_bg_clear = QPushButton("清除图片")
        self.btn_bg_clear.clicked.connect(self._clear_bg_image)
        self.lab_bg_img = QLabel("未选择图片")
        self.lab_bg_img.setObjectName("RowDesc")
        self.lab_bg_img.setWordWrap(True)
        irow.addWidget(self.btn_bg_img)
        irow.addWidget(self.btn_bg_clear)
        irow.addWidget(self.lab_bg_img, 1)
        v.addLayout(irow)
        return g

    # ---------------------------------------------------------------- 配置与数据
    def _group_config(self):
        g, v = self._card("配置与数据")

        v.addWidget(self._mini_title("配置文件", "所有设置和靶场/代理配置都在这一个文件里"))

        prow = QHBoxLayout()
        self.le_cfg = QLineEdit(str(S.paths()["config"]))
        self.le_cfg.setReadOnly(True)
        self.le_cfg.setObjectName("Path")
        prow.addWidget(self.le_cfg, 1)
        b_open_cfg = QPushButton("打开目录")
        b_open_cfg.clicked.connect(lambda: self._open_dir(S.paths()["config"].parent))
        prow.addWidget(b_open_cfg)
        v.addLayout(prow)

        irow = QHBoxLayout()
        b_export = QPushButton("导出配置")
        b_export.clicked.connect(self.on_export)
        b_import = QPushButton("导入配置")
        b_import.clicked.connect(self.on_import)
        irow.addWidget(b_export)
        irow.addWidget(b_import)
        irow.addStretch()
        v.addLayout(irow)

        v.addWidget(self._mini_title("缓存与日志", "缓存可以随便清，日志清理后不影响设置"))

        crow = QHBoxLayout()
        self.lab_cache = QLabel("缓存 —")
        self.lab_cache.setObjectName("RowDesc")
        crow.addWidget(self.lab_cache, 1)
        b_clear_cache = QPushButton("清理缓存")
        b_clear_cache.clicked.connect(self.on_clear_cache)
        crow.addWidget(b_clear_cache)
        v.addLayout(crow)

        lrow = QHBoxLayout()
        self.lab_log = QLabel("日志 —")
        self.lab_log.setObjectName("RowDesc")
        lrow.addWidget(self.lab_log, 1)
        b_clear_log = QPushButton("清理日志")
        b_clear_log.clicked.connect(self.on_clear_logs)
        lrow.addWidget(b_clear_log)
        v.addLayout(lrow)

        drow = QHBoxLayout()
        b_log_dir = QPushButton("打开日志目录")
        b_log_dir.clicked.connect(lambda: self._open_dir(S.paths()["log"]))
        b_data_dir = QPushButton("打开数据目录")
        b_data_dir.clicked.connect(lambda: self._open_dir(S.paths()["data"]))
        drow.addWidget(b_log_dir)
        drow.addWidget(b_data_dir)
        drow.addStretch()
        v.addLayout(drow)
        return g

    # ---------------------------------------------------------------- 关于
    def _group_about(self):
        g, v = self._card("关于与工具")

        name = QLabel(f"{S.APP_TITLE}  ·  v{S.APP_VERSION}")
        name.setObjectName("RowTitle")
        v.addWidget(name)

        link = QLabel(f'<a style="color:#7A9BFF;text-decoration:none" href="{S.REPO_URL}">{S.REPO}</a>')
        link.setOpenExternalLinks(True)
        link.setObjectName("RowDesc")
        v.addWidget(link)

        row1 = QHBoxLayout()
        self.btn_update = QPushButton("检查更新")
        self.btn_update.clicked.connect(self.on_check_update)
        b_feedback = QPushButton("反馈问题")
        b_feedback.clicked.connect(self.on_feedback)
        row1.addWidget(self.btn_update)
        row1.addWidget(b_feedback)
        row1.addStretch()
        v.addLayout(row1)

        row2 = QHBoxLayout()
        b_guide = QPushButton("使用指南")
        b_guide.clicked.connect(self.on_guide)
        b_restart = QPushButton("重启程序")
        b_restart.clicked.connect(self.on_restart)
        row2.addWidget(b_guide)
        row2.addWidget(b_restart)
        row2.addStretch()
        v.addLayout(row2)

        self.lab_update = QLabel("")
        self.lab_update.setObjectName("RowDesc")
        self.lab_update.setWordWrap(True)
        v.addWidget(self.lab_update)
        return g

    # ---------------------------------------------------------------- 小部件助手
    def _switch_row(self, title: str, desc: str) -> tuple[ToggleSwitch, QHBoxLayout]:
        row = QHBoxLayout()
        box = QVBoxLayout()
        box.setSpacing(1)
        t = QLabel(title)
        t.setObjectName("RowTitle")
        d = QLabel(desc)
        d.setObjectName("RowDesc")
        d.setWordWrap(True)
        box.addWidget(t)
        box.addWidget(d)
        row.addLayout(box, 1)
        chk = ToggleSwitch()
        chk.toggled.connect(self._mark_dirty)
        row.addWidget(chk, 0, Qt.AlignVCenter)
        return chk, row

    def _field_row(self, title: str, desc: str, widget: QWidget) -> QHBoxLayout:
        row = QHBoxLayout()
        box = QVBoxLayout()
        box.setSpacing(1)
        t = QLabel(title)
        t.setObjectName("RowTitle")
        d = QLabel(desc)
        d.setObjectName("RowDesc")
        d.setWordWrap(True)
        box.addWidget(t)
        box.addWidget(d)
        row.addLayout(box, 1)
        widget.setMinimumWidth(130)
        row.addWidget(widget, 0, Qt.AlignVCenter)
        return row

    def _mini_title(self, title: str, desc: str = "") -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(1)
        t = QLabel(title)
        t.setObjectName("RowTitle")
        v.addWidget(t)
        if desc:
            d = QLabel(desc)
            d.setObjectName("RowDesc")
            d.setWordWrap(True)
            v.addWidget(d)
        return w

    # ================================================================ 样式
    def _apply_style(self) -> None:
        c = T.palette()
        pt = max(9, round(int(self.slider_font.value()) * self._zoom()))
        # 卡片边框：透明的白，深浅主题各一档浓度
        border_soft = ("rgba(255,255,255,0.72)" if T.current_mode() == "light"
                       else "rgba(255,255,255,0.26)")
        # 页头/页脚统一用固定深色（第一张图的标准），不随主题或背景变
        head_text = T.CHROME_TITLE
        head_sub = T.CHROME_SUB
        nav_bg = T.CHROME_BG
        qss = f"""/* themed */
QWidget#PageSetting, QWidget#SettingContent {{ background: {c['page']}; }}
QFrame#NavBar {{ background: {nav_bg}; border-bottom: 1px solid {T.CHROME_LINE}; }}
QScrollArea {{ background: {c['page']}; border: none; }}
QLabel#SettingTitle {{ color: {head_text}; font-size: {pt + 9}px; font-weight: 800; }}
QLabel#SettingSub {{ color: {head_sub}; font-size: {pt - 1}px; }}
QLabel#RowTitle {{ color: {c['text']}; font-size: {pt}px; font-weight: 600; }}
QLabel#RowDesc {{ color: {c['muted']}; font-size: {pt - 2}px; }}
QLabel#Value {{ color: {c['text']}; font-weight: 700; }}
QLabel#FooterState {{ color: {head_sub}; font-size: {pt - 2}px; }}
QLabel#Badge {{
    color: {c['accent2']}; background: {c['card']};
    border: 1px solid {c['border']}; border-radius: 8px;
    padding: 3px 10px; font-size: {pt - 2}px; font-weight: 600;
}}
QFrame#SettingsCard {{
    background: {c['card']};
    border: 1px solid {border_soft};
    border-radius: 14px;
}}
QLabel#CardTitle {{
    color: {c['text']}; font-size: {pt + 1}px; font-weight: 700;
    padding: 0px 0px 2px 0px;
}}
QWidget#FooterBar {{ background: {T.CHROME_BG}; border-top: 1px solid {T.CHROME_LINE}; }}
QLineEdit#Path {{
    background: {c['field']}; color: {c['muted']};
    border: 1px solid {c['border']}; border-radius: 8px;
    padding: 6px 10px; font-size: {pt - 2}px;
}}
QComboBox {{
    background: {c['field']}; color: {c['text']};
    border: 1px solid {c['border']}; border-radius: 8px;
    padding: 5px 9px; min-height: 24px; font-size: {pt}px;
}}
QComboBox:hover {{ border-color: {c['accent2']}; }}
QComboBox::drop-down {{
    subcontrol-origin: padding; subcontrol-position: center right;
    width: 20px; border-left: 1px solid {c['border']}; background: transparent;
}}
QComboBox::down-arrow {{
    image: url("{self._arrow_url()}"); width: 11px; height: 7px;
}}
QComboBox QAbstractItemView {{
    background: {c['card']}; color: {c['text']};
    border: 1px solid {c['border']}; selection-background-color: {c['accent']};
    outline: none;
}}
QPushButton {{
    background: {c['card2']}; color: {c['text']};
    border: 1px solid {c['border2']}; border-radius: 8px;
    padding: 7px 14px; font-size: {pt}px;
}}
QPushButton:hover {{ border-color: {c['accent2']}; color: {c['text']}; }}
QPushButton:pressed {{ background: {c['field']}; }}
QPushButton#Primary {{
    background: {c['accent']}; color: {c['accent_text']};
    border: none; font-weight: 700; padding: 8px 22px;
}}
QPushButton#Primary:hover {{ background: {c['accent2']}; }}
QPushButton#Ghost {{ background: transparent; }}
QCheckBox::indicator {{
    width: 38px; height: 18px; border-radius: 9px;
    border: 1px solid {c['border2']}; background: {c['field']};
}}
QCheckBox::indicator:checked {{
    background: {c['accent']}; border-color: {c['accent']};
}}
QSlider::groove:horizontal {{ height: 5px; background: {c['border']}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {c['accent']}; border-radius: 3px; }}
QSlider::handle:horizontal {{
    width: 15px; height: 15px; margin: -6px 0;
    background: {c['accent2']}; border-radius: 7px;
}}
"""
        self.setStyleSheet(qss)
        self._style_chrome()

    def _arrow_url(self) -> str:
        """下拉箭头图标（QSS 里只能用图片，缺了就补一个）"""
        p = S.paths()["base"] / "assets" / "chevron_down.svg"
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            if not p.exists():
                p.write_text(
                    '<svg xmlns="http://www.w3.org/2000/svg" width="12" height="8" '
                    'viewBox="0 0 12 8"><path d="M1.2 1.6 L6 6.4 L10.8 1.6" fill="none" '
                    'stroke="#8B93A7" stroke-width="1.8" stroke-linecap="round"/></svg>',
                    encoding="utf-8")
        except Exception:
            pass
        return str(p).replace("\\", "/")

    def _zoom(self) -> float:
        return ZOOM_VALUES[max(0, self.combo_zoom.currentIndex())]

    def _theme_value(self) -> str:
        return THEME_VALUES[max(0, self.combo_theme.currentIndex())]

    def _live_preview(self) -> None:
        """字号 / 缩放 / 主题 / 背景：立刻全界面生效，不用重启"""
        if self._loading:
            return
        T.apply_all(self._pending_values())

    def _pending_values(self) -> dict:
        return {
            "theme": self._theme_value(),
            "zoom": self._zoom(),
            "font_size": self.slider_font.value(),
            "bg_mode": self._bg_value(),
            "bg_color1": self._bg["color1"],
            "bg_color2": self._bg["color2"],
            "bg_image": self._bg["image"],
        }

    # ---- 背景 ----
    def _bg_value(self) -> str:
        return self.combo_bg.currentData() or "theme"

    def _paint_bg_buttons(self) -> None:
        for btn, key in ((self.btn_bg1, "color1"), (self.btn_bg2, "color2")):
            col = self._bg[key]
            q = QColor(col)
            text = "#111419" if q.lightness() > 150 else "#FFFFFF"
            btn.setText(f"{key == 'color1' and '颜色 1' or '颜色 2'}  {col.upper()}")
            btn.setStyleSheet(
                f"QPushButton{{background:{col};color:{text};border:1px solid rgba(0,0,0,0.18);"
                "border-radius:8px;padding:7px 14px;font-weight:600;}}")
        mode = self._bg_value()
        self.btn_bg1.setEnabled(mode in ("solid", "gradient", "image"))
        self.btn_bg2.setEnabled(mode == "gradient")
        self.btn_bg_img.setEnabled(mode == "image")
        self.btn_bg_clear.setEnabled(mode == "image" and bool(self._bg["image"]))
        if self._bg["image"]:
            self.lab_bg_img.setText(os.path.basename(self._bg["image"]))
        else:
            self.lab_bg_img.setText("未选择图片")

    def _on_bg_mode_changed(self, *_args) -> None:
        self._mark_dirty()
        self._paint_bg_buttons()
        self._live_preview()

    def _pick_bg_color(self, idx: int) -> None:
        key = "color1" if idx == 1 else "color2"
        col = QColorDialog.getColor(QColor(self._bg[key]), self, f"选择颜色 {idx}")
        if not col.isValid():
            return
        self._bg[key] = col.name().upper()
        self._mark_dirty()
        self._paint_bg_buttons()
        self._live_preview()

    def _pick_bg_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "选择背景图片", str(S.paths()["base"]),
            "图片 (*.png *.jpg *.jpeg *.bmp *.webp);;所有文件 (*.*)")
        if not path:
            return
        self._bg["image"] = path
        self._mark_dirty()
        self._paint_bg_buttons()
        self._live_preview()

    def _clear_bg_image(self) -> None:
        self._bg["image"] = ""
        self._mark_dirty()
        self._paint_bg_buttons()
        self._live_preview()

    # ================================================================ 数据
    def load_from_config(self) -> None:
        self._loading = True
        st = S.get_settings()
        self.chk_auto_run.setChecked(bool(st["auto_run"]))
        self.chk_start_min.setChecked(bool(st["start_min"]))
        self.chk_check_update.setChecked(bool(st["check_update"]))
        t = int(st["timeout"])
        tidx = self.combo_timeout.findData(t)
        if tidx < 0:
            self.combo_timeout.addItem(f"{t} 秒", t)
            tidx = self.combo_timeout.count() - 1
        self.combo_timeout.setCurrentIndex(tidx)
        idx = THEME_VALUES.index(st["theme"]) if st["theme"] in THEME_VALUES else 0
        self.combo_theme.setCurrentIndex(idx)
        z = float(st["zoom"])
        self.combo_zoom.setCurrentIndex(ZOOM_VALUES.index(z) if z in ZOOM_VALUES else 0)
        self.slider_font.setValue(int(st["font_size"]))
        self.lab_font.setText(str(self.slider_font.value()))

        self._bg = {
            "color1": st.get("bg_color1") or "#111419",
            "color2": st.get("bg_color2") or "#1B2230",
            "image": st.get("bg_image") or "",
        }
        bidx = self.combo_bg.findData(st.get("bg_mode") or "theme")
        self.combo_bg.setCurrentIndex(bidx if bidx >= 0 else 0)
        self._paint_bg_buttons()

        self._loading = False
        self._set_dirty(False)
        self._apply_style()

    def _mark_dirty(self, *_args) -> None:
        if not self._loading:
            self._set_dirty(True)

    def _set_dirty(self, dirty: bool) -> None:
        self._dirty = dirty
        if dirty:
            self.lab_state.setText("● 有未保存的修改")
            self.lab_state.setStyleSheet("color:#E0A33E;")
        else:
            self.lab_state.setText("没有未保存的修改")
            self.lab_state.setStyleSheet("")

    def _on_theme_changed(self, *_args) -> None:
        self._mark_dirty()
        self._live_preview()

    def _on_zoom_changed(self, *_args) -> None:
        self._mark_dirty()
        self._live_preview()

    def _on_font_changed(self, value: int) -> None:
        self.lab_font.setText(str(value))
        self._mark_dirty()
        self._live_preview()

    # ================================================================ 动作
    def on_save(self) -> None:
        values = {
            "auto_run": self.chk_auto_run.isChecked(),
            "start_min": self.chk_start_min.isChecked(),
            "check_update": self.chk_check_update.isChecked(),
            "timeout": int(self.combo_timeout.currentData() or 8),
            "theme": self._theme_value(),
            "zoom": self._zoom(),
            "font_size": self.slider_font.value(),
            "bg_mode": self._bg_value(),
            "bg_color1": self._bg["color1"],
            "bg_color2": self._bg["color2"],
            "bg_image": self._bg["image"],
        }
        if not S.save_settings(values):
            QMessageBox.warning(self, "保存失败", "写不进 config.json，请检查文件是否被占用")
            return

        ok, msg = S.set_auto_run(values["auto_run"])
        log(f"设置已保存：开机自启={values['auto_run']}（{msg}）；超时={values['timeout']}s；"
            f"主题={values['theme']}；缩放={values['zoom']}；字号={values['font_size']}；"
            f"背景={values['bg_mode']}", "ok")
        self._live_preview()
        self._set_dirty(False)
        QMessageBox.information(self, "已保存", msg + "\n外观、背景已经即时生效，其余在下次启动时沿用。")

    def on_reset(self) -> None:
        if QMessageBox.question(self, "恢复默认", "把所有设置项恢复成默认值？") != QMessageBox.Yes:
            return
        S.reset_settings()
        S.set_auto_run(False)
        self.load_from_config()
        self._live_preview()
        log("设置已恢复默认", "info")
        QMessageBox.information(self, "完成", "已恢复默认设置")

    def on_export(self) -> None:
        default = os.path.join(str(S.paths()["base"]), "config_export.json")
        path, _ = QFileDialog.getSaveFileName(self, "导出配置", default, "JSON (*.json)")
        if not path:
            return
        try:
            import json
            with open(path, "w", encoding="utf-8") as f:
                json.dump(load_config() or {}, f, ensure_ascii=False, indent=2)
            log(f"配置已导出：{path}", "ok")
            QMessageBox.information(self, "导出成功", f"已导出到：\n{path}")
        except Exception as e:
            QMessageBox.warning(self, "导出失败", str(e))

    def on_import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "导入配置", str(S.paths()["base"]), "JSON (*.json)")
        if not path:
            return
        if QMessageBox.question(
            self, "覆盖确认",
            "导入会覆盖当前全部配置（代理策略、靶场列表、设置项）。\n确定继续？"
        ) != QMessageBox.Yes:
            return
        try:
            import json
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError("不是合法的配置对象")
            # 保持 version 字段，避免老文件缺失
            data.setdefault("version", 1)
            if not save_config(data):
                raise ValueError("写入失败")
            self.load_from_config()
            self._live_preview()
            log(f"已导入配置：{path}（重启后代理页与菜单页会读新值）", "ok")
            QMessageBox.information(self, "导入成功", "已导入。建议点「重启程序」让所有页面读到新配置。")
        except Exception as e:
            QMessageBox.warning(self, "导入失败", f"{e}")

    def _refresh_cache_info(self) -> None:
        self.lab_cache.setText(f"缓存占用 {S.human_size(S.cache_size())}（目录 {S.paths()['cache']}）")
        self.lab_log.setText(f"日志占用 {S.human_size(S.log_size())}（目录 {S.paths()['log']}）")

    def on_clear_cache(self) -> None:
        ok, msg = S.clear_cache()
        self._refresh_cache_info()
        log(msg, "ok" if ok else "warn")
        QMessageBox.information(self, "清理缓存", msg)

    def on_clear_logs(self) -> None:
        ok, msg = S.clear_logs()
        self._refresh_cache_info()
        log(msg, "ok" if ok else "warn")
        QMessageBox.information(self, "清理日志", msg)

    def _open_dir(self, path) -> None:
        p = str(path)
        os.makedirs(p, exist_ok=True)
        ok = QDesktopServices.openUrl(QUrl.fromLocalFile(p))
        if not ok:
            try:
                os.startfile(p)     # type: ignore[attr-defined]
            except Exception as e:
                QMessageBox.warning(self, "打不开", f"{p}\n{e}")

    def on_check_update(self) -> None:
        self.btn_update.setEnabled(False)
        self.btn_update.setText("检查中…")
        self.lab_update.setText("正在请求 GitHub…")
        self._update_thread = _UpdateThread(self)
        self._update_thread.done.connect(self._on_update_result)
        self._update_thread.start()

    def _on_update_result(self, info: dict) -> None:
        self.btn_update.setEnabled(True)
        self.btn_update.setText("检查更新")
        if not info.get("ok"):
            self.lab_update.setText(f"检查失败：{info.get('error')}")
            return
        local = info.get("local") or S.local_commit()
        sha = info["sha"]
        latest = f"远端最新 {sha}（{info.get('date', '')[:10]}）：{info.get('message', '')}"
        if local and local[:7] == sha[:7]:
            self.lab_update.setText(f"已是最新：{latest}")
        elif local:
            self.lab_update.setText(f"{latest}\n本地在 {local}，落后于远端；点仓库链接看差异")
        else:
            self.lab_update.setText(latest)
        log(f"检查更新：{latest}", "info")

    def on_feedback(self) -> None:
        QDesktopServices.openUrl(QUrl(S.ISSUES_URL))

    def on_guide(self) -> None:
        try:
            import guide_site
            url = guide_site.open_guide()
            if url:
                log(f"使用指南已打开：{url}", "ok")
                return
        except Exception:
            pass
        QMessageBox.warning(self, "打不开", "找不到 guide_site.py 或本地服务启动失败")

    def on_restart(self) -> None:
        ok, msg = S.restart_program()
        if not ok:
            QMessageBox.warning(self, "重启失败", msg)
            return
        log(msg, "info")
        win = self.window()
        if win is not None:
            win.close()

    def closeEvent(self, event) -> None:
        if self._dirty:
            ret = QMessageBox.question(
                self, "有未保存的修改", "设置项还没保存，确定离开？",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if ret != QMessageBox.Yes:
                event.ignore()
                return
        super().closeEvent(event)
