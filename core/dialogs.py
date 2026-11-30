# -*- coding: utf-8 -*-
"""统一风格的提示框。

用法：
    from core import dialogs
    dialogs.install()          # 启动时装一次，之后全项目的 QMessageBox 都是新样式

兼容 QMessageBox 的静态调用：
    QMessageBox.information / warning / critical / question(parent, title, text[, buttons, default])
返回值和原生一致（QMessageBox.Ok / Yes / No ...），所以旧代码不用改。

想直接用新 API 也可以：
    dialogs.info(parent, "标题", "正文")
    dialogs.warn(parent, "标题", "正文")
    dialogs.error(parent, "标题", "正文")
    dialogs.ask(parent, "标题", "正文")  ->  True/False
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout,
                               QLabel, QMessageBox, QPushButton, QToolButton, QVBoxLayout)

FALLBACK = {
    "page": "#111419", "card": "#181C24", "field": "#1B202B", "border": "#242A37",
    "border2": "#2A3140", "text": "#ECEFF4", "text2": "#C7D1E3", "muted": "#8B93A7",
    "accent": "#3B5BDB", "accent2": "#5B7DF0", "accent_text": "#FFFFFF",
    "error": "#FF6B6B", "warn": "#E0A33E", "ok": "#5BD08B",
}

KIND = {
    "info":     ("i", "ok"),
    "warn":     ("!", "warn"),
    "error":    ("×", "error"),
    "question": ("?", "accent"),
}

BUTTONS = [
    (QMessageBox.Ok,     "确定", True),
    (QMessageBox.Yes,    "确定", True),
    (QMessageBox.No,     "取消", False),
    (QMessageBox.Cancel, "取消", False),
    (QMessageBox.Close,  "关闭", False),
    (QMessageBox.Discard, "放弃", False),
    (QMessageBox.Retry,  "重试", True),
    (QMessageBox.Abort,  "中止", False),
]


def _palette() -> dict:
    try:
        from core import theme as T
        c = dict(FALLBACK)
        c.update(T.palette(T.current_mode()))
        return c
    except Exception:
        return dict(FALLBACK)


def _rgba(hex_color: str, alpha: int) -> str:
    col = QColor(hex_color)
    return f"rgba({col.red()}, {col.green()}, {col.blue()}, {alpha})"


def _ss(widget, qss: str) -> None:
    """给控件上样式，但绕开 theme 的“硬编码深色重着色”钩子（颜色已经是按主题算好的）。"""
    mark = ""
    try:
        from core import theme as T
        mark = getattr(T, "_THEMED_MARK", "")
    except Exception:
        mark = ""
    widget.setStyleSheet((mark or "") + qss)


class _Card(QDialog):
    """无边框圆角卡片式提示框，可拖动，回车=主按钮，Esc=取消/关闭。"""

    def __init__(self, parent, kind: str, title: str, text: str,
                 buttons: int = QMessageBox.Ok, default_btn: int = QMessageBox.NoButton) -> None:
        super().__init__(parent)
        self._ret = 0
        self._drag_at: QPoint | None = None

        c = _palette()
        self._c = c
        symbol, tone_key = KIND.get(kind, KIND["info"])
        tone = c.get(tone_key, c["accent"])

        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setObjectName("MsgRoot")
        _ss(self, "QDialog#MsgRoot { background: transparent; }")
        self.setWindowTitle(title or "提示")
        self.setModal(True)
        self.setMinimumWidth(430)
        self.setMaximumWidth(560)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(22, 22, 22, 22)

        card = QFrame()
        card.setObjectName("MsgCard")
        _ss(card,
            f"QFrame#MsgCard {{ background: {c['card']};"
            f" border: 1px solid {c['border']}; border-radius: 14px; }}"
        )
        outer.addWidget(card)

        body_box = QVBoxLayout(card)
        body_box.setContentsMargins(20, 16, 16, 15)
        body_box.setSpacing(10)

        # ---- 头部：色块图标 + 标题 + 右上关闭
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(11)

        badge = QLabel(symbol)
        badge.setFixedSize(30, 30)
        badge.setAlignment(Qt.AlignCenter)
        f = QFont(badge.font())
        f.setPointSize(13)
        f.setBold(True)
        badge.setFont(f)
        _ss(badge,
            f"background: {_rgba(tone, 42)}; color: {tone};"
            f" border: 1px solid {_rgba(tone, 70)}; border-radius: 9px;"
        )
        head.addWidget(badge, 0, Qt.AlignTop)

        title_lab = QLabel(title or "提示")
        title_lab.setWordWrap(True)
        f2 = QFont(title_lab.font())
        f2.setPointSize(11)
        f2.setBold(True)
        title_lab.setFont(f2)
        _ss(title_lab, f"color: {c['text']}; background: transparent;")
        head.addWidget(title_lab, 1)

        close_btn = QToolButton()
        close_btn.setText("×")
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setFixedSize(24, 24)
        _ss(close_btn,
            "QToolButton { border: none; background: transparent; color: "
            f"{c['muted']}; font-size: 15px; border-radius: 6px; }}"
            "QToolButton:hover { background: " + _rgba(c.get("error", "#FF6B6B"), 40) +
            "; color: " + c["text"] + "; }"
        )
        close_btn.clicked.connect(self._on_escape)
        head.addWidget(close_btn, 0, Qt.AlignTop)
        body_box.addLayout(head)

        # ---- 正文
        text_lab = QLabel(text or "")
        text_lab.setWordWrap(True)
        text_lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
        _ss(text_lab,
            f"color: {c['text2']}; background: transparent;"
            " font-size: 12px; line-height: 160%;"
        )
        text_lab.setMinimumWidth(360)
        body_box.addWidget(text_lab)

        # ---- 分隔线
        line = QFrame()
        line.setFixedHeight(1)
        _ss(line, f"background: {_rgba(c['border'], 200)}; border: none;")
        body_box.addSpacing(4)
        body_box.addWidget(line)

        # ---- 按钮
        row = QHBoxLayout()
        row.setContentsMargins(0, 2, 0, 0)
        row.setSpacing(8)
        row.addStretch(1)

        specs = [b for b in BUTTONS if buttons & b[0]]
        if not specs:
            specs = [BUTTONS[0]]
        primary_spec = next((b for b in specs if b[0] == default_btn), None)
        if primary_spec is None:
            primary_spec = next((b for b in specs if b[2]), specs[-1])

        self._default_btn = None
        for std, label, is_primary in specs:
            btn = QPushButton(label)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setMinimumSize(84, 33)
            primary = std == primary_spec[0]
            if primary:
                _ss(btn,
                    f"QPushButton {{ background: {c['accent']}; color: {c['accent_text']};"
                    " border: none; border-radius: 8px; font-size: 12px; font-weight: 600;"
                    " padding: 0 16px; }"
                    f"QPushButton:hover {{ background: {c['accent2']}; }}"
                    "QPushButton:pressed { padding-top: 1px; }"
                )
                self._default_btn = btn
            else:
                _ss(btn,
                    f"QPushButton {{ background: {c['field']}; color: {c['text2']};"
                    f" border: 1px solid {c['border2']}; border-radius: 8px;"
                    " font-size: 12px; padding: 0 16px; }"
                    f"QPushButton:hover {{ border-color: {c['accent2']}; color: {c['text']}; }}"
                    "QPushButton:pressed { padding-top: 1px; }"
                )
            btn.clicked.connect(lambda _=False, s=std: self._done(s))
            row.addWidget(btn)
        body_box.addLayout(row)

        if self._default_btn is not None:
            self._default_btn.setDefault(True)

        self.adjustSize()

    # ---- 事件
    def paintEvent(self, ev):  # noqa: N802
        """自己画一圈柔和阴影（不用 QGraphicsDropShadowEffect，退出时更稳）。"""
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        card = QRectF(self.rect()).adjusted(22.0, 22.0, -22.0, -22.0)
        for i in range(14, 0, -1):
            spread = i * 0.55
            rect = QRectF(card.left() - spread, card.top() - spread + i * 0.5,
                          card.width() + spread * 2, card.height() + spread * 2)
            radius = 14.0 + spread * 0.7
            alpha = int(6 + 26 * (1 - i / 14.0))
            outer_path = QPainterPath()
            outer_path.addRoundedRect(rect, radius, radius)
            inner_path = QPainterPath()
            inner_path.addRoundedRect(card, 14.0, 14.0)
            ring = outer_path.subtracted(inner_path)   # 只画外圈，别糊住卡片本体
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, alpha))
            p.drawPath(ring)
        p.end()
        super().paintEvent(ev)

    def _done(self, std: int) -> None:
        self._ret = int(std)
        self.accept()

    def _on_escape(self) -> None:
        self._ret = int(QMessageBox.Cancel)
        self.reject()

    def keyPressEvent(self, ev):  # noqa: N802
        if ev.key() == Qt.Key_Escape:
            self._ret = 0
            self.reject()
            return
        if ev.key() in (Qt.Key_Return, Qt.Key_Enter) and self._default_btn is not None:
            self._default_btn.click()
            return
        super().keyPressEvent(ev)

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
            cx = geo.center().x() - self.width() // 2
            cy = geo.center().y() - self.height() // 2
            self.move(max(cx, 0), max(cy, 0))


def _run(parent, kind: str, title: str, text: str,
         buttons: int = QMessageBox.Ok, default_btn: int = QMessageBox.NoButton) -> int:
    dlg = _Card(parent, kind, title, text, buttons, default_btn)
    dlg.exec()
    return dlg._ret


# ---------------------------------------------------------------- 对外简写
def info(parent, title: str, text: str) -> int:
    return _run(parent, "info", title, text, QMessageBox.Ok)


def warn(parent, title: str, text: str) -> int:
    return _run(parent, "warn", title, text, QMessageBox.Ok)


def error(parent, title: str, text: str) -> int:
    return _run(parent, "error", title, text, QMessageBox.Ok)


def ask(parent, title: str, text: str, ok_text: str = "确定",
        cancel_text: str = "取消") -> bool:
    """是/否 两按钮，返回 True 表示点了「确定」。"""
    dlg = _Card(parent, "question", title, text,
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
    dlg.exec()
    return dlg._ret == int(QMessageBox.Yes)


# ---------------------------------------------------------------- 接管 QMessageBox
_installed = False


def install() -> None:
    """把 QMessageBox 的四个静态方法换成新样式，全项目立即生效。"""
    global _installed
    if _installed:
        return
    _installed = True

    def _wrap(kind: str):
        def inner(parent=None, title="", text="",
                  buttons=QMessageBox.Ok, defaultButton=QMessageBox.NoButton):
            try:
                return _run(parent, kind, title, text, int(buttons), int(defaultButton))
            except Exception:
                return int(QMessageBox.Ok)
        return staticmethod(inner)

    QMessageBox.information = _wrap("info")
    QMessageBox.warning = _wrap("warn")
    QMessageBox.critical = _wrap("error")

    def _question(parent=None, title="", text="",
                  buttons=QMessageBox.Yes | QMessageBox.No,
                  defaultButton=QMessageBox.Yes):
        try:
            return _run(parent, "question", title, text, int(buttons), int(defaultButton))
        except Exception:
            return int(QMessageBox.Yes)
    QMessageBox.question = staticmethod(_question)