"""第 2 课：用布局搭出「侧边栏 + 顶栏 + 内容区」骨架。

要点（这三点是所有界面布局的地基）：
1. 不要用绝对坐标 move()，窗口一缩放就散架；用 Layout 让 Qt 帮你算位置。
2. 盒子模型：QHBoxLayout 横着排、QVBoxLayout 竖着排，可以无限嵌套。
3. addStretch() 是“弹簧”，把剩余空间吃掉；setStretch(1, 1) 是“按比例分配”。

本课故意不上色，只加浅灰底色方便看清每个区块。运行：python 02_layout.py
"""

from __future__ import annotations

import sys

from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QVBoxLayout,
    QWidget,
)

SIDEBAR_WIDTH = 150


def box(text: str, height: int | None = None) -> QFrame:
    """造一个占位方块，方便看清布局占了多少地方。"""
    frame = QFrame()
    frame.setObjectName("cards")
    frame.setStyleSheet(
        "QFrame#cards { background: #171B23; border: 1px solid #1F2531; border-radius : 12px; }"
        "QFrame#cards:hover { border: 1px solid #6C8CFF; }"
    )
    layout = QVBoxLayout(frame)
    label = QLabel(text)
    label.setFont(QFont("Microsoft YaHei UI", 11))
    label.setStyleSheet("color: #8B93A7;background: transparent; border: none;")
    layout.addWidget(label)
    # 标签进 frame 的布局
    if height is not None:
        frame.setFixedHeight(height)
    return frame


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("靶场工具")
        self.resize(1180, 720)

        root = QWidget()
        root.setObjectName("root")
        root.setStyleSheet("QWidget#root{background:  #0E1014;}")
        self.setCentralWidget(root)

        # 最外层：左边侧栏，右边主区域
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        # 代码	含义
        # QHBoxLayout(root)	横向布局，直接挂到 root（构造传 parent = 自动 setLayout）
        # margins(0,0,0,0)	默认内边距约 9px，不清零窗口四周会有一圈空隙
        # spacing(0)	左右两栏之间不要缝隙

        sidebar = box(f"侧边栏（固定 {SIDEBAR_WIDTH}px）")
        sidebar.setFixedWidth(SIDEBAR_WIDTH)
        row.addWidget(sidebar)

        # 右侧：上面顶栏，下面内容区（竖向）
        right = QWidget()
        column = QVBoxLayout(right)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        row.addWidget(right, 1)  # 1 = 占满剩下的空间

        topbar = box("顶栏（固定高度 64px）", height=64)
        column.addWidget(topbar)

        # 箭头切换按钮
        self.toggle_btn = QToolButton()
        self.toggle_btn.setText("←")
        self.toggle_btn.setFixedWidth(18)
        self.toggle_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)
        self.toggle_btn.setStyleSheet("""
        QToolButton{
            background:#121212;
            color:#D4AF37;
            border:none;
            font-size:14px;
        }
        QToolButton:hover{
            background:#4068b3;
        }
        """)
        self.sidebar_expanded = True
        # 动画目标改成 maximumWidth
        self.sidebar_anim = QPropertyAnimation(self.sidebar, b"maximumWidth")
        self.sidebar_anim.setDuration(220)
        self.sidebar_anim.setEasingCurve(QEasingCurve.OutCubic)
        # 内容区：留白 + 三张卡片横排 + 下面一大块
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(24, 24, 24, 24)
        content_layout.setSpacing(16)
        # spacing 16	content 孩子之间隔 16
        column.addWidget(content, 1)

        cards = QHBoxLayout()
        cards.setSpacing(16)
        for i in range(1, 4):
            cards.addWidget(box(f"卡片 {i}", height=104), 1)  # 三等分
        content_layout.addLayout(cards)

        content_layout.addWidget(box("主内容区（占满剩余高度）"), 1)

        # ---- 给控件加真实文字后的样子（先注释掉，熟悉了再打开看）----
        # 侧边栏里其实就是一个竖排：logo、若干导航项、底部用户信息
        # nav = QVBoxLayout(sidebar_contents)
        # nav.addWidget(QPushButton("工作台")); ... nav.addStretch()


def create_window() -> MainWindow:
    return MainWindow()


def main() -> None:
    app = QApplication(sys.argv)
    window = create_window()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()



# 类	是什么
# QWidget	最基础的控件，一块空白区域（所有控件的祖宗）
# QFrame	QWidget 的子类，多了边框能力（本课拿它画虚线框）
# QLabel	显示文字
# QHBoxLayout	横向布局
# QVBoxLayout	纵向布局
# QMainWindow	主窗口

# stretch 是"份数"