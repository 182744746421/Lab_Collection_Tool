# -*- coding: utf-8 -*-
"""代理中心

三件事说清楚：
1. 程序自己发请求 -> 用「策略」（跟随系统 / 直连 / 自定义），只影响本程序；
2. 让 Edge/Chrome 等外部浏览器走代理 -> 写「系统代理」，Windows 只支持 HTTP，
   所以只剩 SOCKS 的上游（v2rayN 10808）用「本地 HTTP 桥」转一手；
3. 验证代理到底有没有生效 -> 比对 直连出口 IP 与 代理出口 IP + 海外站点可达性。
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QThread, Signal, QDateTime
from PySide6.QtGui import QColor, QTextCursor, QDesktopServices
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QHBoxLayout, QLineEdit,
    QPushButton, QComboBox, QCheckBox, QFrame, QTextEdit, QMessageBox,
    QSizePolicy, QListWidget, QListWidgetItem, QGridLayout,
)

from core.bridge import get_shared_bridge, shared_bridge, HttpProxyBridge
from core.config import load_config, save_config
from core.logbus import bus, log
from core import theme as T
try:                                    # 使用指南网页，缺文件不影响主程序
    from guide_site import open_guide as _open_guide
except Exception:                       # pragma: no cover
    _open_guide = None
from core.proxy import (
    CANDIDATE_PORTS, DEFAULT_DOMESTIC, DEFAULT_OVERSEAS, FIXED_BYPASS, MODE_LABELS,
    PRESETS, addr_url, apply_policy_to_system, clear_windows_proxy,
    disable_windows_proxy, parse_addr, policy_summary, read_system_proxy,
    restore_system_proxy, scan_local_proxies, system_proxy_text, verify_policy,
)

LEVEL_COLORS = {"info": "#9AA6BA", "ok": "#5BD08B", "warn": "#E0A33E", "error": "#FF6B6B"}


def page_qss(c: dict) -> str:
    """本页样式全部按当前主题调色板生成，不再依赖“把深色反着染”"""
    return f"""
