from __future__ import annotations
import sys
from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, Qt, QSize
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QStackedWidget
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QVBoxLayout,
    QWidget,
    QToolButton,
    QSizePolicy, QStackedWidget
)
from page_menu import PageMenu
from page_proxy import PageProxy
from page_setting import PageSetting
import os

SIDEBAR_COLLAPSED = 32
SIDEBAR_EXPANDED = 60
ANIM_MS = 180
ICON_SIZE = QSize(24, 24)
BTN_HEIGHT = 70#三个侧边按钮高度

# # 占位卡片样式（顶栏、内容卡片用，保留圆角）
# CARD_QSS = (
#     "QFrame#cards { background: #171B23; border: 1px solid #1F2531; border-radius : 12px; }"
#     "QFrame#cards:hover { border: 1px solid #6C8CFF; }"
# )

class Sidebar(QFrame):
    """会悬停伸缩的侧栏：平时 32，鼠标进来变 60，出去再收回。
     按钮在侧边栏可用区域内水平居中
     """
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("cards")

        self.setStyleSheet(
            "QFrame#cards { background: #171B23; border: 1px solid #1F2531; border-radius:0px; }"
            "QFrame#cards:hover { border: 1px solid #6C8CFF; }"
            "QToolButton{"
            "color:#8B93A7;"
            "background:transparent;"
            "border:none;"
            "padding:4px 0;"
            "font-size:14px;"
            "}"
            "QToolButton:hover{background:#222835;color:#fff;}"
        )

        self._width = float(SIDEBAR_COLLAPSED)
        self._expanded = False
        self.setFixedWidth(SIDEBAR_COLLAPSED)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(100)

        self.lab1 = QLabel("侧")
        self.lab2 = QLabel("边")
        self.lab3 = QLabel("栏")
        for lab in [self.lab1, self.lab2, self.lab3]:
            lab.setFont(QFont("Microsoft YaHei UI", 11))
            lab.setStyleSheet("color: #8B93A7;background: transparent; border: none;")
            lab.setAlignment(Qt.AlignCenter)
            layout.addWidget(lab)

        def create_btn(icon_path: str, text: str):
            btn = QToolButton()
            btn.setText(text)
            btn.setIcon(QIcon(icon_path))
            btn.setIconSize(ICON_SIZE)
            btn.setFixedHeight(BTN_HEIGHT)
            btn.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            return btn

        base_dir = os.path.dirname(os.path.abspath(__file__))

        icon_menu = os.path.join(base_dir, "png", "menu_icon.png")
        icon_server = os.path.join(base_dir, "png", "server_icon.png")
        icon_setting = os.path.join(base_dir, "png", "setting_icon.png")

        self.btn_menu = create_btn(icon_path=icon_menu, text="菜单")
        self.btn_proxy = create_btn(icon_path=icon_server, text="代理")
        self.btn_setting = create_btn(icon_path=icon_setting, text="设置")

        # 嵌套水平布局实现【侧边栏内水平居中】
        for btn in [self.btn_menu, self.btn_proxy, self.btn_setting]:
            h = QHBoxLayout()
            h.addStretch(1)
            h.addWidget(btn)
            h.addStretch(1)
            layout.addLayout(h)

        layout.insertStretch(0,1)
        layout.addStretch(1)

        self.btn_menu.hide()
        self.btn_proxy.hide()
        self.btn_setting.hide()

        self._anim = QPropertyAnimation(self, b"sidebarWidth")
        self._anim.setDuration(ANIM_MS)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _get_sidebar_width(self) -> float:
        return self._width

    def _set_sidebar_width(self, width: float) -> None:
        self._width = float(width)
        self.setFixedWidth(round(self._width))
        self.updateGeometry()

        if self._width > SIDEBAR_COLLAPSED:
            self.lab1.hide()
            self.lab2.hide()
            self.lab3.hide()
            self.btn_menu.show()
            self.btn_proxy.show()
            self.btn_setting.show()
        else:
            self.lab1.show()
            self.lab2.show()
            self.lab3.show()
            self.btn_menu.hide()
            self.btn_proxy.hide()
            self.btn_setting.hide()

    sidebarWidth = Property(float, _get_sidebar_width, _set_sidebar_width)

    def set_expanded(self, expanded: bool) -> None:
        if expanded == self._expanded:
            return
        self._expanded = expanded
        self._anim.stop()
        self._anim.setStartValue(self._width)
        self._anim.setEndValue(float(SIDEBAR_EXPANDED if expanded else SIDEBAR_COLLAPSED))
        self._anim.start()

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self.set_expanded(True)

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self.set_expanded(False)

# def box(text: str = "", height: int | None = None) -> QWidget:
#     """造一个占位方块，方便看清布局占了多少地方。"""
#     frame = QFrame()
#     frame.setObjectName("cards")
#     frame.setStyleSheet(CARD_QSS)
#     layout = QVBoxLayout(frame)
#     label = QLabel(text)
#     label.setFont(QFont("Microsoft YaHei UI", 11))
#     label.setStyleSheet("color: #8B93A7;background: transparent; border: none;")
#     label.setAlignment(Qt.AlignCenter)
#     layout.addWidget(label)
#     if height is not None:
#         frame.setFixedHeight(height)
#     return frame

class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("靶场工具")
        self.resize(1180, 720)

        root = QWidget()
        root.setObjectName("root")
        root.setStyleSheet("QWidget#root{background: #0E1014;}")
        self.setCentralWidget(root)

        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)

        sidebar = Sidebar()
        row.addWidget(sidebar)

        right = QWidget()
        column = QVBoxLayout(right)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)

        # ==========插入开始==========
        self.stacked = QStackedWidget()
        self.page_menu = PageMenu()
        self.page_proxy = PageProxy()
        self.page_setting = PageSetting()
        self.stacked.addWidget(self.page_menu)
        self.stacked.addWidget(self.page_proxy)
        self.stacked.addWidget(self.page_setting)
        column.addWidget(self.stacked)
        row.addWidget(right, stretch=1)

        # 按钮切换绑定
        sidebar.btn_menu.clicked.connect(lambda: self.stacked.setCurrentIndex(0))
        sidebar.btn_proxy.clicked.connect(lambda: self.stacked.setCurrentIndex(1))
        sidebar.btn_setting.clicked.connect(lambda: self.stacked.setCurrentIndex(2))
        # ==========插入结束==========


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())
