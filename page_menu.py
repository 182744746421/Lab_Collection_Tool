# -*- coding: utf-8 -*-
"""靶场导航页。

- 菜单 / 列表 / 详情三屏，含「其他靶场」自定义增删改
- 本地靶场一键配置：一键起环境 → 打开浏览器 → 关闭后自动还原（引擎在 core/local_lab.py）
- 配色走 core/theme 的调色板，浅色/深色切换即时生效；页头固定深色条，不跟主题变
"""
from __future__ import annotations

import json
import os

from PySide6.QtCore import Qt, QUrl, Signal, QSize, QByteArray, QTimer
from PySide6.QtGui import QAction, QDesktopServices, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QPushButton, QStackedWidget, QTextBrowser, QTextEdit,
                               QToolButton, QVBoxLayout, QWidget)

from core import dialogs
from core.config import app_dir

CUSTOM_FILE = app_dir() / "custom_target.json"


# ---------------------------------------------------------------- 图标
def svg_to_icon(svg_str: str, size=(28, 28)) -> QIcon:
    renderer = QSvgRenderer(QByteArray(svg_str.encode("utf-8")))
    pix = QPixmap(*size)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()
    return QIcon(pix)


SVG_CN = """
<svg width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
<path d="M12 2L3 5V11C3 16.55 6.84 21.74 12 23C17.16 21.74 21 16.55 21 11V5L12 2Z" stroke="#86c993" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
</svg>
"""
SVG_EN = """
<svg width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
<circle cx="12" cy="12" r="9" stroke="#82b8e6" stroke-width="2" />
<path d="M12 3C14.67 5.67 16 8.67 16 12C16 15.33 14.67 18.33 12 21" stroke="#82b8e6" stroke-width="2" />
<path d="M3 12H21" stroke="#82b8e6" stroke-width="2" />
</svg>
"""
SVG_LOCAL = """
<svg width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
<rect x="3" y="4" width="18" height="14" rx="2" stroke="#d4a26a" stroke-width="2"/>
<path d="M8 20H16" stroke="#d4a26a" stroke-width="2" stroke-linecap="round"/>
</svg>
"""

# ---------------------------------------------------------------- 数据
RANGE_DATA = {
    "国内靶场": {
        "subtitle": "国内普通网络可直接访问（8 个）",
        "items": [
            {"name": "攻防世界 XCTF", "url": "https://adworld.xctf.org.cn/", "difficulty": "入门", "content": "全网最适合新手入门的综合 CTF 靶场，题目覆盖Web、Pwn、Crypto、Misc等方向，配套大量教程，适合零基础入门。"},
            {"name": "CTFSHOW", "url": "https://ctf.show/", "difficulty": "中等", "content": "主打 Web 安全漏洞实战练习，题目按难度梯度划分，更新速度快，适合系统学习Web漏洞。"},
            {"name": "BUUCTF", "url": "https://buuoj.cn/", "difficulty": "中等", "content": "专注 CTF 历年赛事真题复现，汇集大量国内外CTF真题，适合刷真题、备战比赛。"},
            {"name": "Bugku CTF", "url": "https://ctf.bugku.com/", "difficulty": "入门", "content": "入门门槛极低的综合靶场，题目简单友好，适合刚接触CTF的新手练手。"},
            {"name": "CTFHub", "url": "https://www.ctfhub.com/", "difficulty": "入门", "content": "模块化体系化学习平台，按漏洞类型分类，适合定向学习某一类漏洞。"},
            {"name": "NSSCTF", "url": "https://www.nssctf.cn/", "difficulty": "中等", "content": "国内主流 CTF 社区靶场，有大量原创题目，社区氛围活跃。"},
            {"name": "VulnStack 红日靶场", "url": "http://vulnstack.qiyuanxuetang.net/vuln/", "difficulty": "高阶", "content": "专注内网渗透与红队实战，多台机器组成内网环境，学习横向移动、权限维持等红队技术。"},
            {"name": "玄域靶场", "url": "https://www.shangsec.com/#/", "difficulty": "中等", "content": "涵盖 Web 安全、APP 逆向、接口安全等场景，偏向企业实战场景。"},
        ],
    },
    "国外靶场": {
        "subtitle": "国内常规网络无法直连（7 个，需代理访问）",
        "items": [
            {"name": "PortSwigger Web Security Academy", "url": "https://portswigger.net/web-security", "difficulty": "中等", "content": "全球 Web 安全标杆教学靶场，由BurpSuite厂商出品，覆盖几乎所有主流Web漏洞，理论+实操结合。"},
            {"name": "TryHackMe", "url": "https://tryhackme.com/", "difficulty": "入门", "content": "沉浸式引导式学习平台，房间式靶机，图文引导，适合入门渗透测试。"},
            {"name": "Hack The Box", "url": "https://www.hackthebox.com/", "difficulty": "高阶", "content": "国际顶级实战渗透靶场，靶机贴近真实服务器，难度偏高，适合进阶渗透学习者。"},
            {"name": "picoCTF", "url": "https://picoctf.org/", "difficulty": "入门", "content": "面向初学者的国际公益 CTF 靶场，题目趣味强，适合新手接触CTF。"},
            {"name": "OverTheWire", "url": "https://overthewire.org/", "difficulty": "入门", "content": "主打 Linux 安全基础训练，以命令行闯关形式，锻炼Linux基础与系统安全。"},
            {"name": "PentesterLab", "url": "https://pentesterlab.com/", "difficulty": "中等", "content": "聚焦真实 CVE 漏洞复现与代码审计，适合学习真实漏洞利用。"},
            {"name": "Hacker101 CTF", "url": "https://ctf.hacker101.com/", "difficulty": "中等", "content": "偏向漏洞赏金挖洞方向，适合学习赏金猎人思路。"},
        ],
    },
    "本地靶场": {
        "subtitle": "需本地搭建环境运行（可一键配置，退出后自动还原）",
        "items": [
            {"name": "DVWA", "url": "http://127.0.0.1/dvwa/", "difficulty": "入门", "lab": "dvwa",
             "content": "OWASP Top10 全套漏洞靶场，分 Low / Medium / High 难度，覆盖 SQL 注入、XSS、文件上传、命令注入等。"},
            {"name": "Pikachu（皮卡丘）", "url": "http://127.0.0.1/pikachu/", "difficulty": "入门", "lab": "pikachu",
             "content": "中文界面，漏洞种类更全：越权、SSRF、反序列化、XXE、SQL 注入、XSS 等。"},
            {"name": "SQLi-Labs", "url": "http://127.0.0.1/sqlilabs/", "difficulty": "中等", "lab": "sqli",
             "content": "专攻 SQL 注入，共 65 关，从基础注入到盲注、堆叠注入。"},
            {"name": "Upload-Labs", "url": "http://127.0.0.1/upload-labs/", "difficulty": "中等", "lab": "upload",
             "content": "21 关，只练文件上传漏洞。"},
            {"name": "XSS-Labs", "url": "http://127.0.0.1/xss-labs/", "difficulty": "中等", "lab": "xss",
             "content": "专门练习 XSS 跨站脚本，分反射型、存储型、DOM 型。"},
            {"name": "OWASP Juice Shop", "url": "http://127.0.0.1:3000/", "difficulty": "中等", "lab": "juice",
             "content": "现代化前端综合靶场，模拟商城站点，覆盖 JS、前端及多种现代漏洞。"},
        ],
    },
    "其他靶场": {
        "subtitle": "自定义靶场，可自行添加修改（填了启动命令也能一键启动）",
        "items": [],
    },
}