QWidget#PageProxy {{ background: {c['page']}; }}
QLabel#NavTitle {{ font-size: 18px; font-weight: 700; }}
QLabel#NavSub {{ font-size: 11px; }}
QFrame#ProxyCard {{
    background: {c['card']};
    border: 1px solid {c['border']};
    border-radius: 12px;
}}
QLabel#CardTitle {{ color: {c['text']}; font-size: 13px; font-weight: 700; }}
QLabel {{ color: {c['text2']}; font-size: 12px; }}
QLabel#FieldName {{ color: {c['muted']}; }}
QLabel#Value {{ color: {c['text']}; font-weight: 600; }}
QLabel#Hint {{ color: {c['muted']}; font-size: 11px; }}
QLabel#ChipTitle {{ color: {c['muted']}; font-size: 11px; }}
QLabel#ChipValue {{ color: {c['text2']}; font-size: 13px; font-weight: 600; }}
QLineEdit, QComboBox {{
    background: {c['field']}; color: {c['text']}; border: 1px solid {c['border2']};
    border-radius: 8px; padding: 5px 9px; min-height: 20px; font-size: 12px;
}}
QLineEdit:focus, QComboBox:focus {{ border: 1px solid {c['accent2']}; }}
QLineEdit:disabled, QComboBox:disabled {{
    color: {c['muted']}; background: {c['card2']}; border-color: {c['border']};
}}
QComboBox QAbstractItemView {{
    background: {c['card']}; color: {c['text']}; border: 1px solid {c['border']};
    selection-background-color: {c['accent']}; selection-color: {c['accent_text']};
    outline: none;
}}
QPushButton {{
    background: {c['card2']}; color: {c['text2']}; border: 1px solid {c['border2']};
    border-radius: 8px; padding: 6px 12px; font-size: 12px;
}}
QPushButton:hover {{ border: 1px solid {c['accent2']}; color: {c['text']}; }}
QPushButton:pressed {{ background: {c['field']}; }}
QPushButton:disabled {{ color: {c['muted']}; border-color: {c['border']}; }}
QPushButton#Primary {{
    background: {c['accent']}; color: {c['accent_text']}; border: none; font-weight: 600;
}}
QPushButton#Primary:hover {{ background: {c['accent2']}; }}
QPushButton#Preset {{ text-align: left; padding: 5px 10px; }}
QTextEdit {{
    background: {c['card2']}; color: {c['text2']}; border: 1px solid {c['border']};
    border-radius: 10px; font-family: Consolas, 'Microsoft YaHei UI'; font-size: 12px;
    padding: 6px;
}}
QListWidget {{
    background: {c['card2']}; color: {c['text2']}; border: 1px solid {c['border']};
    border-radius: 10px; font-size: 12px; outline: none; padding: 4px;
}}
QListWidget::item {{ padding: 4px 6px; border-radius: 6px; color: {c['text2']}; }}
QListWidget::item:hover {{ background: {c['field']}; }}
QFrame#Chip {{ background: {c['card']}; border: 1px solid {c['border']}; border-radius: 10px; }}
QLabel#Verdict {{
    background: {c['card2']}; border: 1px solid {c['border']}; border-radius: 10px;
    padding: 8px 10px; font-size: 12px; color: {c['text2']};
}}
QCheckBox {{ color: {c['text2']}; font-size: 12px; spacing: 7px; }}
QScrollArea {{ background: transparent; border: none; }}
"""


class Chip(QFrame):
    """状态卡：标题 + 值 + 左侧色条"""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setObjectName("Chip")
        self.setMinimumHeight(58)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(1)
        self.lab_title = QLabel(title)
        self.lab_title.setObjectName("ChipTitle")
        self.lab_value = QLabel("未检测")
        self.lab_value.setObjectName("ChipValue")
        lay.addWidget(self.lab_title)
        lay.addWidget(self.lab_value)

    def set_state(self, text: str, color: str = "#9AA6BA", tip: str = ""):
        self.lab_value.setText(text)
        try:
            c = T.palette()
            card, line = c["card"], c["border"]
        except Exception:
            card, line = "#151922", "#242A37"
        self.lab_value.setStyleSheet(
            T.fixed_qss(f"color:{color};font-size:13px;font-weight:600;background:transparent;"))
        self.setStyleSheet(
            T.fixed_qss(
                f"QFrame#Chip{{background:{card};border:1px solid {line};"
                f"border-left:3px solid {color};border-radius:10px;}}"
                f"QFrame#Chip QLabel#ChipTitle{{color:{c['muted']};font-size:11px;background:transparent;}}"
            )
        )
        if tip:
            self.setToolTip(tip)


class DetectThread(QThread):
    """扫描本机代理端口"""
    sig_done = Signal(list, str)

    def __init__(self, target: str, timeout: float = 4.0):
        super().__init__()
        self.target = target
        self.timeout = timeout

    def run(self):
        try:
            res = scan_local_proxies(self.target, self.timeout)
            self.sig_done.emit(res, "")
        except Exception as e:  # pragma: no cover
            self.sig_done.emit([], str(e))


class VerifyThread(QThread):
    """一键验证：直连 IP / 代理 IP / 海外站 / 国内站"""
    sig_done = Signal(dict)

    def __init__(self, policy: dict, overseas: str, domestic: str, timeout: float = 8.0):
        super().__init__()
        self.policy = dict(policy or {})
        self.overseas = overseas
        self.domestic = domestic
        self.timeout = timeout

    def run(self):
        try:
            res = verify_policy(self.policy, self.overseas, self.domestic, self.timeout)
        except Exception as e:  # pragma: no cover
            res = {"ok": False, "level": "error", "verdict": f"验证异常：{e}",
                   "direct_ip": "", "proxy_ip": "", "overseas": {}, "domestic": {}}
        self.sig_done.emit(res)


class PageProxy(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("PageProxy")
        self._apply_theme()
        self._detect_thread = None
        self._verify_thread = None
        self._bridge: HttpProxyBridge | None = None
        self._last_verify = {}
        self._build_ui()
        bus().sig_log.connect(self._append_log)
        self._load_from_config()
        self.refresh_system_status()
        self.refresh_bridge_state()
        log("代理中心已就绪：自动检测 / 预设 / 本地 HTTP 桥 / 一键验证", "info")
        T.register_restyler(self)

    def apply_theme(self) -> None:
        """切主题时重新生成整套配色"""
        self._apply_theme()

    def _apply_theme(self) -> None:
        self.setStyleSheet(T.fixed_qss(page_qss(T.palette())))
        if hasattr(self, "chip_mode"):          # 主题切换后把状态卡也重刷一遍
            self.refresh_chips()

    # ==================== UI ====================
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 顶部标题栏（和菜单页同一套边框）
        nav = QFrame()
        nav.setObjectName("NavBar")
        nav.setFixedHeight(56)
        head = QHBoxLayout(nav)
        head.setContentsMargins(16, 0, 16, 0)
        t = QLabel("代理中心")
        t.setObjectName("NavTitle")
        sub = QLabel(f"固定直连：{' / '.join(FIXED_BYPASS)}（不可删除）")
        sub.setObjectName("NavSub")
        head.addWidget(t)
        head.addStretch()
        head.addWidget(sub)
        self.btn_guide = QPushButton("使用指南 ↗")
        self.btn_guide.setObjectName("GuideBtn")
        self.btn_guide.setCursor(Qt.PointingHandCursor)
        self.btn_guide.setToolTip("打开代理使用说明（本机网页，离线可用）")
        # 页头固定深色，不跟主题变（和设置页同一条）
        from core import theme as _T
        nav.setStyleSheet(_T.fixed_qss(f"""
