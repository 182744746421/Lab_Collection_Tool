# -*- coding: utf-8 -*-
"""靶场打开加载动画。

全窗口遮罩，自绘一张靶纸：进度弧 + 贴着弧尾飞的弹头 + 逐个出现的弹孔，
启动完成后播放"命中靶心"特效再淡出。纯 QPainter 实现，不依赖任何图片资源。

对外接口：
    ov = LabLoadingOverlay(window, name="XSS-Labs")
    ov.set_stage("第 2/3 步：检查 Docker 引擎…")
    ov.finish(ok=True)          # 冲到 100% → 命中 → 淡出 → finished(True)
    ov.abort("环境没起来")       # 红色提示 → 淡出 → finished(False)
"""
from __future__ import annotations

import math
import re
from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QLinearGradient, QPainter,
                           QPainterPath, QPen, QRadialGradient)
from PySide6.QtWidgets import QWidget

# ---- 固定配色（不跟主题走，保证深底上的观感）
C_VOID = QColor(5, 9, 18)
C_DEEP = QColor(11, 17, 33)
C_GRID = QColor(64, 110, 190, 26)
C_BLUE = QColor(76, 125, 255)
C_TEAL = QColor(70, 224, 180)
C_GREEN = QColor(126, 255, 158)
C_RED = QColor(255, 92, 92)
C_TEXT = QColor(240, 245, 255)
C_SUB = QColor(150, 168, 194)
C_DIM = QColor(96, 112, 138)

# 弹孔落点（进度阈值, 角度, 半径系数），写死保证每次构图一样好看
HOLES = ((18, -58, 0.52), (37, 133, 0.30), (56, 22, 0.68),
         (74, -141, 0.40), (92, 78, 0.18))

STAGE_LINES = ("子弹上膛…", "校准弹道…", "靶纸就位…", "推闸通电…", "即将命中…")