# ---------------------------------------------------------------- 样式
def page_qss(c: dict) -> str:
    return f"""/* themed */
QWidget#PageMenu {{ background: {c['page']}; }}
QLabel#PageHint {{ color: {c['muted']}; font-size: 13px; background: transparent; }}
QLabel#EmptyTip {{ color: {c['muted']}; font-size: 14px; }}
QLineEdit#SearchEdit {{
    background: {c['field']}; border: 1px solid {c['border']};
    border-radius: 10px; padding: 10px 14px; color: {c['text']};
    font-size: 14px; selection-background-color: {c['accent']};
}}
QLineEdit#SearchEdit:focus {{ border: 1px solid {c['accent2']}; }}
QPushButton#MenuButton {{
    font-size: 16px; font-weight: 600; color: {c['text']}; text-align: left;
    padding: 22px 28px; background: {c['card']}; border: 1px solid {c['border']};
    border-radius: 14px;
}}
QPushButton#MenuButton:hover {{ border: 1px solid {c['accent2']}; background: {c['card2']}; }}
QPushButton#MenuButton:pressed {{ background: {c['field']}; }}
QPushButton#BackButton {{
    font-size: 14px; font-weight: 600; color: #7A9BFF; background: transparent;
    border: none; padding: 6px 10px;
}}
QPushButton#BackButton:hover {{ color: #A5BCFF; }}
QListWidget {{
    background: {c['card']}; border: 1px solid {c['border']}; border-radius: 14px;
    padding: 10px; outline: none; font-size: 15px; color: {c['text']};
}}
QListWidget::item {{ padding: 0; border-radius: 10px; color: {c['text2']}; }}
QListWidget::item:hover {{ background: {c['card2']}; }}
QListWidget::item:selected {{ background: {c['accent']}; color: {c['accent_text']}; }}
QScrollBar:vertical {{ width: 8px; background: transparent; margin: 0; }}
QScrollBar::handle:vertical {{ background: {c['border2']}; border-radius: 4px; min-height: 20px; }}
QScrollBar::handle:vertical:hover {{ background: {c['accent2']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QTextBrowser {{
    background: {c['card']}; border: 1px solid {c['border']}; border-radius: 14px;
    padding: 22px; font-size: 15px; color: {c['text']};
    selection-background-color: {c['accent']};
}}
QPushButton#PrimaryButton {{
    font-size: 14px; font-weight: 700; color: {c['accent_text']};
    background: {c['accent']}; border: none; border-radius: 10px; padding: 12px 20px;
}}
QPushButton#PrimaryButton:hover {{ background: {c['accent2']}; }}
QPushButton#PrimaryButton:disabled {{ background: {c['border']}; color: {c['muted']}; }}
QPushButton#SecondaryButton {{
    font-size: 14px; font-weight: 600; color: {c['text']};
    background: {c['field']}; border: 1px solid {c['border']}; border-radius: 10px;
    padding: 12px 20px;
}}
QPushButton#SecondaryButton:hover {{ border-color: {c['accent2']}; }}
QPushButton#SecondaryButton:disabled {{ color: {c['muted']}; }}
QLabel#LabStatus {{ font-size: 13px; color: {c['muted']}; background: transparent; }}
QLabel#EnvHint {{ font-size: 12px; color: {c['muted']}; background: transparent; }}
QLabel#EnvLog {{ font-size: 11px; color: {c['muted']}; background: transparent; }}
QLabel#EnvLinks {{ font-size: 11px; color: {c['muted']}; background: transparent; }}
QPushButton#EnvButton {{
    font-size: 12px; font-weight: 600; color: {c['text']};
    background: {c['field']}; border: 1px solid {c['border2']}; border-radius: 8px;
    padding: 0 12px;
}}
QPushButton#EnvButton:hover {{ border-color: {c['accent2']}; color: {c['text']}; }}
QPushButton#EnvButton:pressed {{ background: {c['card2']}; }}
QPushButton#EnvButton:disabled {{ color: {c['muted']}; border-color: {c['border']}; }}
"""


def _nav_qss() -> str:
    from core import theme as T
    return T.fixed_qss(f"""
QFrame#NavBar {{ background: {T.CHROME_BG}; border-bottom: 1px solid {T.CHROME_LINE}; }}
QLabel#NavTitle {{ color: {T.CHROME_TITLE}; font-size: 17px; font-weight: 700; letter-spacing: 0.5px; }}
QPushButton#BackButton {{ color: #7A9BFF; background: transparent; border: none; padding: 6px 10px; }}
QPushButton#BackButton:hover {{ color: #A5BCFF; }}
""")


def _arrow_url() -> str:
    """下拉箭头图标（QSS 只能用图片，缺了就写一个）"""
    p = app_dir() / "assets" / "chevron_down.svg"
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


