# -*- coding: utf-8 -*-
"""可复用的小控件

ToggleSwitch：自绘开关（圆角轨道 + 滑动圆点），比 QCheckBox 的默认方框好看，
并且和主题联动（core.theme.palette 取色）。
"""
from __future__ import annotations

from PySide6.QtCore import (Property, QEasingCurve, QPropertyAnimation, QRectF,
                            QSize, Qt, Signal)
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QWidget

from core import theme as T


def tinted_icon(path: str, color: str | None = None) -> QIcon:
    """把单色 PNG 图标染成指定颜色（浅色主题下白色图标会看不见）"""
    color = color or T.palette()["icon"]
    pm = QPixmap(path)
    if pm.isNull():
        return QIcon(path)
    painter = QPainter(pm)
    painter.setCompositionMode(QPainter.CompositionMode_SourceIn)
    painter.fillRect(pm.rect(), QColor(color))
    painter.end()
    return QIcon(pm)


class ToggleSwitch(QWidget):
    toggled = Signal(bool)

    def __init__(self, parent: QWidget | None = None, checked: bool = False):
        super().__init__(parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(QSize(48, 26))
        self.setFocusPolicy(Qt.StrongFocus)
        self._checked = checked
        self._pos = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"knob", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    # ------------------------------------------------ 状态
    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, checked: bool) -> None:
        checked = bool(checked)
        if checked == self._checked:
            self._sync_pos(checked)
            return
        self._checked = checked
        self.click_animate(checked)
        self.toggled.emit(checked)

    def _sync_pos(self, checked: bool) -> None:
        self._pos = 1.0 if checked else 0.0
        self.update()

    def click_animate(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def _get_knob(self) -> float:
        return self._pos

    def _set_knob(self, v: float) -> None:
        self._pos = float(v)
        self.update()

    knob = Property(float, _get_knob, _set_knob)

    # ------------------------------------------------ 交互
    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self.isEnabled():
            self.setChecked(not self._checked)
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self.setChecked(not self._checked)
            return
        super().keyPressEvent(event)

    # ------------------------------------------------ 绘制
    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        c = T.palette()
        w, h = self.width(), self.height()
        r = h / 2.0
        track = QRectF(0, 0, w, h)

        on = QColor(c["accent"])
        off = QColor(c.get("switch_off", c["field"]))
        if not self.isEnabled():
            on.setAlpha(120)
            off.setAlpha(160)

        # 轨道：开关状态用强调色，关闭用底色 + 描边
        path = QPainterPath()
        path.addRoundedRect(track.adjusted(0.5, 0.5, -0.5, -0.5), r, r)
        p.fillPath(path, on if self._checked else off)
        if not self._checked:
            p.setPen(QColor(c["border2"]))
            p.drawPath(path)

        # 圆点
        pad = 4.0
        d = h - pad * 2
        x = pad + (w - d - pad * 2) * self._pos
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QRectF(x, pad, d, d))
        p.end()