QFrame#NavBar {{ background: {_T.CHROME_BG}; border-bottom: 1px solid {_T.CHROME_LINE}; }}
QLabel#NavTitle {{ color: {_T.CHROME_TITLE}; }}
QLabel#NavSub {{ color: {_T.CHROME_SUB}; }}
QPushButton#GuideBtn {{
    background: #1B2230; color: #C7D1E3; border: 1px solid #33405A;
    border-radius: 8px; padding: 4px 12px; font-size: 12px;
}}
QPushButton#GuideBtn:hover {{ background: #243049; color: #FFFFFF; border: 1px solid #5B7DF0; }}
"""))
        self.btn_guide.clicked.connect(self.open_guide_page)
        head.addWidget(self.btn_guide)
        root.addWidget(nav)

        content = QVBoxLayout()
        content.setContentsMargins(16, 10, 16, 12)
        content.setSpacing(8)
        root.addLayout(content, 1)

        # 状态卡
        chips = QHBoxLayout()
        chips.setSpacing(8)
        self.chip_mode = Chip("当前策略")
        self.chip_sys = Chip("系统代理")
        self.chip_bridge = Chip("本地 HTTP 桥")
        self.chip_test = Chip("最近验证")
        for c in (self.chip_mode, self.chip_sys, self.chip_bridge, self.chip_test):
            chips.addWidget(c)
        content.addLayout(chips)

        body = QHBoxLayout()
        body.setSpacing(10)
        content.addLayout(body, 1)

        # ---------- 左列 ----------
        left = QWidget()
        left.setFixedWidth(452)
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(8)

        g1, g1v = self._card("一键接入")

        grid = QGridLayout()
        grid.setSpacing(6)
        for i, p in enumerate(PRESETS):
            btn = QPushButton(f"{p['name']}  {p['addr']}")
            btn.setObjectName("Preset")
            btn.setToolTip(p["note"])
            btn.clicked.connect(lambda _=False, item=p: self.use_preset(item))
            grid.addWidget(btn, i // 2, i % 2)
        g1v.addLayout(grid)

        det_row = QHBoxLayout()
        self.btn_detect = QPushButton("自动检测本机代理")
        self.btn_detect.setObjectName("Primary")
        self.btn_detect.clicked.connect(self.detect_proxies)
        self.lab_detect = QLabel("点一下，自动扫 v2rayN / Clash / Burp 常见端口")
        self.lab_detect.setObjectName("Hint")
        det_row.addWidget(self.btn_detect)
        det_row.addWidget(self.lab_detect, 1)
        g1v.addLayout(det_row)

        self.list_detect = QListWidget()
        self.list_detect.setMinimumHeight(72)
        self.list_detect.setMaximumHeight(92)
        self.list_detect.itemClicked.connect(self._on_detect_clicked)
        g1v.addWidget(self.list_detect)
        self._detect_placeholder("检测结果会显示在这里")
        lv.addWidget(g1)

        g2, g2v = self._card("手动配置")

        r1 = QHBoxLayout()
        r1.addWidget(QLabel("使用方式"))
        self.cb_mode = QComboBox()
        for key in ("system", "direct", "custom"):
            self.cb_mode.addItem(MODE_LABELS[key], key)
        self.cb_mode.currentIndexChanged.connect(self._mode_changed)
        r1.addWidget(self.cb_mode, 2)
        r1.addWidget(QLabel("协议"))
        self.cb_proto = QComboBox()
        self.cb_proto.addItems(["http", "https", "socks5"])
        self.cb_proto.currentTextChanged.connect(self.refresh_chips)
        r1.addWidget(self.cb_proto, 1)
        g2v.addLayout(r1)

        r2 = QHBoxLayout()
        r2.addWidget(QLabel("代理地址"))
        self.le_addr = QLineEdit()
        self.le_addr.setPlaceholderText("127.0.0.1:10808")
        self.le_addr.textChanged.connect(self._on_addr_changed)
        r2.addWidget(self.le_addr, 3)
        r2.addWidget(QLabel("账号"))
        self.le_user = QLineEdit()
        self.le_user.setPlaceholderText("可空")
        r2.addWidget(self.le_user, 1)
        r2.addWidget(QLabel("密码"))
        self.le_pwd = QLineEdit()
        self.le_pwd.setEchoMode(QLineEdit.Password)
        self.le_pwd.setPlaceholderText("可空")
        r2.addWidget(self.le_pwd, 1)
        g2v.addLayout(r2)

        r3 = QHBoxLayout()
        r3.addWidget(QLabel("追加白名单"))
        self.le_bypass = QLineEdit()
        self.le_bypass.setPlaceholderText("额外域名/IP，可空，如 *.qiyuanxuetang.net")
        r3.addWidget(self.le_bypass, 1)
        g2v.addLayout(r3)

        r4 = QHBoxLayout()
        self.chk_insecure = QCheckBox("忽略证书校验")
        r4.addWidget(self.chk_insecure)
        r4.addStretch()
        self.btn_save = QPushButton("保存配置")
        self.btn_save.setObjectName("Primary")
        self.btn_save.clicked.connect(self.save_custom)
        r4.addWidget(self.btn_save)
        g2v.addLayout(r4)
        lv.addWidget(g2)
        lv.addStretch()

        body.addWidget(left)

        # ---------- 右列 ----------
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(8)

        g3, g3v = self._card("连通验证（真实验证代理是否生效）")

        rr = QHBoxLayout()
        rr.addWidget(QLabel("海外"))
        self.le_overseas = QLineEdit(DEFAULT_OVERSEAS)
        rr.addWidget(self.le_overseas, 2)
        rr.addWidget(QLabel("国内"))
        self.le_domestic = QLineEdit(DEFAULT_DOMESTIC)
        rr.addWidget(self.le_domestic, 2)
        self.btn_verify = QPushButton("开始验证")
        self.btn_verify.setObjectName("Primary")
        self.btn_verify.clicked.connect(self.run_verify)
        rr.addWidget(self.btn_verify)
        g3v.addLayout(rr)

        self.grid_res = QGridLayout()
        self.grid_res.setHorizontalSpacing(12)
        self.grid_res.setVerticalSpacing(6)
        self.lab_direct_ip = QLabel("—")
        self.lab_proxy_ip = QLabel("—")
        self.lab_overseas = QLabel("—")
        self.lab_domestic = QLabel("—")
        for lab in (self.lab_direct_ip, self.lab_proxy_ip, self.lab_overseas, self.lab_domestic):
            lab.setObjectName("Value")
        rows = [("直连出口 IP", self.lab_direct_ip), ("代理出口 IP", self.lab_proxy_ip),
                ("海外站点", self.lab_overseas), ("国内站点", self.lab_domestic)]
        for i, (name, lab) in enumerate(rows):
            name_lab = QLabel(name)
            name_lab.setObjectName("FieldName")
            name_lab.setFixedWidth(80)
            self.grid_res.addWidget(name_lab, i, 0)
            self.grid_res.addWidget(lab, i, 1)
        g3v.addLayout(self.grid_res)

        self.lab_verdict = QLabel("点「开始验证」：比对直连与代理出口 IP，海外站点能否打开一目了然。")
        self.lab_verdict.setObjectName("Verdict")
        self.lab_verdict.setWordWrap(True)
        self.lab_verdict.setMinimumHeight(52)
        g3v.addWidget(self.lab_verdict)
        rv.addWidget(g3)

        g4, g4v = self._card("系统代理 / 本地 HTTP 桥")
        self.lab_sys_detail = QLabel("—")
        self.lab_sys_detail.setObjectName("Value")
        self.lab_sys_detail.setWordWrap(True)
        g4v.addWidget(self.lab_sys_detail)

        br = QHBoxLayout()
        self.btn_bridge_start = QPushButton("启动本地桥")
        self.btn_bridge_start.clicked.connect(self.start_bridge)
        self.btn_bridge_stop = QPushButton("停止本地桥")
        self.btn_bridge_stop.clicked.connect(self.stop_bridge)
        br.addWidget(self.btn_bridge_start)
        br.addWidget(self.btn_bridge_stop)
        tip = QLabel("系统代理注册表支持 http= / https= / ftp= / socks= 四种；设置界面只显示 HTTP。")
        tip.setObjectName("Hint")
        br.addWidget(tip, 1)
        g4v.addLayout(br)

        # 写入协议：自己选，写进注册表的 ProxyServer
        proto_row = QHBoxLayout()
        proto_lab = QLabel("写入协议")
        proto_lab.setObjectName("FieldName")
        proto_row.addWidget(proto_lab)
        self.chk_proto: dict[str, QCheckBox] = {}
        for key, text, tip_text in (
            ("http", "HTTP", "大部分程序、WinHTTP 靠它"),
            ("https", "HTTPS", "加密站点靠它"),
            ("ftp", "FTP", "老式 FTP 客户端才用"),
            ("socks", "SOCKS", "只给 Edge/Chrome 用，WinHTTP 读不到"),
        ):
            cb = QCheckBox(text)
            cb.setToolTip(tip_text)
            cb.setChecked(key in ("http", "https", "ftp", "socks"))
            cb.stateChanged.connect(self.refresh_chips)
            cb.stateChanged.connect(self.refresh_chips)
            self.chk_proto[key] = cb
            proto_row.addWidget(cb)
            proto_row.addSpacing(6)
        proto_row.addStretch()
        g4v.addLayout(proto_row)

        btns = QHBoxLayout()
        self.btn_apply = QPushButton("应用到系统代理")
        self.btn_apply.setObjectName("Primary")
        self.btn_apply.clicked.connect(self.apply_proxy)
        self.btn_disable = QPushButton("关闭系统代理")
        self.btn_disable.clicked.connect(self.disable_proxy)
        self.btn_restore = QPushButton("恢复上次")
        self.btn_restore.clicked.connect(self.restore_backup)
        self.btn_clear = QPushButton("一键清空")
        self.btn_clear.clicked.connect(self.clear_proxy)
        for b in (self.btn_apply, self.btn_disable, self.btn_restore, self.btn_clear):
            btns.addWidget(b)
        btns.addStretch()
        g4v.addLayout(btns)
        rv.addWidget(g4)

        g5, g5v = self._card("日志")
        g5v.setSpacing(4)
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMinimumHeight(80)
        g5v.addWidget(self.log_view)
        lr = QHBoxLayout()
        lr.addStretch()
        btn_copy = QPushButton("复制日志")
        btn_copy.clicked.connect(self._copy_log)
        lr.addWidget(btn_copy)
        g5v.addLayout(lr)
        rv.addWidget(g5, 1)

        body.addWidget(right, 1)

    # ==================== 卡片 ====================
    def _card(self, title: str):
        """圆角卡片，标题放在卡片内部（不再压在边框上）"""
        card = QFrame()
        card.setObjectName("ProxyCard")
        ov = QVBoxLayout(card)
        ov.setContentsMargins(16, 12, 16, 14)
        ov.setSpacing(10)

        lab = QLabel(title)
        lab.setObjectName("CardTitle")
        ov.addWidget(lab)

        v = QVBoxLayout()
        v.setSpacing(6)
        ov.addLayout(v)
        return card, v

    # ==================== 配置 ====================
    def _load_from_config(self):
        cfg = load_config()
        p = cfg.get("global_custom_proxy", {})
        idx = self.cb_mode.findData(p.get("mode", "system"))
        self.cb_mode.setCurrentIndex(max(0, idx))
        proto = p.get("proto", "http")
        self.cb_proto.setCurrentText(proto if proto in ("http", "https", "socks5") else "http")
        self.le_addr.setText(p.get("addr", ""))
        self.le_user.setText(p.get("user", ""))
        self.le_pwd.setText(p.get("pwd", ""))
        self.le_bypass.setText(p.get("bypass", ""))
        self.chk_insecure.setChecked(bool(p.get("insecure", False)))
        saved_protos = p.get("sys_proto")
        if isinstance(saved_protos, (list, tuple)):
            picked = {str(x).lower() for x in saved_protos}
            for key, cb in self.chk_proto.items():
                cb.setChecked(key in picked)
        verify = cfg.get("verify_targets") or {}
        self.le_overseas.setText(verify.get("overseas") or DEFAULT_OVERSEAS)
        self.le_domestic.setText(verify.get("domestic") or DEFAULT_DOMESTIC)
        self._mode_changed()

    def selected_protocols(self) -> list[str]:
        """用户勾选的要写进系统代理的协议，顺序固定 http/https/ftp/socks"""
        return [k for k in ("http", "https", "ftp", "socks")
                if k in self.chk_proto and self.chk_proto[k].isChecked()]

    def _verify_timeout(self) -> float:
        """验证超时取「设置」里的值，默认 8 秒"""
        try:
            from core import settings as _S
            return float(_S.get_settings().get("timeout", 8) or 8)
        except Exception:
            return 8.0

    def current_policy(self) -> dict:
        return {
            "mode": self.cb_mode.currentData() or "system",
            "proto": self.cb_proto.currentText(),
            "addr": self.le_addr.text().strip(),
            "user": self.le_user.text().strip(),
            "pwd": self.le_pwd.text().strip(),
            "bypass": self.le_bypass.text().strip(),
            "insecure": self.chk_insecure.isChecked(),
            "sys_proto": self.selected_protocols(),
        }

    def _on_addr_changed(self, *_):
        self.refresh_chips()

    def _mode_changed(self, *_):
        custom = (self.cb_mode.currentData() == "custom")
        for w in (self.cb_proto, self.le_addr, self.le_user, self.le_pwd, self.le_bypass):
            w.setEnabled(custom)
        self.refresh_chips()

    # ==================== 状态 ====================
    def refresh_chips(self, *_):
        pol = self.current_policy()
        color = "#7A9BFF" if pol["mode"] == "custom" else "#6F7A8D"
        self.chip_mode.set_state(policy_summary(pol), color)

    def refresh_system_status(self):
        info = read_system_proxy()
        text = system_proxy_text()
        self.chip_sys.set_state(text, "#5BD08B" if info["enable"] else "#6F7A8D")
        self.lab_sys_detail.setText(f"当前系统代理：{text}")
        self.refresh_chips()

    def refresh_bridge_state(self):
        b = shared_bridge()
        self._bridge = b
        if b and b.running:
            up = b.upstream
            self.chip_bridge.set_state(f"127.0.0.1:{b.port} 运行中", "#5BD08B")
            self.lab_sys_detail.setToolTip(
                f"桥：{up.get('proto')} {up.get('host')}:{up.get('port')} → HTTP 127.0.0.1:{b.port}")
        else:
            self.chip_bridge.set_state("未启动", "#6F7A8D")
        self.btn_bridge_start.setEnabled(not (b and b.running))
        self.btn_bridge_stop.setEnabled(bool(b and b.running))

    # ==================== 一键接入 ====================
    def _detect_placeholder(self, text: str):
        self.list_detect.clear()
        item = QListWidgetItem(text)
        item.setForeground(QColor("#5F6879"))
        item.setData(Qt.UserRole, None)
        self.list_detect.addItem(item)

    def use_preset(self, preset: dict):
        self.cb_mode.setCurrentIndex(max(0, self.cb_mode.findData("custom")))
        self.cb_proto.setCurrentText(preset["proto"])
        self.le_addr.setText(preset["addr"])
        self.chip_test.set_state("待验证", "#E0A33E")
        log(f"已填入预设：{preset['name']} → {preset['proto']}://{preset['addr']}", "info")

    def detect_proxies(self):
        target = self.le_overseas.text().strip()
        if not target.startswith(("http://", "https://")):
            target = DEFAULT_OVERSEAS
        self.btn_detect.setEnabled(False)
        self.btn_detect.setText("检测中…")
        self.lab_detect.setText("正在扫描 " + ", ".join(str(p) for p in CANDIDATE_PORTS))
        self._detect_placeholder("检测中…")
        self._detect_thread = DetectThread(target, 4.0)
        self._detect_thread.sig_done.connect(self.on_detect_done)
        self._detect_thread.start()

    def on_detect_done(self, results: list, err: str):
        self.btn_detect.setEnabled(True)
        self.btn_detect.setText("自动检测本机代理")
        self.list_detect.clear()
        if err:
            self.lab_detect.setText(f"检测失败：{err}")
            log(f"自动检测失败：{err}", "error")
            return
        usable = [r for r in results if r.get("ok")]
        closed = [r for r in results if not r.get("ok") and "py" not in (r.get("detail") or "").lower()]
        for r in results:
            mark = "✔" if r.get("ok") else "✘"
            proto = "SOCKS5" if r["proto"].startswith("socks") else "HTTP"
            text = f"{mark} {proto} 127.0.0.1:{r['port']}"
            if r.get("ms"):
                text += f" · {r['ms']}ms"
            if r.get("exit_ip"):
                text += f" · 出口 {r['exit_ip']}"
            if not r.get("ok"):
                text += f" · {r.get('detail') or '不可用'}"
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, r)
            item.setForeground(QColor("#5BD08B" if r.get("ok") else "#7C879B"))
            self.list_detect.addItem(item)

        if usable:
            best = usable[0]
            self.lab_detect.setText(f"发现 {len(usable)} 个可用代理，点列表即可填入")
            log(f"自动检测完成：{len(usable)} 个可用，最佳 {best['proto']} {best['port']} "
                f"{best.get('ms')}ms 出口 {best.get('exit_ip') or '未知'}", "ok")
            self.chip_test.set_state(f"可用 {best['proto']} {best['port']}", "#5BD08B")
        else:
            self.lab_detect.setText("没找到可用代理：先启动 v2rayN / Clash 并选好节点")
            log("自动检测完成：没有可用代理（代理软件没启动 / 节点没选 / 端口不对）", "warn")
            self.chip_test.set_state("未找到可用代理", "#FF6B6B")
            if not results:
                self._detect_placeholder("没扫到任何代理端口")

    def _on_detect_clicked(self, item: QListWidgetItem):
        r = item.data(Qt.UserRole) or {}
        if not r:
            return
        if not r.get("ok"):
            QMessageBox.warning(self, "不可用", "这个端口没通过验证，换一个或先启动代理软件。")
            return
        self.cb_mode.setCurrentIndex(max(0, self.cb_mode.findData("custom")))
        self.cb_proto.setCurrentText("socks5" if r["proto"].startswith("socks") else "http")
        self.le_addr.setText(f"127.0.0.1:{r['port']}")
        log(f"已选用检测到的代理：{r['proto']} 127.0.0.1:{r['port']}", "ok")

    # ==================== 验证 ====================
    def run_verify(self):
        pol = self.current_policy()
        if pol["mode"] == "custom":
            if not pol["addr"]:
                QMessageBox.warning(self, "提示", "自定义代理请先填写地址，或点上方预设 / 自动检测")
                return
            try:
                addr_url(pol)
            except Exception as e:
                QMessageBox.warning(self, "地址有问题", str(e))
                return
        overseas = self.le_overseas.text().strip()
        domestic = self.le_domestic.text().strip()
        self.btn_verify.setEnabled(False)
        self.btn_verify.setText("验证中…")
        self.chip_test.set_state("验证中…", "#E0A33E")
        self.lab_verdict.setText("正在建立连接、比对出口 IP…")
        log(f"开始验证：{policy_summary(pol)} → 海外 {overseas} / 国内 {domestic}", "info")
        self._verify_thread = VerifyThread(pol, overseas, domestic, self._verify_timeout())
        self._verify_thread.sig_done.connect(self.on_verify_done)
        self._verify_thread.start()

    def on_verify_done(self, res: dict):
        self.btn_verify.setEnabled(True)
        self.btn_verify.setText("开始验证")
        self._last_verify = res
        self.lab_direct_ip.setText(res.get("direct_ip") or "获取失败")
        self.lab_proxy_ip.setText(res.get("proxy_ip") or ("直连（无代理）" if
                                                          not (res.get("overseas") or {}).get("proxies") else "获取失败"))

        ov = res.get("overseas") or {}
        dm = res.get("domestic") or {}
        for lab, data in ((self.lab_overseas, ov), (self.lab_domestic, dm)):
            if data.get("ok"):
                lab.setText(f"可达 HTTP {data.get('code')} / {data.get('ms')}ms")
                lab.setStyleSheet("color:#5BD08B;font-weight:600;")
            else:
                lab.setText(f"不可达 [{data.get('stage')}] {data.get('detail') or ''}")
                lab.setStyleSheet("color:#FF6B6B;font-weight:600;")

        level = res.get("level", "error")
        color = LEVEL_COLORS.get(level, "#9AA6BA")
        verdict = res.get("verdict", "")
        if res.get("ok"):
            verdict = "✔ " + verdict
            if (res.get("domestic") or {}).get("ok") is False:
                verdict += "（注意：国内站点没通，可能上游代理规则把国内流量也代理了）"
        else:
            verdict = "✘ " + verdict
        self.lab_verdict.setText(verdict)
        self.lab_verdict.setStyleSheet(
            f"QLabel#Verdict{{background:#10141C;border:1px solid {color}66;"
            f"border-left:3px solid {color};border-radius:10px;padding:8px 10px;"
            f"color:{color};font-size:12px;}}"
        )
        self.chip_test.set_state("生效" if res.get("ok") else "未生效", color, verdict)
        log(f"验证结果：{verdict}", level)
        if ov.get("exit_ip"):
            log(f"海外探测出口：{ov['exit_ip']}", "info")
        self.refresh_system_status()

    # ==================== 使用指南 ====================
    def open_guide_page(self):
        """在 127.0.0.1 起本地网页服务，用默认浏览器打开使用指南"""
        if _open_guide is None:
            QMessageBox.warning(
                self, "找不到 guide_site.py",
                "请把 guide_site.py 放到与 page_proxy.py 同一目录（G:\\the location of software）")
            log("使用指南：缺少 guide_site.py", "error")
            return
        url = _open_guide()
        if url:
            log(f"使用指南已打开：{url}", "ok")
        else:
            QMessageBox.warning(self, "启动失败", "使用指南服务起不来（端口被占或被系统拦截）")
            log("使用指南：本地服务启动失败", "error")

    # ==================== 本地桥 ====================
    def _bridge_upstream(self) -> dict:
        pol = self.current_policy()
        p = parse_addr(pol["addr"], pol["proto"], pol["user"], pol["pwd"])
        return {"proto": p["proto"], "host": p["host"], "port": p["port"],
                "user": p["user"], "pwd": p["pwd"]}

    def ensure_bridge(self) -> tuple[bool, str]:
        b = shared_bridge()
        if b and b.running:
            self._bridge = b
            return True, f"桥已在 127.0.0.1:{b.port} 运行"
        up = self._bridge_upstream()
        if not up["host"] or not up["port"]:
            return False, "先填代理地址（如 127.0.0.1:10808）"
        self._bridge = get_shared_bridge(up)
        ok, msg = self._bridge.start()
        self.refresh_bridge_state()
        log(msg, "ok" if ok else "error")
        return ok, msg

    def start_bridge(self):
        if self.cb_mode.currentData() != "custom":
            QMessageBox.warning(self, "提示", "先把使用方式切成「自定义代理」，并填好地址")
            return
        ok, msg = self.ensure_bridge()
        if not ok:
            QMessageBox.critical(self, "启动失败", msg)
        else:
            self.chip_bridge.set_state(f"127.0.0.1:{self._bridge.port} 运行中", "#5BD08B")

    def stop_bridge(self):
        b = shared_bridge()
        if not b:
            return
        b.stop()
        log("本地 HTTP 桥已停止", "info")
        self.refresh_bridge_state()

    # ==================== 系统代理 ====================
    def save_custom(self):
        cfg = load_config()
        pol = self.current_policy()
        cfg["global_custom_proxy"] = pol
        cfg["verify_targets"] = {
            "overseas": self.le_overseas.text().strip() or DEFAULT_OVERSEAS,
            "domestic": self.le_domestic.text().strip() or DEFAULT_DOMESTIC,
        }
        if save_config(cfg):
            log(f"配置已保存：{policy_summary(pol)}", "ok")
            self.chip_test.set_state("配置已保存", "#5BD08B")
        else:
            log("配置保存失败（config.json 不可写）", "error")
            QMessageBox.critical(self, "失败", "config.json 写入失败")

    def _save_backup(self, backup: dict):
        cfg = load_config()
        cfg["sys_proxy_backup"] = backup
        save_config(cfg)
        log(f"已备份原系统代理：enable={backup.get('enable')} server={backup.get('raw') or '空'}", "info")

    def apply_proxy(self):
        pol = self.current_policy()
        protos = self.selected_protocols()
        if not protos:
            QMessageBox.warning(self, "提示", "至少要勾选一个要写入的协议（HTTP / HTTPS / FTP / SOCKS）")
            return
        need_bridge = (pol["mode"] == "custom" and pol["proto"].startswith("socks")
                       and any(k in protos for k in ("http", "https", "ftp")))
        bridge_port = None
        if need_bridge:
            ok, msg = self.ensure_bridge()
            if ok:
                bridge_port = self._bridge.port
            else:
                log(f"本地桥没起来：{msg}，本次只写 socks= 条目（仅浏览器可用）", "warn")
        ok, msg = apply_policy_to_system(pol, save_backup_cb=self._save_backup,
                                         bridge_port=bridge_port, protocols=protos)
        if ok:
            log(f"已应用到系统代理：{msg}", "ok")
            QMessageBox.information(self, "已应用", msg)
        else:
            log(f"应用失败：{msg}", "error")
            QMessageBox.critical(self, "失败", msg)
        self.refresh_system_status()
        self.refresh_bridge_state()

    def disable_proxy(self):
        backup = read_system_proxy()
        self._save_backup({"enable": backup["enable"], "raw": backup["raw"], "bypass": backup["bypass"]})
        ok, msg = disable_windows_proxy()
        if ok:
            log("系统代理已关闭（直连）", "ok")
            QMessageBox.information(self, "完成", "系统代理已关闭")
        else:
            log(f"关闭失败：{msg}", "error")
        self.refresh_system_status()

    def restore_backup(self):
        backup = load_config().get("sys_proxy_backup") or {}
        if not backup:
            QMessageBox.warning(self, "提示", "没有备份记录")
            return
        ok, msg = restore_system_proxy(backup)
        if ok:
            log("已恢复上次系统代理", "ok")
            QMessageBox.information(self, "完成", "已恢复上次系统代理")
        else:
            log(f"恢复失败：{msg}", "error")
        self.refresh_system_status()

    def clear_proxy(self):
        backup = read_system_proxy()
        self._save_backup({"enable": backup["enable"], "raw": backup["raw"], "bypass": backup["bypass"]})
        ok, msg = clear_windows_proxy()
        if ok:
            log("系统代理已清空（注册表 ProxyServer / Override 置空）", "ok")
        else:
            log(f"清空失败：{msg}", "error")
        self.refresh_system_status()

    # ==================== 日志 ====================
    def _append_log(self, level: str, text: str):
        color = LEVEL_COLORS.get(level, "#9AA6BA")
        ts = QDateTime.currentDateTime().toString("HH:mm:ss")
        self.log_view.append(
            f'<span style="color:#5A6478">[{ts}]</span> '
            f'<span style="color:{color}">{text}</span>'
        )
        self.log_view.moveCursor(QTextCursor.End)
        if self.log_view.document().blockCount() > 400:
            cur = self.log_view.textCursor()
            cur.movePosition(QTextCursor.Start)
            cur.select(QTextCursor.BlockUnderCursor)
            cur.removeSelectedText()

    def _copy_log(self):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self.log_view.toPlainText())
        log("日志已复制到剪贴板", "info")