class LabLoadingOverlay(QWidget):
    finished = Signal(bool)

    def __init__(self, parent: QWidget, name: str = "", kind: str = "本地靶场"):
        super().__init__(parent)
        self.setObjectName("LabLoadingOverlay")
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.ArrowCursor)

        self._name = name or "靶场"
        self._kind = kind
        self._t = 0.0                 # 动画时间（秒）
        self._pct = 0.0              # 当前显示进度
        self._target = 0.0           # 目标进度
        self._stage = ""             # 外部塞进来的真实文案
        self._step = -1              # 真实步骤序号（0/1/2），-1 表示还不知道
        self._done_mode = False      # finish() 后一路冲到 100
        self._ok = True
        self._hit = -1.0             # 命中动画进度，-1 表示还没开始
        self._fade = 1.0             # 整体透明度
        self._closing = False
        self._holes_shown = 0

        self._clock = QElapsedTimer()
        self._clock.start()
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    # ---------------------------------------------------------------- 控制
    def start(self) -> None:
        win = self.parentWidget()
        if win is not None:
            win.installEventFilter(self)
            self.setGeometry(win.rect())
        self.show()
        self.raise_()
        self.setFocus()
        self._clock.restart()
        self._t = 0.0
        self._timer.start()

    def set_stage(self, text: str) -> None:
        self._stage = str(text or "").replace("\n\n", "  ")
        # 文案里的“第 N/3 步”直接决定底部步骤条，避免上下两处各说各话
        m = re.search(r"第\s*(\d+)\s*/\s*(\d+)\s*步", self._stage)
        if m:
            total = max(1, int(m.group(2)))
            idx = max(0, min(total - 1, int(m.group(1)) - 1))
            self._step = idx

    def set_step(self, index: int) -> None:
        self._step = max(0, min(2, int(index)))

    def set_progress(self, pct: float) -> None:
        self._target = max(self._target, min(99.0, float(pct)))

    def finish(self, ok: bool = True, text: str = "") -> None:
        if self._closing:
            return
        self._ok = bool(ok)
        self._done_mode = True
        self._target = 100.0
        self._step = 2               # 走到“打开页面”这一步
        if text:
            self._stage = text

    def abort(self, text: str = "") -> None:
        if text:
            self._stage = text
        self._ok = False
        self._done_mode = True
        self._target = 100.0
        self._hit = 0.0          # 失败也让收尾动画跑起来，只是颜色变红

    # ---------------------------------------------------------------- 帧循环
    def _tick(self) -> None:
        self._t = self._clock.elapsed() / 1000.0
        dt = 1.0 / 60.0

        if self._done_mode:
            self._pct += (self._target - self._pct) * 0.20
            if self._pct > 99.4:
                self._pct = 100.0
                if self._hit < 0:
                    self._hit = 0.0
            if self._hit >= 0:
                self._hit += dt / 0.85
                # 保底展示 2 秒，启动太快时也能看清命中
                if self._hit > 1.15 and self._t >= 2.0:
                    self._closing = True
        else:
            # 不定进度：指数逼近 88%，越靠近越慢，等真实信号
            span = 88.0 if not self._stage else 90.0
            self._target = max(self._target, span * (1 - math.exp(-self._t / 5.2)))
            self._pct += (self._target - self._pct) * 0.10

        if self._closing:
            self._fade -= dt / 0.32
            if self._fade <= 0:
                self._fade = 0.0
                self._timer.stop()
                self.hide()
                self.finished.emit(self._ok)
                return

        self._holes_shown = sum(1 for th, _, _ in HOLES if self._pct >= th)
        self.repaint()

    # ---------------------------------------------------------------- 绘制
    def paintEvent(self, ev) -> None:  # noqa: N802
        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        p.setOpacity(max(0.0, min(1.0, self._fade)))

        s = min(w / 1180.0, h / 720.0)
        s = max(0.78, min(1.30, s))
        cx = w / 2.0
        cy = h / 2.0 - 18 * s
        R = 104 * s
        pct = max(0.0, min(100.0, self._pct))

        self._paint_back(w, h, R, s, p)
        self._paint_target(cx, cy, R, s, pct, p)
        self._paint_arc(cx, cy, R + 40 * s, s, pct, p)
        self._paint_text(w, h, cx, cy, R, s, pct, p)
        self._paint_steps(w, h, s, pct, p)

        p.end()

    # -- 背景 + 网格 + 雷达扫光
    def _paint_back(self, w: int, h: int, R: float, s: float, p: QPainter) -> None:
        p.fillRect(self.rect(), C_VOID)
        g = QRadialGradient(QPointF(w * 0.5, h * 0.72), max(w, h) * 0.85)
        g.setColorAt(0.0, QColor(19, 30, 56))
        g.setColorAt(0.55, C_DEEP)
        g.setColorAt(1.0, C_VOID)
        p.fillRect(self.rect(), QBrush(g))

        p.setPen(QPen(QColor(64, 110, 190, 40), 1))
        step = 56
        for x in range(0, w, step):
            p.drawLine(x, 0, x, h)
        for y in range(0, h, step):
            p.drawLine(0, y, w, y)

        # 从靶心扫出的雷达光扇（趣味元素，贴着靶纸范围，不铺满全屏）
        cx, cy = w / 2.0, h / 2.0 - 18 * s

        # 三条不同速度的轨道光点（像卫星绕靶飞，比光扇更干净）
        for i, (rr, sp, ph, rad) in enumerate(((1.62, 1.15, 0.0, 4.0),
                                                (1.95, -0.78, 2.1, 3.2),
                                                (2.28, 0.52, 4.4, 2.6))):
            base = self._t * sp + ph
            for k in range(7):                      # 拖尾
                ang = base - k * 0.055 * (1 if sp > 0 else -1)
                tx = cx + math.cos(ang) * R * rr
                ty = cy + math.sin(ang) * R * rr
                col = QColor(126, 200, 255, max(0, 120 - k * 17))
                p.setPen(Qt.NoPen)
                p.setBrush(QBrush(col))
                p.drawEllipse(QPointF(tx, ty), rad * s * (0.9 - k * 0.09),
                              rad * s * (0.9 - k * 0.09))
            ang = base
            px = cx + math.cos(ang) * R * rr
            py = cy + math.sin(ang) * R * rr
            hal = QRadialGradient(QPointF(px, py), rad * s * 4.5)
            hal.setColorAt(0.0, QColor(200, 235, 255, 190))
            hal.setColorAt(0.5, QColor(126, 200, 255, 60))
            hal.setColorAt(1.0, QColor(126, 200, 255, 0))
            p.setBrush(QBrush(hal))
            p.drawEllipse(QPointF(px, py), rad * s * 4.5, rad * s * 4.5)
            p.setBrush(QColor(255, 255, 255, 235))
            p.drawEllipse(QPointF(px, py), rad * s * 0.8, rad * s * 0.8)

        # 顶部一条极淡的渐变亮带，像屏幕反光
        lg = QLinearGradient(0, 0, 0, h * 0.22)
        lg.setColorAt(0.0, QColor(255, 255, 255, 14))
        lg.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.fillRect(QRectF(0, 0, w, h * 0.22), QBrush(lg))

    # -- 靶纸 + 准星 + 弹孔
    def _paint_target(self, cx: float, cy: float, R: float, s: float, pct: float, p: QPainter) -> None:
        # 外发光
        glow = QRadialGradient(QPointF(cx, cy), R * 2.5)
        glow.setColorAt(0.0, QColor(76, 125, 255, 46))
        glow.setColorAt(0.55, QColor(76, 125, 255, 14))
        glow.setColorAt(1.0, QColor(76, 125, 255, 0))
        p.setBrush(QBrush(glow))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(cx, cy), R * 2.5, R * 2.5)

        # 靶纸投影（让靶从深底上"浮"起来）
        sh = QRadialGradient(QPointF(cx, cy + 10 * s), R * 1.16)
        sh.setColorAt(0.62, QColor(0, 0, 0, 110))
        sh.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setBrush(QBrush(sh))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(cx, cy + 10 * s), R * 1.16, R * 1.16)

        # 靶纸本体
        paper = QLinearGradient(cx - R, cy - R, cx + R, cy + R)
        paper.setColorAt(0.0, QColor(248, 250, 255))
        paper.setColorAt(1.0, QColor(214, 222, 236))
        p.setBrush(QBrush(paper))
        p.setPen(QPen(QColor(255, 255, 255, 90), 1.2 * s))
        p.drawEllipse(QPointF(cx, cy), R, R)

        # 同心环
        rings = ((0.90, QColor(120, 132, 152, 70), 1.4),
                 (0.72, QColor(120, 132, 152, 80), 1.4),
                 (0.54, QColor(226, 58, 66), 2.0),
                 (0.36, QColor(226, 58, 66), 2.0),
                 (0.20, QColor(255, 92, 92, 230), 2.4))
        for k, col, wd in rings:
            p.setPen(QPen(col, wd * s))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(cx, cy), R * k, R * k)

        # 环间浅色填充（让中心更像靶）
        p.setBrush(QColor(232, 70, 74, 40))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(cx, cy), R * 0.54, R * 0.54)

        # 中心十环点
        p.setBrush(QColor(255, 92, 92, 200))
        p.drawEllipse(QPointF(cx, cy), R * 0.075, R * 0.075)

        # 准星四角（慢速旋转，趣味）
        ang = self._t * 18.0
        p.save()
        p.translate(cx, cy)
        p.rotate(ang)
        pen = QPen(QColor(150, 178, 220, 120), 1.3 * s)
        p.setPen(pen)
        for k in range(4):
            p.save()
            p.rotate(k * 90)
            p.drawLine(QPointF(0, -R - 8 * s), QPointF(0, -R - 22 * s))
            p.drawLine(QPointF(0, -R - 30 * s), QPointF(6 * s, -R - 38 * s))
            p.restore()
        p.restore()

        # 弹孔（达成阈值后出现，带轻微裂纹）
        for i, (th, deg, rr) in enumerate(HOLES):
            if pct < th:
                continue
            a = math.radians(deg)
            hx = cx + math.cos(a) * R * rr
            hy = cy + math.sin(a) * R * rr
            # 出现时的缩放弹性
            grow = min(1.0, (pct - th) / 6.0 + 0.2)
            rad = 5.6 * s * grow
            p.setBrush(QColor(22, 24, 28, 235))
            p.setPen(QPen(QColor(255, 255, 255, 140), 1.0 * s))
            p.drawEllipse(QPointF(hx, hy), rad, rad)
            p.setPen(QPen(QColor(40, 44, 52, 120), 0.8 * s))
            for k in range(3):
                aa = a + (k - 1) * 0.5
                p.drawLine(QPointF(hx, hy),
                           QPointF(hx + math.cos(aa) * rad * 2.4, hy + math.sin(aa) * rad * 2.4))
            # 弹孔高光
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 150))
            p.drawEllipse(QPointF(hx - rad * 0.32, hy - rad * 0.32), rad * 0.34, rad * 0.34)

    # -- 进度弧 + 弹头
    def _paint_arc(self, cx: float, cy: float, RR: float, s: float, pct: float, p: QPainter) -> None:
        rect = QRectF(cx - RR, cy - RR, RR * 2, RR * 2)
        span = 360.0 * pct / 100.0
        start = 90.0          # Qt 角度逆时针、0 在 3 点方向

        # 轨道
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(120, 150, 210, 34), 7 * s))
        p.drawArc(rect, 0, 360 * 16)

        # 进度弧：蓝 → 青 → 绿
        if span > 0.2:
            col = C_BLUE
            if pct > 55:
                col = C_TEAL
            if pct > 92:
                col = C_GREEN
            glowc = QColor(col)
            glowc.setAlpha(70)
            p.setPen(QPen(glowc, 14 * s))
            p.drawArc(rect, int(start * 16), int(-span * 16))
            p.setPen(QPen(col, 6.4 * s))
            p.drawArc(rect, int(start * 16), int(-span * 16))

        # 弧尾弹头
        a = math.radians(start - span) if span > 0.2 else None
        if a is not None:
            bx = cx + math.cos(a) * RR
            by = cy - math.sin(a) * RR
            # 弹道（从靶心射向弹头，一条很淡的虚线）
            p.setPen(QPen(QColor(126, 255, 158, 52), 1.0 * s, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawLine(QPointF(cx, cy), QPointF(bx, by))
            # 拖尾
            for k in range(1, 9):
                aa = math.radians(start - span + k * 2.6)
                tx = cx + math.cos(aa) * RR
                ty = cy - math.sin(aa) * RR
                col = QColor(126, 255, 158)
                col.setAlpha(max(0, 150 - k * 17))
                p.setPen(Qt.NoPen)
                p.setBrush(QBrush(col))
                p.drawEllipse(QPointF(tx, ty), (4.4 - k * 0.42) * s, (4.4 - k * 0.42) * s)
            hal = QRadialGradient(QPointF(bx, by), 16 * s)
            hal.setColorAt(0.0, QColor(255, 255, 255, 200))
            hal.setColorAt(0.45, QColor(150, 255, 200, 90))
            hal.setColorAt(1.0, QColor(150, 255, 200, 0))
            p.setBrush(QBrush(hal))
            p.drawEllipse(QPointF(bx, by), 16 * s, 16 * s)
            p.setBrush(QColor(255, 255, 255))
            p.drawEllipse(QPointF(bx, by), 3.4 * s, 3.4 * s)

        # 命中 / 失败特效
        if self._hit >= 0:
            h = min(1.0, self._hit)
            base = C_GREEN if self._ok else C_RED
            for k in range(3):
                prog = max(0.0, min(1.0, h * 1.35 - k * 0.22))
                if prog <= 0:
                    continue
                rad = RR * (0.42 + 0.66 * prog)
                col = QColor(base)
                col.setAlpha(int(170 * (1 - prog)))
                p.setPen(QPen(col, (3.4 - 1.8 * prog) * s))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QPointF(cx, cy), rad, rad)
            # 火花（短促、稀疏，不穿过靶纸）
            if h < 0.85:
                col = QColor(base)
                col.setAlpha(int(120 * (1 - h)))
                p.setPen(QPen(col, 1.4 * s))
                for k in range(16):
                    ang = math.radians(k * 22.5 + self._t * 40)
                    r0 = RR * 0.62
                    r1 = RR * (0.72 + 0.30 * h)
                    p.drawLine(QPointF(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0),
                               QPointF(cx + math.cos(ang) * r1, cy + math.sin(ang) * r1))

    # -- 底部三段步骤条：备份 → 启动 → 打开
    def _paint_steps(self, w: int, h: int, s: float, pct: float, p: QPainter) -> None:
        steps = ("① 备份环境", "② 启动靶场", "③ 打开页面")
        # 步骤条跟真实步骤走；拿不到真实步骤时才退回按进度估
        if self._step >= 0:
            cur = self._step
        else:
            cur = 0 if pct < 20 else (1 if pct < 88 else 2)
        if self._done_mode:
            cur = 2
        f = QFont("Microsoft YaHei UI")
        f.setPixelSize(int(12.5 * s))
        p.setFont(f)
        p.setBrush(Qt.NoBrush)

        gap = 168 * s
        y = h - 92 * s
        x0 = w / 2.0 - gap
        for i, txt in enumerate(steps):
            col = C_TEAL if i == cur else (QColor(126, 255, 158, 200) if i < cur else C_DIM)
            dx = x0 + i * gap - 4 * s
            # 圆点
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(col))
            p.drawEllipse(QPointF(dx, y + 9 * s), 3.6 * s, 3.6 * s)
            if i == cur:      # 当前项加脉冲外圈
                r = (7 + 3 * math.sin(self._t * 4.5)) * s
                p.setBrush(QColor(col.red(), col.green(), col.blue(), 90))
                p.drawEllipse(QPointF(dx, y + 9 * s), r, r)
            p.setPen(col)
            p.drawText(QRectF(dx + 10 * s, y, 140 * s, 18 * s),
                       Qt.AlignLeft | Qt.AlignVCenter, txt)

    # -- 文字
    def _paint_text(self, w: int, h: int, cx: float, cy: float, R: float,
                    s: float, pct: float, p: QPainter) -> None:
        # 顶部小标签
        f = QFont("Microsoft YaHei UI")
        f.setPixelSize(int(11 * s))
        f.setLetterSpacing(QFont.AbsoluteSpacing, 2.4)
        p.setFont(f)
        p.setPen(QColor(96, 140, 220, 200))
        p.drawText(QRectF(0, 34 * s, w, 20 * s), Qt.AlignHCenter | Qt.AlignVCenter,
                   f"L A B   C O L L E C T I O N   T O O L   ·   {self._kind.upper()}")

        # 靶场名
        f = QFont("Microsoft YaHei UI")
        f.setPixelSize(int(30 * s))
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(C_TEXT)
        p.drawText(QRectF(0, cy - R - 116 * s, w, 44 * s), Qt.AlignHCenter | Qt.AlignVCenter,
                   self._name)

        # 状态行：优先真实文案，否则趣味轮播
        stage = self._stage
        if not stage:
            idx = min(len(STAGE_LINES) - 1, int(pct // 21))
            stage = STAGE_LINES[idx] if not self._done_mode else "命中！"
        f = QFont("Microsoft YaHei UI")
        f.setPixelSize(int(14 * s))
        p.setFont(f)
        p.setPen(C_SUB if self._ok else C_RED)
        p.drawText(QRectF(cx - 380 * s, cy + R + 88 * s, 760 * s, 26 * s),
                   Qt.AlignHCenter | Qt.AlignVCenter, stage)

        # 大号百分比
        f = QFont("Consolas")
        f.setPixelSize(int(26 * s))
        f.setWeight(QFont.Bold)
        p.setFont(f)
        col = C_GREEN if pct >= 99.5 else C_TEAL
        p.setPen(col if self._ok else C_RED)
        p.drawText(QRectF(cx - 60 * s, cy + R + 50 * s, 120 * s, 32 * s),
                   Qt.AlignHCenter | Qt.AlignVCenter, f"{int(pct):02d}%")

        # 底部小字
        f = QFont("Microsoft YaHei UI")
        f.setPixelSize(int(11 * s))
        p.setFont(f)
        p.setPen(QColor(96, 112, 138, 200))
        p.drawText(QRectF(0, h - 46 * s, w, 18 * s), Qt.AlignHCenter | Qt.AlignVCenter,
                   "备份当前环境 → 启动容器/进程 → 打开浏览器　·　按 Esc 可关闭动画（靶场照常启动）")

        # 命中印章（放在靶场名下方，不压百分比）
        if self._hit >= 0 and self._ok:
            hh = min(1.0, self._hit)
            alpha = int(max(0, min(255, 255 * (1.0 - max(0.0, hh - 0.72) / 0.5))))
            if alpha > 0:
                f = QFont("Microsoft YaHei UI")
                f.setPixelSize(int(19 * s))
                f.setWeight(QFont.Black)
                p.setFont(f)
                p.setPen(QColor(126, 255, 158, alpha))
                p.drawText(QRectF(0, cy - R - 78 * s, w, 26 * s),
                           Qt.AlignHCenter | Qt.AlignVCenter, "● 已命中靶心")

    # ---------------------------------------------------------------- 事件
    def eventFilter(self, obj, ev):  # noqa: N802
        from PySide6.QtCore import QEvent
        if obj is self.parentWidget() and ev.type() == QEvent.Resize:
            self.setGeometry(self.parentWidget().rect())
        return super().eventFilter(obj, ev)

    def keyPressEvent(self, ev) -> None:  # noqa: N802
        if ev.key() == Qt.Key_Escape:
            self._closing = True
            return
        super().keyPressEvent(ev)

    def resizeEvent(self, ev) -> None:  # noqa: N802
        win = self.parentWidget()
        if win is not None:
            self.setGeometry(win.rect())
        super().resizeEvent(ev)