# ---------------------------------------------------------------- 添加/编辑靶场弹窗
class AddTargetDialog(QDialog):
    """添加 / 编辑自定义靶场：无边框圆角卡片，字段带说明，本地服务可填启动命令。"""

    def __init__(self, data=None, parent=None):
        super().__init__(parent)
        from core import theme as T
        c = T.palette()
        self._c = c
        self.data = data
        self._drag_at = None
        self._result: dict = {}

        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setModal(True)
        self.setObjectName("AddRoot")
        self.setWindowTitle("添加靶场" if data is None else "编辑靶场")
        self.setMinimumWidth(520)
        self.setStyleSheet(T.fixed_qss("QDialog#AddRoot { background: transparent; }"))

        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 18, 18, 18)

        card = QFrame()
        card.setObjectName("AddCard")
        card.setStyleSheet(T.fixed_qss(f"""
QFrame#AddCard {{ background: {c['card']}; border: 1px solid {c['border']}; border-radius: 14px; }}
QLabel {{ color: {c['text']}; background: transparent; }}
QLabel#DlgTitle {{ font-size: 15px; font-weight: 700; }}
QLabel#DlgSub {{ color: {c['muted']}; font-size: 12px; }}
QLabel#FieldLabel {{ color: {c['text2']}; font-size: 12px; }}
QLabel#ErrTip {{ color: {c['error']}; font-size: 12px; }}
QLabel#SectionTip {{ color: {c['muted']}; font-size: 12px; }}
QLineEdit, QComboBox, QTextEdit {{
    background: {c['field']}; color: {c['text']}; border: 1px solid {c['border']};
    border-radius: 9px; padding: 8px 10px; font-size: 13px;
    selection-background-color: {c['accent']};
}}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus {{ border: 1px solid {c['accent2']}; }}
QComboBox QAbstractItemView {{ background: {c['card']}; color: {c['text']}; border: 1px solid {c['border']}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox::down-arrow {{ image: url("{_arrow_url()}"); width: 11px; height: 7px; }}
QPushButton#DlgPrimary {{
    background: {c['accent']}; color: {c['accent_text']}; border: none;
    border-radius: 9px; font-size: 13px; font-weight: 600; padding: 9px 22px;
}}
QPushButton#DlgPrimary:hover {{ background: {c['accent2']}; }}
QPushButton#DlgGhost {{
    background: {c['field']}; color: {c['text2']}; border: 1px solid {c['border2']};
    border-radius: 9px; font-size: 13px; padding: 9px 18px;
}}
QPushButton#DlgGhost:hover {{ border-color: {c['accent2']}; color: {c['text']}; }}
QToolButton {{ background: transparent; border: none; color: {c['muted']}; font-size: 15px; }}
QToolButton:hover {{ color: {c['error']}; }}
QFrame#HLine {{ background: {c['border']}; border: none; }}
"""))
        outer.addWidget(card)

        body = QVBoxLayout(card)
        body.setContentsMargins(20, 16, 18, 16)
        body.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(8)
        title = QLabel("添加靶场" if data is None else "编辑靶场")
        title.setObjectName("DlgTitle")
        head.addWidget(title)
        head.addStretch()
        close_btn = QToolButton()
        close_btn.setText("×")
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.clicked.connect(self.reject)
        head.addWidget(close_btn)
        body.addLayout(head)

        sub = QLabel("名称和链接必填；本地靶场可以顺手填启动命令，之后在详情页一键起环境。")
        sub.setObjectName("DlgSub")
        sub.setWordWrap(True)
        body.addWidget(sub)

        line = QFrame()
        line.setObjectName("HLine")
        line.setFixedHeight(1)
        body.addWidget(line)

        def field(label: str, widget, hint: str = "") -> None:
            lab = QLabel(label)
            lab.setObjectName("FieldLabel")
            body.addWidget(lab)
            body.addWidget(widget)
            if hint:
                h = QLabel(hint)
                h.setObjectName("SectionTip")
                h.setWordWrap(True)
                body.addWidget(h)

        self.ed_name = QLineEdit()
        self.ed_name.setPlaceholderText("例如：我的 DVWA 靶场")
        field("名称", self.ed_name)

        self.ed_url = QLineEdit()
        self.ed_url.setPlaceholderText("http://127.0.0.1:8080/ 或 https://…")
        field("链接", self.ed_url)

        self.cb_diff = QComboBox()
        self.cb_diff.addItems(["入门", "中等", "高阶", "自定义"])
        field("难度", self.cb_diff)

        self.ed_content = QTextEdit()
        self.ed_content.setPlaceholderText("一句话说明这个靶场练什么（可留空）")
        self.ed_content.setFixedHeight(74)
        field("介绍", self.ed_content)

        sec = QLabel("本地服务（可选）——填了就能一键启动 / 退出自动还原")
        sec.setObjectName("FieldLabel")
        body.addWidget(sec)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.ed_port = QLineEdit()
        self.ed_port.setPlaceholderText("端口，如 8080")
        self.ed_port.setFixedWidth(120)
        self.ed_start = QLineEdit()
        self.ed_start.setPlaceholderText("启动命令，如 php -S 127.0.0.1:8080 -t D:\\labs\\dvwa")
        self.ed_stop = QLineEdit()
        self.ed_stop.setPlaceholderText("停止命令（可留空，默认结束进程）")
        body.addWidget(self.ed_start)
        row.addWidget(self.ed_port, 0)
        row.addWidget(self.ed_stop, 1)
        body.addLayout(row)

        self.err = QLabel("")
        self.err.setObjectName("ErrTip")
        self.err.setWordWrap(True)
        self.err.hide()
        body.addWidget(self.err)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel = QPushButton("取消")
        cancel.setObjectName("DlgGhost")
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        ok = QPushButton("保存")
        ok.setObjectName("DlgPrimary")
        ok.setCursor(Qt.PointingHandCursor)
        ok.setDefault(True)
        ok.clicked.connect(self._on_ok)
        btns.addWidget(cancel)
        btns.addWidget(ok)
        body.addLayout(btns)

        if data:
            self.ed_name.setText(data.get("name", ""))
            self.ed_url.setText(data.get("url", ""))
            idx = self.cb_diff.findText(data.get("difficulty", ""))
            if idx >= 0:
                self.cb_diff.setCurrentIndex(idx)
            else:
                self.cb_diff.setCurrentText("自定义")
            self.ed_content.setText(data.get("content", ""))
            if data.get("port"):
                self.ed_port.setText(str(data["port"]))
            self.ed_start.setText(data.get("start_cmd", "") or "")
            self.ed_stop.setText(data.get("stop_cmd", "") or "")

        self.adjustSize()

    # ---- 交互
    def paintEvent(self, ev):  # noqa: N802
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QPainterPath
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        card = QRectF(self.rect()).adjusted(18.0, 18.0, -18.0, -18.0)
        for i in range(12, 0, -1):
            spread = i * 0.55
            rect = QRectF(card.left() - spread, card.top() - spread + i * 0.5,
                          card.width() + spread * 2, card.height() + spread * 2)
            outer = QPainterPath()
            outer.addRoundedRect(rect, 14.0 + spread * 0.7, 14.0 + spread * 0.7)
            inner = QPainterPath()
            inner.addRoundedRect(card, 14.0, 14.0)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, int(6 + 24 * (1 - i / 12.0))))
            p.drawPath(outer.subtracted(inner))
        p.end()
        super().paintEvent(ev)

    def mousePressEvent(self, ev):  # noqa: N802
        if ev.button() == Qt.LeftButton:
            self._drag_at = ev.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(ev)

    def mouseMoveEvent(self, ev):  # noqa: N802
        if self._drag_at is not None and ev.buttons() & Qt.LeftButton:
            self.move(ev.globalPosition().toPoint() - self._drag_at)
            return
        super().mouseMoveEvent(ev)

    def mouseReleaseEvent(self, ev):  # noqa: N802
        self._drag_at = None
        super().mouseReleaseEvent(ev)

    def showEvent(self, ev):  # noqa: N802
        super().showEvent(ev)
        par = self.parentWidget()
        if par is not None:
            geo = par.window().frameGeometry()
            self.move(max(geo.center().x() - self.width() // 2, 0),
                      max(geo.center().y() - self.height() // 2, 0))

    def _fail(self, text: str) -> None:
        self.err.setText(text)
        self.err.show()
        self.adjustSize()

    def _on_ok(self) -> None:
        name = self.ed_name.text().strip()
        url = self.ed_url.text().strip()
        if not name:
            self._fail("名称不能为空。")
            return
        if not url:
            self._fail("链接不能为空，例如 http://127.0.0.1:8080/")
            return
        if not (url.startswith("http://") or url.startswith("https://")):
            self._fail("链接要以 http:// 或 https:// 开头。")
            return
        port_text = self.ed_port.text().strip()
        if port_text and not port_text.isdigit():
            self._fail("端口要填数字，例如 8080。")
            return
        self._result = {
            "name": name,
            "url": url,
            "difficulty": self.cb_diff.currentText(),
            "content": self.ed_content.toPlainText().strip(),
            "port": int(port_text) if port_text else 0,
            "start_cmd": self.ed_start.text().strip(),
            "stop_cmd": self.ed_stop.text().strip(),
        }
        self.accept()

    def get_result(self) -> dict:
        return dict(self._result)


# ---------------------------------------------------------------- 页面
class PageMenu(QWidget):
    """靶场导航菜单页面，供主程序调用"""
    range_opened = Signal(str)
    env_log_sig = Signal(str)        # 后台检测线程 → 界面日志
    env_done_sig = Signal(object)    # 后台检测线程 → 检测结果 dict
    engine_done_sig = Signal(object) # WSL 装引擎线程 → (ok, message)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("PageMenu")
        self._env_log: list = []
        self._env_conclusion = ""
        self._env_detecting = False
        self._engine_busy = False
        self._opened_key = ""        # 本次启动已经开过浏览器了？防止重复弹第二个标签
        self.env_log_sig.connect(self._env_log_append)
        self.env_done_sig.connect(self._env_detect_done)
        self.engine_done_sig.connect(self._engine_install_done)
        self._history: list = []
        self._current_url = ""
        self._current_category_info = None
        self._current_item: dict | None = None
        self._recipe: dict | None = None
        # 打开靶场时的加载动画
        self._overlay = None
        self._pending_open = ""
        self._pending_err = ""

        self.diff_color_map = {
            "入门": "#5E8F73",
            "中等": "#B58A44",
            "高阶": "#8F5A54",
            "自定义": "#626280",
        }
        self.diff_order = {"入门": 0, "中等": 1, "高阶": 2, "自定义": 3}

        self.load_custom()
        self._apply_style()

        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        nav = QFrame()
        nav.setObjectName("NavBar")
        nav.setFixedHeight(56)
        nav_lay = QHBoxLayout(nav)
        nav_lay.setContentsMargins(12, 0, 16, 0)
        self.btn_back = QPushButton("← 返回")
        self.btn_back.setObjectName("BackButton")
        self.btn_back.setCursor(Qt.PointingHandCursor)
        self.btn_back.clicked.connect(self.go_back)
        self.btn_back.setVisible(False)
        self.lab_title = QLabel("靶场导航")
        self.lab_title.setObjectName("NavTitle")
        nav_lay.addWidget(self.btn_back)
        nav_lay.addWidget(self.lab_title)
        nav_lay.addStretch()
        nav.setStyleSheet(_nav_qss())
        root_lay.addWidget(nav)

        self.stack = QStackedWidget()
        root_lay.addWidget(self.stack)
        self.stack.addWidget(self._build_home_page())     # 0
        self.stack.addWidget(self._build_list_page())     # 1
        self.stack.addWidget(self._build_detail_page())   # 2

        try:
            from core import theme as T
            T.register_restyler(self)
        except Exception:
            pass

    # ------------------------------------------------------------ 主题
    def _apply_style(self) -> None:
        from core import theme as T
        self.setStyleSheet(page_qss(T.palette()))

    def apply_theme(self) -> None:
        self._apply_style()
        # 列表行是内联样式的控件，重建一遍最稳（保留当前搜索词）
        if self.stack.currentIndex() == 1 and self._current_category_info:
            kw = self.search_edit.text().strip()
            if kw:
                self._on_search_text_change(kw)
            else:
                self._render_list(self._current_category_info["items"], keep_empty=False)

    def _nav_qss(self) -> str:
        return _nav_qss()

    # ------------------------------------------------------------ 持久化
    def load_custom(self) -> None:
        try:
            if os.path.exists(CUSTOM_FILE):
                with open(CUSTOM_FILE, "r", encoding="utf-8") as f:
                    RANGE_DATA["其他靶场"]["items"] = json.load(f) or []
        except Exception as e:
            print("加载自定义靶场失败", e)

    def save_custom(self) -> None:
        try:
            with open(CUSTOM_FILE, "w", encoding="utf-8") as f:
                json.dump(RANGE_DATA["其他靶场"]["items"], f, ensure_ascii=False, indent=2)
        except Exception as e:
            print("保存自定义靶场失败", e)

    # ------------------------------------------------------------ 首页
    def _build_home_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(40, 36, 40, 36)
        lay.setSpacing(18)

        self.menu_buttons = {}
        icon_map = {
            "国内靶场": svg_to_icon(SVG_CN),
            "国外靶场": svg_to_icon(SVG_EN),
            "本地靶场": svg_to_icon(SVG_LOCAL),
        }
        for category, info in RANGE_DATA.items():
            btn = QPushButton()
            btn.setText(f"{category}\n共 {len(info['items'])} 个靶场")
            btn.setObjectName("MenuButton")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setMinimumHeight(72)
            if category in icon_map:
                btn.setIcon(icon_map[category])
                btn.setIconSize(QSize(28, 28))
            btn.clicked.connect(lambda checked=False, cc=category: self.show_list(cc))
            lay.addWidget(btn)
            self.menu_buttons[category] = btn

        lay.addStretch()
        hint = QLabel("提示：国外靶场需自备网络代理环境；本地靶场可一键起环境，退出后自动还原。仅用于合法授权的安全学习。")
        hint.setObjectName("PageHint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        return page

    # ------------------------------------------------------------ 列表页
    def _build_list_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(40, 20, 40, 28)
        lay.setSpacing(12)

        self.lab_list_sub = QLabel()
        self.lab_list_sub.setObjectName("PageHint")
        lay.addWidget(self.lab_list_sub)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.search_edit = QLineEdit()
        self.search_edit.setObjectName("SearchEdit")
        self.search_edit.setPlaceholderText("🔍 搜索靶场名称...")
        self.search_edit.textChanged.connect(self._on_search_text_change)
        row.addWidget(self.search_edit, 1)

        self.btn_add = QPushButton("＋ 添加靶场")
        self.btn_add.setObjectName("PrimaryButton")
        self.btn_add.setCursor(Qt.PointingHandCursor)
        self.btn_add.clicked.connect(self.add_target)
        self.btn_add.setFixedHeight(42)
        self.btn_add.hide()
        row.addWidget(self.btn_add, 0)
        lay.addLayout(row)

        self.list_widget = QListWidget()
        self.list_widget.setCursor(Qt.PointingHandCursor)
        self.list_widget.itemClicked.connect(self._on_item_clicked)
        self.list_widget.setContextMenuPolicy(Qt.ActionsContextMenu)
        self.action_edit = QAction("编辑", self)
        self.action_del = QAction("删除", self)
        self.action_edit.triggered.connect(self.edit_target)
        self.action_del.triggered.connect(self.del_target)
        self.list_widget.addAction(self.action_edit)
        self.list_widget.addAction(self.action_del)
        lay.addWidget(self.list_widget, 1)

        self.empty_tip = QLabel("没有找到匹配的靶场")
        self.empty_tip.setObjectName("EmptyTip")
        self.empty_tip.setAlignment(Qt.AlignCenter)
        self.empty_tip.setWordWrap(True)
        self.empty_tip.hide()
        lay.addWidget(self.empty_tip)
        return page

    # ------------------------------------------------------------ 详情页
    def _build_detail_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(40, 20, 40, 28)
        lay.setSpacing(12)

        self.detail_view = QTextBrowser()
        self.detail_view.setOpenExternalLinks(False)
        lay.addWidget(self.detail_view, 1)

        self.lab_status = QLabel("")
        self.lab_status.setObjectName("LabStatus")
        self.lab_status.setWordWrap(True)
        self.lab_status.hide()
        lay.addWidget(self.lab_status)

        # ---- 环境下载区（只在本地靶场显示）：没装 Docker/PHP 时给一键下载
        self.env_box = QWidget()
        env_lay = QVBoxLayout(self.env_box)
        env_lay.setContentsMargins(0, 0, 0, 0)
        env_lay.setSpacing(6)

        self.env_hint = QLabel("")
        self.env_hint.setObjectName("EnvHint")
        self.env_hint.setWordWrap(True)
        self.env_hint.setTextFormat(Qt.RichText)
        self.env_hint.setTextInteractionFlags(Qt.TextBrowserInteraction)
        self.env_hint.setOpenExternalLinks(True)
        env_lay.addWidget(self.env_hint)

        env_row = QGridLayout()
        env_row.setHorizontalSpacing(8)
        env_row.setVerticalSpacing(2)
        env_row.setContentsMargins(0, 0, 0, 0)
        self.btn_dl_docker = QPushButton("一键安装 Docker Engine（WSL2）")
        self.btn_php = QPushButton("一键安装 PHP 运行时")
        self.btn_src = QPushButton("一键下载靶场源码")
        self.btn_env_refresh = QPushButton("重新检测")
        for i, b in enumerate((self.btn_dl_docker, self.btn_php, self.btn_src, self.btn_env_refresh)):
            b.setObjectName("EnvButton")
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(32)
            env_row.addWidget(b, 0, i)

        # 官网下载地址：常显在两个按钮正下方（国内没有安装包镜像时，用户能自己去官网下）
        self.lbl_page_docker = QLabel("")
        self.lbl_page_php = QLabel("")
        for i, lb in enumerate((self.lbl_page_docker, self.lbl_page_php)):
            lb.setObjectName("EnvLinks")
            lb.setTextFormat(Qt.RichText)
            lb.setTextInteractionFlags(Qt.TextBrowserInteraction)
            lb.setOpenExternalLinks(True)
            lb.setToolTip("打不开软件里的下载时，点这里的地址用浏览器直接下")
            env_row.addWidget(lb, 1, i)
        env_row.setColumnStretch(4, 1)
        env_lay.addLayout(env_row)

        self.btn_dl_docker.clicked.connect(self._install_docker_engine)
        self.btn_php.clicked.connect(self._install_php)
        self.btn_src.clicked.connect(self._install_src)
        self.btn_env_refresh.clicked.connect(self._env_refresh_or_cancel)
        self.env_box.hide()
        lay.addWidget(self.env_box)

        from PySide6.QtCore import QTimer
        self._dl: dict = {}
        self._dl_timer = QTimer(self)
        self._dl_timer.setInterval(1000)
        self._dl_timer.timeout.connect(self._on_dl_tick)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        self.btn_stop_lab = QPushButton("退出靶场并还原")
        self.btn_stop_lab.setObjectName("SecondaryButton")
        self.btn_stop_lab.setCursor(Qt.PointingHandCursor)
        self.btn_stop_lab.clicked.connect(self._lab_stop)
        self.btn_stop_lab.hide()
        bottom.addWidget(self.btn_stop_lab)
        bottom.addStretch()

        self.btn_copy = QPushButton("复制链接")
        self.btn_copy.setObjectName("SecondaryButton")
        self.btn_copy.setCursor(Qt.PointingHandCursor)
        self.btn_copy.clicked.connect(self._copy_url_to_clipboard)
        bottom.addWidget(self.btn_copy)

        self.btn_lab = QPushButton("一键配置环境")
        self.btn_lab.setObjectName("PrimaryButton")
        self.btn_lab.setCursor(Qt.PointingHandCursor)
        self.btn_lab.clicked.connect(self._lab_start)
        self.btn_lab.hide()
        bottom.addWidget(self.btn_lab)

        self.btn_open = QPushButton("打开官网")
        self.btn_open.setObjectName("PrimaryButton")
        self.btn_open.setCursor(Qt.PointingHandCursor)
        self.btn_open.clicked.connect(self._open_current_url)
        bottom.addWidget(self.btn_open)
        lay.addLayout(bottom)

        try:
            from core import local_lab
            local_lab.manager().changed.connect(self._on_lab_changed)
        except Exception:
            pass
        return page

    # ------------------------------------------------------------ 导航
    def _goto(self, index: int, title: str, push: bool = True) -> None:
        if push:
            self._history.append((self.stack.currentIndex(), self.lab_title.text()))
        self.stack.setCurrentIndex(index)
        self.lab_title.setText(title)
        self.btn_back.setVisible(bool(self._history))
        if index == 1:
            self.search_edit.clear()

    def go_back(self) -> None:
        if not self._history:
            return
        index, title = self._history.pop()
        self.stack.setCurrentIndex(index)
        self.lab_title.setText(title)
        self.btn_back.setVisible(bool(self._history))

    # ------------------------------------------------------------ 列表渲染
    def _row_widget(self, item: dict) -> QWidget:
        from core import theme as T
        c = T.palette()
        w = QWidget()
        w.setStyleSheet(T.fixed_qss("background: transparent;"))
        w.setFixedHeight(48)
        lay = QHBoxLayout(w)
        lay.setContentsMargins(12, 0, 12, 0)
        lay.setSpacing(10)
        lay.setAlignment(Qt.AlignVCenter)

        name_label = QLabel(item["name"])
        name_label.setStyleSheet(T.fixed_qss(
            f"color: {c['text2']}; font-size: 15px; background: transparent;"))
        lay.addWidget(name_label, 0, Qt.AlignVCenter)

        if item.get("lab") or item.get("start_cmd"):
            tag_env = QLabel("本地")
            tag_env.setFixedHeight(20)
            tag_env.setStyleSheet(T.fixed_qss(
                f"color: {c['warn']}; border: 1px solid {c['warn']}; border-radius: 10px;"
                " padding: 0 8px; font-size: 11px; background: transparent;"))
            lay.addWidget(tag_env, 0, Qt.AlignVCenter)

        lay.addStretch()

        diff = item.get("difficulty") or ""
        if diff:
            tag_label = QLabel(diff)
            tag_label.setFixedHeight(22)
            base = self.diff_color_map.get(diff, "#888888")
            tag_label.setStyleSheet(T.fixed_qss(
                f"background: {base}; color: #000000; padding: 0 10px;"
                " border-radius: 11px; font-size: 13px; font-weight: bold;"))
            lay.addWidget(tag_label, 0, Qt.AlignVCenter)
        return w

    def _render_list(self, items: list, keep_empty: bool = True) -> None:
        self.list_widget.clear()
        if not keep_empty:
            self.empty_tip.hide()
        ordered = sorted(items, key=lambda x: self.diff_order.get(x.get("difficulty", ""), 99))
        for item in ordered:
            li = QListWidgetItem()
            li.setSizeHint(QSize(0, 50))
            li.setData(Qt.UserRole, item)
            self.list_widget.addItem(li)
            self.list_widget.setItemWidget(li, self._row_widget(item))

    def show_list(self, category: str) -> None:
        self.current_category_name = category
        info = RANGE_DATA[category]
        self._current_category_info = info
        self.empty_tip.hide()

        is_custom = category == "其他靶场"
        self.btn_add.setVisible(is_custom)
        self.action_edit.setVisible(is_custom)
        self.action_del.setVisible(is_custom)

        self._render_list(info["items"])
        if not info["items"]:
            self.empty_tip.setText("还没有自定义靶场 —— 点右上角「＋ 添加靶场」新建一个，"
                                   "填上启动命令就能一键起环境。")
            self.empty_tip.show()
        self.lab_list_sub.setText(info["subtitle"])
        self._goto(1, category)

    def add_target(self) -> None:
        dlg = AddTargetDialog(parent=self)
        if dlg.exec():
            d = dlg.get_result()
            RANGE_DATA["其他靶场"]["items"].append(d)
            self.save_custom()
            self.show_list("其他靶场")

    def edit_target(self) -> None:
        item = self.list_widget.currentItem()
        if not item:
            return
        data = item.data(Qt.UserRole)
        dlg = AddTargetDialog(data, parent=self)
        if dlg.exec():
            newd = dlg.get_result()
            lst = RANGE_DATA["其他靶场"]["items"]
            try:
                lst[lst.index(data)] = newd
            except ValueError:
                return
            self.save_custom()
            self.show_list("其他靶场")

    def del_target(self) -> None:
        item = self.list_widget.currentItem()
        if not item:
            return
        data = item.data(Qt.UserRole)
        if dialogs.ask(self, "确认删除", f"确定删除【{data['name']}】？"):
            RANGE_DATA["其他靶场"]["items"].remove(data)
            self.save_custom()
            self.show_list("其他靶场")

    def _on_search_text_change(self, keyword: str) -> None:
        if not self._current_category_info:
            return
        kw = keyword.lower().strip()
        matched = [i for i in self._current_category_info["items"]
                   if kw in i["name"].lower()]
        self._render_list(matched, keep_empty=False)
        self.empty_tip.setVisible(not matched)

    def _on_item_clicked(self, item) -> None:
        data = item.data(Qt.UserRole)
        if data:
            self.show_detail(data)

    # ------------------------------------------------------------ 详情
    def show_detail(self, data: dict) -> None:
        from core import theme as T
        from core import local_lab
        c = T.palette()
        self._current_item = data
        self._recipe = local_lab.build_recipe(data)

        html = f"""
        <h2 style="color:{c['text']};margin:0;font-size:20px;font-weight:bold;">{data['name']}</h2>
        <p style="color:{c['accent2']};font-size:14px;margin-top:2px;">{data['url']}</p>
        <hr style="border:none;border-top:1px solid {c['border']};margin:14px 0;">
        <p style="color:{c['text2']};line-height:2.0;font-size:15px;">{data.get('content','')}</p>
        """
        if self._recipe:
            tip = self._recipe.get("tips") or ""
            html += f"""
            <p style="margin-top:22px;color:{c['muted']};font-size:13px;line-height:1.9;">
            一键配置会依次：备份当前环境 → 启动容器/进程 → 打开浏览器；退出时自动还原到启动前。
            {"<br>" + tip if tip else ""}
            </p>"""
        self.detail_view.setHtml(html)

        self._current_url = data["url"]
        self.btn_lab.setVisible(bool(self._recipe))
        self.btn_open.setText("打开靶场" if self._recipe else "打开官网")
        self._set_role(self.btn_open, "SecondaryButton" if self._recipe else "PrimaryButton")

        st = local_lab.manager().status(data["name"]) if self._recipe else {"state": "idle"}
        self._sync_lab_buttons(st.get("state", "idle"), st.get("message", ""))

        is_builtin = (data.get("lab") in local_lab.LAB_RECIPES)
        show_env = bool(self._recipe) and is_builtin
        self.env_box.setVisible(show_env)
        if show_env:
            self._refresh_env()
        self._goto(2, "靶场详情")

    def _set_role(self, btn: QPushButton, object_name: str) -> None:
        """换按钮角色（主/次），靠 objectName 吃页面 QSS"""
        if btn.objectName() == object_name:
            return
        btn.setObjectName(object_name)
        btn.style().unpolish(btn)
        btn.style().polish(btn)

    def _sync_lab_buttons(self, state: str, message: str = "") -> None:
        from core import theme as T
        c = T.palette()
        if not self._recipe:
            self.lab_status.hide()
            self.btn_stop_lab.hide()
            return
        self.lab_status.show()
        running = state in ("running", "starting")
        self.btn_lab.setVisible(not running)
        self.btn_lab.setEnabled(state != "starting")
        self.btn_stop_lab.setVisible(running)
        self.btn_stop_lab.setEnabled(state == "running")
        if state == "starting":
            text, color = "准备中：备份 → 启动 → 打开…", c["warn"]
        elif state == "running":
            from core import local_lab
            run_url = local_lab.manager().url_of((self._current_item or {}).get("name", ""))
            text = (f"运行中：{run_url} · 关闭靶场或点「退出并还原」后，环境自动回到启动前"
                    if run_url else "运行中 · 关闭靶场或点「退出并还原」后，环境自动回到启动前")
            color = c["ok"]
        elif state == "failed":
            text, color = message.replace("\n\n", "  "), c["error"]
        else:
            text, color = "未启动", c["muted"]
        self.lab_status.setText(text)
        self.lab_status.setStyleSheet(T.fixed_qss(
            f"color: {color}; font-size: 13px; background: transparent;"))

    def _lab_start(self) -> None:
        if not self._recipe or not self._current_item:
            return
        from core import local_lab

        name = self._current_item["name"]
        st = local_lab.manager().status(name)
        state = st.get("state", "idle")
        self._opened_key = ""            # 用户主动点了一次，允许开一次浏览器

        ov = self._show_loading(name)
        if state == "running":                       # 已经跑着 → 直接连入
            self._pending_open = local_lab.manager().url_of(name) or self._current_url
            ov.set_stage("环境已在运行，正在连入…")
            QTimer.singleShot(1150, lambda: ov.finish(True, "已连入靶场"))
            return
        if state == "starting":                      # 后台已经在准备
            self._pending_open = self._current_url
            ov.set_stage("环境正在准备中，稍等一下…")
            return

        self._pending_open = self._current_url
        ov.set_stage("第 1/3 步：备份当前环境…")
        local_lab.manager().start(name, self._recipe)
        self._sync_lab_buttons("starting", "正在准备环境…")

    # ------------------------------------------------------------ 加载动画
    def _show_loading(self, name: str, kind: str = "本地靶场"):
        from core.loading_overlay import LabLoadingOverlay
        self._kill_loading()
        win = self.window()
        ov = LabLoadingOverlay(win, name=name, kind=kind)
        ov.finished.connect(self._on_loading_finished)
        self._overlay = ov
        ov.start()
        return ov

    def _kill_loading(self) -> None:
        if self._overlay is not None:
            old, self._overlay = self._overlay, None
            try:
                old.hide()
                old.deleteLater()
            except Exception:
                pass

    def _on_loading_finished(self, ok: bool) -> None:
        url, err = self._pending_open, self._pending_err
        self._pending_open, self._pending_err = "", ""
        self._kill_loading()
        if ok and url:
            k = (self._current_item or {}).get("name") or ""
            if k and self._opened_key == k:      # 已经开过，别再来一个标签
                return
            if k:
                self._opened_key = k
            self._open_url_guarded(url)
            self.range_opened.emit(url)
        elif err:
            dialogs.warn(self, "无法自动进入", err)

    # ------------------------------------------------------------ 环境下载
    def _refresh_env(self, force: bool = False) -> None:
        from core import local_lab
        if self._dl and not self._dl.get("done"):
            return                      # 下载中，别被覆盖
        if self._env_detecting:
            return
        if self._engine_busy:
            return                      # 正在装引擎，别去抢提示区
        if not force:
            self._apply_env(local_lab.detect_env())   # 走缓存，快，切换靶场时用
            return
        # 「重新检测」：docker info / php -v 要跑几秒，放后台线程，过程日志实时写进 env_hint
        import threading
        import time
        self._env_detecting = True
        self._env_log = [f"[{time.strftime('%H:%M:%S')}] 开始重新检测（不使用旧缓存）"]
        self.btn_env_refresh.setEnabled(False)
        self.btn_env_refresh.setText("检测中…")
        self._render_env_hint("正在检测本机环境…<br>"
                              "<span style='color:#8B93A7'>一路会扫描 Docker 与 PHP，通常 1~3 秒</span>")

        def work() -> None:
            try:
                env = local_lab.detect_env(force=True, log=lambda m: self.env_log_sig.emit(m))
            except Exception as e:      # 检测自己炸了也不能把界面卡死
                self.env_log_sig.emit(f"✗ 检测过程出错：{e}")
                env = None
            self.env_done_sig.emit(env)

        threading.Thread(target=work, daemon=True).start()

    def _env_log_append(self, line: str) -> None:
        self._env_log.append(line)
        self._env_log = self._env_log[-14:]
        self._render_env_hint(self._env_conclusion or "正在检测本机环境…")

    def _env_detect_done(self, env) -> None:
        import time
        self._env_detecting = False
        self.btn_env_refresh.setEnabled(True)
        self.btn_env_refresh.setText("重新检测")
        if env is None:
            self._env_log_append(f"[{time.strftime('%H:%M:%S')}] ✗ 检测失败")
            self._render_env_hint("检测失败了 —— 可以再点一次「重新检测」，或直接看下面的日志。")
            return
        self._apply_env(env)

    def _install_docker_engine(self) -> None:
        """一键在 WSL2 Ubuntu 里装原生 Docker Engine（不下载 Desktop）"""
        from core import local_lab
        if self._engine_busy or self._env_detecting:
            return
        if self._dl and not self._dl.get("done"):
            return
        import threading
        import time
        self._engine_busy = True
        self._engine_cancel = threading.Event()
        self._env_log = [f"[{time.strftime('%H:%M:%S')}] 开始在 WSL {local_lab.WSL_DISTRO} 里安装 Docker Engine"]
        self._env_conclusion = ""
        self.btn_dl_docker.setEnabled(False)
        self.btn_dl_docker.setText("正在安装 Docker Engine…")
        self.btn_php.setEnabled(False)
        self.btn_src.setEnabled(False)
        self.btn_env_refresh.setEnabled(False)
        self._render_env_hint("正在 WSL 里安装 Docker Engine…<br>"
                              "<span style='color:#8B93A7'>apt 装 docker.io（约 80 MB），2~5 分钟；"
                              "下面会一行行刷安装日志</span>")

        def work() -> None:
            try:
                ok, msg = local_lab.install_docker_engine(
                    log=lambda m: self.env_log_sig.emit(m),
                    cancel=self._engine_cancel)
            except Exception as e:          # 装崩了也不能把界面卡住
                ok, msg = False, f"安装过程异常：{e}"
            self.engine_done_sig.emit((ok, msg))

        threading.Thread(target=work, daemon=True).start()

    def _engine_install_done(self, payload) -> None:
        import time
        ok, msg = payload if isinstance(payload, (tuple, list)) and len(payload) >= 2 else (False, str(payload))
        self._engine_busy = False
        self.btn_php.setEnabled(True)
        self.btn_src.setEnabled(True)
        self.btn_env_refresh.setEnabled(True)
        self.env_log_sig.emit(f"[{time.strftime('%H:%M:%S')}] {'✓' if ok else '✗'} {msg}")
        if ok:
            self._render_env_hint("Docker Engine 已装进 WSL2 —— 现在点「一键配置环境」就能直接起靶场。")
            self._refresh_env()
            return
        self._render_env_hint(f"没装成：{msg}")
        self._refresh_env()

    def _render_env_hint(self, conclusion: str = "") -> None:
        """env_hint 区域 = 一句结论 + 检测日志（日志永远在最下面，重检后就刷新）"""
        blocks = []
        if conclusion:
            blocks.append(conclusion)
        if self._env_log:
            lines = "<br>".join(
                f"<span style='font-size:11px;color:#7B849B;font-family:Consolas,monospace'>{l}</span>"
                for l in self._env_log)
            blocks.append("<span style='color:#4C7DFF'>检测日志</span>"
                          "<span style='color:#8B93A7'>（每次点「重新检测」都会重刷）</span><br>" + lines)
        self.env_hint.setText("<br><br>".join(blocks))

    def _apply_env(self, env: dict) -> None:
        from core import local_lab
        running = env["docker"]
        installed = env.get("docker_installed")
        has_php = env["php"]
        key = (self._current_item or {}).get("lab") or ""
        src_ready = local_lab.lab_source_ready(key) if key else ""
        has_src = bool(src_ready)

        backend = env.get("docker_backend") or ""
        engine_ver = env.get("engine_version") or ""
        self.btn_dl_docker.setEnabled(not installed)
        if installed:
            self.btn_dl_docker.setText(
                f"Docker Engine {engine_ver} 已就绪 ✓" if engine_ver else "Docker 已安装 ✓")
        else:
            self.btn_dl_docker.setText("一键安装 Docker Engine（WSL2）")
        self.btn_php.setEnabled(not has_php)
        self.btn_php.setText("PHP 已就绪 ✓" if has_php else "一键安装 PHP 运行时")
        self.btn_src.setEnabled(not has_src)
        self.btn_src.setText("源码已就位 ✓" if has_src else "一键下载靶场源码")

        # 按钮下面常显官网文档地址（引擎装在 WSL 里，Desktop 不再参与）
        d_page = local_lab.PACKAGES["docker"]["page"]
        p_page = local_lab.PACKAGES["php"]["page"]
        link = "style='color:#4C7DFF'"
        self.lbl_page_docker.setText(f'Docker 引擎文档：<a href="{d_page}" {link}>{d_page}</a>')
        self.lbl_page_php.setText(f'PHP 官网：<a href="{p_page}" {link}>{p_page}</a>')

        rec = self._recipe or {}
        rec_docker = bool(rec.get("docker"))
        php_ver = env.get("php_version") or ""
        php_label = f"PHP {php_ver} 运行时已就绪" if php_ver else "PHP 运行时已就绪"
        if has_php and not rec_docker:
            tail = ("源码已就位，点「一键配置环境」就会用 PHP 内置服务器起来。"
                    if has_src else "还缺点东西：先点「一键下载靶场源码」，再点「一键配置环境」。")
            hint = (f"{php_label}：{env['php_exe']}<br>"
                    f"<span style='color:#8B93A7'>{tail}</span>")
        elif running:
            src = "WSL2 · Ubuntu 里的原生引擎" if backend == "wsl" else "Windows 上的 Docker Desktop"
            hint = (f"Docker 引擎已在运行（{src}，靶场本身还没启动），可以直接点「一键配置环境」；"
                    "镜像会走国内可信镜像站拉取。")
        elif has_php:
            hint = (f"{php_label}：{env['php_exe']}<br>"
                    "<span style='color:#8B93A7'>这个靶场要先点「一键下载靶场源码」，再点「一键配置环境」。</span>")
        elif installed:
            if backend == "wsl":
                hint = ("Docker Engine 已经装在 WSL2 里了，只是服务没启动 —— 直接点「一键配置环境」，"
                        "会自动执行 `wsl -d Ubuntu sudo service docker start`。")
            else:
                hint = ("Docker 已经装了，但引擎没启动 —— 直接点「一键配置环境」，会自动帮你启动。")
        else:
            if not env.get("wsl"):
                head = ("本机还没装 WSL —— 先开管理员 PowerShell 执行 "
                        "`wsl --install -d Ubuntu`，重启后再回来点「一键安装 Docker Engine」。")
            elif not env.get("wsl_distro"):
                head = ("WSL 里没有 Ubuntu —— 先执行 `wsl --install -d Ubuntu`，装好再试一次。")
            else:
                head = ("WSL Ubuntu 已经就位，但里面还没装 Docker —— 点「一键安装 Docker Engine」"
                        "（apt 装 docker.io，约 80 MB，2~5 分钟，不下载 600 MB 的 Docker Desktop）。")
            hint = (head + "<br>"
                    "PHP 那条路随时能用：点「一键安装 PHP 运行时」（约 30 MB，免安装、解压即用），"
                    "XSS-Labs 这类纯 PHP 靶场不依赖 Docker。"
                    + (f"<br><span style='color:#8B93A7'>已有小皮面板：{env.get('phpstudy_client')}"
                       "（面板里没装 PHP 套件，本软件不依赖它）</span>" if env.get("phpstudy_client") else ""))
        self._env_conclusion = hint
        self._render_env_hint(hint)

    def _install_php(self) -> None:
        if self._dl and not self._dl.get("done"):
            return
        from core import local_lab
        self._dl = {"kind": "php", "label": "PHP 运行时", "pct": 0, "received": 0, "total": 0,
                    "done": False, "path": "", "err": "", "flag": None, "speed": 0.0,
                    "last_recv": 0, "last_t": 0, "stall": 0}
        import time
        self._dl["last_t"] = time.time()
        self.btn_dl_docker.setEnabled(False)
        self.btn_php.setEnabled(False)
        self.btn_src.setEnabled(False)
        self.btn_env_refresh.setText("取消安装")
        self.env_hint.setText("正在下载 PHP 运行时（约 30 MB）…")
        self._dl_timer.start()

        def prog(received, total, pct):
            self._dl.update({"received": received, "total": total, "pct": pct})

        def done(path, err):
            self._dl.update({"done": True, "path": path, "err": err})

        self._dl["flag"] = local_lab.install_php_runtime(prog, done)

    def _install_src(self) -> None:
        if self._dl and not self._dl.get("done"):
            return
        from core import local_lab
        key = (self._current_item or {}).get("lab") or ""
        if not key:
            return
        import time
        self._dl = {"kind": "src", "label": "靶场源码", "pct": 0, "received": 0, "total": 0,
                    "done": False, "path": "", "err": "", "flag": None, "speed": 0.0,
                    "last_recv": 0, "last_t": time.time(), "stall": 0}
        self.btn_dl_docker.setEnabled(False)
        self.btn_php.setEnabled(False)
        self.btn_src.setEnabled(False)
        self.btn_env_refresh.setText("取消下载")
        self.env_hint.setText("正在通过加速通道下载靶场源码…")
        self._dl_timer.start()

        def prog(received, total, pct):
            self._dl.update({"received": received, "total": total, "pct": pct})

        def done(path, err):
            self._dl.update({"done": True, "path": path, "err": err})

        self._dl["flag"] = local_lab.install_lab_source(key, prog, done)

    def _download_env(self, key: str) -> None:
        if self._dl and not self._dl.get("done"):
            return
        import time
        from core import local_lab
        pkg = local_lab.PACKAGES.get(key) or {}
        self._dl = {"key": key, "label": pkg.get("label", key), "pct": 0,
                    "received": 0, "total": 0, "done": False, "path": "", "err": "",
                    "flag": None, "speed": 0.0, "last_recv": 0, "last_t": time.time(), "stall": 0}
        self.btn_dl_docker.setEnabled(False)
        self.btn_php.setEnabled(False)
        self.btn_src.setEnabled(False)
        self.btn_env_refresh.setText("取消下载")
        self._env_conclusion = (f"正在连接 {self._dl['label']} 的下载服务器…（{pkg.get('size','')}）")
        self._env_log.append(f"[{time.strftime('%H:%M:%S')}] 开始下载 {self._dl['label']}："
                             f"{pkg.get('size', '')}")
        self._render_env_hint(self._env_conclusion)
        self._dl_timer.start()

        def prog(received, total, pct):
            self._dl.update({"received": received, "total": total, "pct": pct})

        def done(path, err):
            self._dl.update({"done": True, "path": path, "err": err})

        def note(msg):
            self.env_log_sig.emit(f"[{time.strftime('%H:%M:%S')}] {msg}")

        self._dl["flag"] = local_lab.download_async(key, prog, done, note)

    def _env_refresh_or_cancel(self) -> None:
        """下载中 = 取消；空闲 = 重新检测环境"""
        flag = (self._dl or {}).get("flag")
        if flag is not None and not self._dl.get("done"):
            flag.set()
            self.env_hint.setText("已取消下载。")
            return
        self._refresh_env(force=True)

    def _on_dl_tick(self) -> None:
        import time
        d = self._dl or {}
        if not d.get("done"):
            now = time.time()
            recv = d.get("received", 0)
            prev = d.get("last_recv", 0)
            if recv > prev:
                dt = max(0.5, now - d.get("last_t", now))
                if prev > 0:
                    inst = (recv - prev) / 1048576 / dt
                    spd = d.get("speed") or 0.0
                    d["speed"] = inst if spd <= 0 else spd * 0.5 + inst * 0.5
                d["last_recv"] = recv
                d["last_t"] = now
                d["stall"] = 0
            else:
                d["stall"] = d.get("stall", 0) + 1
                d["speed"] = (d.get("speed") or 0.0) * 0.6

            mb = recv / 1048576
            total_mb = d.get("total", 0) / 1048576
            spd = d.get("speed") or 0.0
            label = d.get("label")
            if d.get("stall", 0) >= 6:
                self.env_hint.setText(
                    f"网速卡住了（已下 {mb:.0f} MB），正在自动重连续传，不用重新下…")
                return
            if total_mb:
                tail = ""
                if spd >= 0.05:
                    left = (total_mb - mb) / spd
                    tail = (f" · {spd:.1f} MB/s · 剩余约 {left:.0f} 秒" if left < 120
                            else f" · {spd:.1f} MB/s · 剩余约 {left / 60:.0f} 分钟")
                self.env_hint.setText(
                    f"正在下载 {label}：{mb:.0f} / {total_mb:.0f} MB（{d.get('pct', 0)}%）{tail}")
            else:
                self.env_hint.setText(f"正在下载 {label}：{mb:.0f} MB · {spd:.1f} MB/s")
            return

        self._dl_timer.stop()
        self.btn_env_refresh.setText("重新检测")
        kind = d.get("kind") or ""
        if d.get("err") == "已取消":
            self.env_hint.setText("已取消，什么都没改。")
            self._refresh_env()
            return
        if d.get("err"):
            self.env_hint.setText("失败了，可以重新点一次按钮重试。")
            self._refresh_env()
            dialogs.warn(self, "失败", f"没能完成：{d.get('err')}")
            return

        path = d.get("path") or ""
        if kind == "php":
            self.env_hint.setText(f"PHP 运行时已就绪：{path}")
            self._refresh_env(force=True)
            dialogs.info(self, "PHP 就绪", "PHP 运行时已经装好，现在点「一键配置环境」就能直接起靶场。")
            return
        if kind == "src":
            self.env_hint.setText(f"靶场源码已解压到：{path}")
            self._refresh_env(force=True)
            dialogs.info(self, "源码就位", "靶场源码已经解压好，现在点「一键配置环境」就能直接起靶场。")
            return

        self.env_hint.setText(f"已下载到：{path}")
        self._refresh_env()
        if path and dialogs.ask(self, "下载完成", f"安装包已存到\n{path}\n\n现在打开安装程序吗？"):
            self._open_local_file(path)

    def _open_local_file(self, path: str) -> None:
        try:
            os.startfile(path)          # noqa: S606 - 用户明确点「打开」
        except Exception:
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def _lab_stop(self) -> None:
        if not self._current_item:
            return
        from core import local_lab
        local_lab.manager().stop(self._current_item["name"])
        self._sync_lab_buttons("starting", "正在还原环境…")

    def _on_lab_changed(self, key: str, state: str, message: str) -> None:
        if not self._current_item or key != self._current_item.get("name"):
            return
        self._sync_lab_buttons(state, message)
        # 真实阶段文案要同步给加载动画，否则上面还停在第一步、下面已经跳到第二步
        if self._overlay is not None and message and state in ("starting", "running", "failed"):
            self._overlay.set_stage(message)
        if state == "running":
            if self._opened_key == key:       # 已经在这次启动里开过浏览器了
                return                        # 监视器每秒也会发 running，不能每次都开一个标签
            if message and ("正在自动还原" in message or "已关闭" in message):
                return                        # 监视器发现端口没了，这不是“就绪”
            url = ""
            try:
                from core import local_lab
                url = local_lab.manager().url_of(key)
            except Exception:
                url = ""
            if not url:                       # 拿不到真实地址宁可不跳，别开一个空白的 127.0.0.1
                return
            if self._overlay is not None:
                self._pending_open = url
                self._overlay.finish(True, "靶场已就绪，正在打开…")
            else:
                self._opened_key = key
                self._open_url_guarded(url)
                self.range_opened.emit(url)
        elif state == "failed":
            if self._overlay is not None:
                self._pending_open = ""
                self._pending_err = message
                self._overlay.abort("环境没起来，看下面的提示")
            else:
                dialogs.warn(self, "无法自动进入", message)

    # ------------------------------------------------------------ 打开 / 复制
    def _open_url_guarded(self, url: str) -> None:
        """所有靶场统一的打开入口：国内 / 国外 / 本地都走这里。

        做三件事：备份并切到 DHCP 默认 DNS（一次 UAC，助手后台待命）→
        自动识别默认浏览器打开 → 按标签页监控，标签全关掉再还原 DNS。
        """
        if not url:
            return
        name = (self._current_item or {}).get("name", "")
        try:
            from core import lab_session
            lab_session.open_lab(url, name)
        except Exception:
            QDesktopServices.openUrl(QUrl(url))

    def _open_current_url(self) -> None:
        url = self._current_url
        if self._recipe:
            # 本地靶场：走启动/连入流程，动画跟着真实进度收尾
            self._lab_start()
            return
        if not url:
            return
        ov = self._show_loading((self._current_item or {}).get("name", "在线靶场"), "在线靶场")
        ov.set_stage("正在打开官网…")
        self._pending_open = url
        QTimer.singleShot(880, lambda: ov.finish(True, "页面已就绪"))

    def _copy_url_to_clipboard(self) -> None:
        if not self._current_url:
            return
        QApplication.clipboard().setText(self._current_url)
        self.btn_copy.setToolTip("✅ 链接已复制")
        self.btn_copy.showToolTip()
