import os
import sys
import math
import random
import webbrowser
from PySide6.QtWidgets import QWidget
from PySide6.QtCore import QProcess, Qt, QTimer, QRectF
from PySide6.QtGui import QPainter, QPen, QColor, QFont

class CircularProgress(QWidget):
    def __init__(self, target_py, url):
        super().__init__()
        self.target_py = target_py
        self.url = url

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)

        self.win_size = 240
        self.circle_margin = 28
        self.ring_width = 10
        self.resize(self.win_size, self.win_size)

        self.timer = QTimer()
        self.timer.timeout.connect(self.animate)
        self.current_val = 0

        self.emoji_pool = ["😌", "😯", "😆", "😒", "😵", "🤔", "🙂"]
        self.progress_emoji = random.choice(self.emoji_pool)

        self.loading_speed = 1000 / 21
        self.sway_speed = self.loading_speed * 11

        bottom_positions = [
            (self.win_size * 0.30, self.win_size * 0.74),
            (self.win_size * 0.50, self.win_size * 0.78),
            (self.win_size * 0.70, self.win_size * 0.74),
        ]

        base_direction = random.choice([-1, 1])
        directions = [base_direction, base_direction, base_direction]
        if random.random() < 0.5:
            directions[0] = -base_direction
        else:
            directions[1] = -base_direction

        self.bottom_emojis = []
        for i, (x, y) in enumerate(bottom_positions):
            self.bottom_emojis.append({
                "x": x,
                "y": y,
                "emoji": random.choice(self.emoji_pool),
                "angle": 0,
                "amplitude": 20,
                "direction": directions[i],
            })

    def showEvent(self, event):
        super().showEvent(event)
        self.raise_()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        center = self.win_size / 2
        outer_rect = QRectF(self.circle_margin, self.circle_margin,
                            self.win_size - self.circle_margin * 2,
                            self.win_size - self.circle_margin * 2)

        painter.setBrush(QColor(120, 120, 120, 110))
        painter.setPen(Qt.NoPen)
        inner_r = (self.win_size - self.circle_margin * 2) / 2 - 26
        painter.drawEllipse(QRectF(center - inner_r, center - inner_r,
                                   inner_r * 2, inner_r * 2))

        pen_bg = QPen(QColor(200, 200, 200), self.ring_width)
        pen_bg.setCapStyle(Qt.RoundCap)
        painter.setPen(pen_bg)
        painter.drawArc(outer_rect, 90 * 16, -360 * 16)

        pen_prog = QPen(QColor(220, 70, 70), self.ring_width)
        pen_prog.setCapStyle(Qt.RoundCap)
        painter.setPen(pen_prog)
        progress_angle = int(self.current_val / 100 * 360 * 16)
        painter.drawArc(outer_rect, 90 * 16, -progress_angle)

        painter.setPen(QColor(255, 255, 255))
        font_big = QFont()
        font_big.setPointSize(int(self.win_size * 0.18))
        painter.setFont(font_big)
        painter.drawText(outer_rect, Qt.AlignCenter, f"{self.current_val}%")

        painter.setPen(QColor(70, 220, 150))
        font_small = QFont()
        font_small.setPointSize(int(self.win_size * 0.045))
        painter.setFont(font_small)
        painter.drawText(QRectF(0, self.win_size / 2 + 8, self.win_size, 60),
                         Qt.AlignCenter, "COMPLETED")

        r = center - self.circle_margin
        rad = math.radians(90 - self.current_val * 3.6)
        cx = center + r * math.cos(rad)
        cy = center - r * math.sin(rad)
        font_emoji = QFont()
        font_emoji.setPointSize(int(self.win_size * 0.09))#环绕笑脸大小
        painter.setFont(font_emoji)
        painter.drawText(QRectF(cx - 16, cy - 16, 32, 32),
                         Qt.AlignCenter, self.progress_emoji)

        font_bottom = QFont()
        font_bottom.setPointSize(int(self.win_size * 0.06))
        painter.setFont(font_bottom)

        for item in self.bottom_emojis:
            painter.save()
            painter.translate(item["x"], item["y"])
            painter.rotate(item["angle"])
            painter.drawText(QRectF(-16, -16, 32, 32),
                             Qt.AlignCenter, item["emoji"])
            painter.restore()

    def animate(self):
        if self.current_val < 100:
            self.current_val += 1
            self.update()
            for item in self.bottom_emojis:
                item["angle"] += item["direction"] * 1.2
                if abs(item["angle"]) > item["amplitude"]:
                    item["direction"] *= -1
        else:
            self.timer.stop()
            self.close()
            webbrowser.open(self.url)

    def start_script(self):
        if not os.path.exists(self.target_py):
            self.close()
            webbrowser.open(self.url)
            return
        p = QProcess()
        p.setProgram(sys.executable)
        p.setArguments([self.target_py])
        p.start()
        self.timer.start(21)

if __name__ == "__main__":
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    w = CircularProgress(r"G:\the location of software\dns_tool.bl.py", "https://portswigger.net/web-security")
    w.show()
    w.start_script()
    sys.exit(app.exec())
