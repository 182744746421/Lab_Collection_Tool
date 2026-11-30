import PySide6
import rom
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout,
    QVBoxLayout, QPushButton, QStackedWidget, QSpacerItem, QSizePolicy, QLabel, QMessageBox, QToolButton
)
from PySide6.QtCore import Qt, QPoint, QTimer,QPropertyAnimation, QEasingCurve
from PySide6.QtNetwork import QLocalServer, QLocalSocket
import sys
import os
import subprocess
from circular_progress import CircularProgress

# ========== 单实例锁（放在最顶部） ==========
APP_ID = "toolkit_20261127_001"
local_socket = QLocalSocket()
local_socket.connectToServer(APP_ID)
if local_socket.waitForConnected(100):
    local_socket.write(b"show")
    local_socket.waitForBytesWritten()
    sys.exit(0)
local_socket.close()
server = QLocalServer()
server.removeServer(APP_ID)
server.listen(APP_ID)
# ========== 单实例锁（放在最顶部） ==========
def run_script(self):
    self.prog_win = CircularProgress(
        r"G:\the location of software\dns_tool.bl.py",
        "https://portswigger.net/web-security"
    )
    self.prog_win.show()
    self.prog_win.start_script()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("靶场集合器")
        self.resize(1100,720)
        self.setWindowFlags(Qt.FramelessWindowHint)#无边框标记
        self._drag_pos = QPoint()#`QPoint` 存坐标点；用来记录鼠标按下时的位置，实现拖动窗口功能

        # 主根容器
        root_widget = QWidget()#新建空白容器，作为整个窗口的根面板
        self.setCentralWidget(root_widget)#给根容器绑定垂直布局（控件从上往下排
        root_layout = QVBoxLayout(root_widget)#给根容器绑定垂直布局（控件从上往下排
        root_layout.setContentsMargins(0,0,0,0)#布局四边留白设为 0，消除默认边距
        root_layout.setSpacing(0)#控件之间间距设为 0，让标题栏和下方面板紧贴在一起

        # ========== 白色上边框（标题栏） ==========
        title_bar = QWidget()
        title_bar.setFixedHeight(40)
        title_bar.setStyleSheet("background-color:#ffffff;")
        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(12,0,8,0)#上下左右留白
        title_layout.setSpacing(8)#

        title_label = QLabel("软件")
        title_label.setStyleSheet("color:#000000; font-size:13px;")#文字
        title_layout.addWidget(title_label)
        title_layout.addSpacerItem(QSpacerItem(20,20,QSizePolicy.Expanding,QSizePolicy.Minimum))

        # 控制按钮
        self.btn_min = QPushButton("－")
        self.btn_max = QPushButton("□")
        self.btn_close = QPushButton("×")
        for b in [self.btn_min, self.btn_max, self.btn_close]:
            b.setFixedSize(30, 24)
            b.setStyleSheet("""
                QPushButton{border:none; font-size:14px; color:#333; background:#fff;}
                QPushButton:hover{background:#dddddd;}
            """)
        self.btn_close.setStyleSheet("""
            QPushButton{border:none; font-size:14px; color:#333; background:#fff;}
            QPushButton:hover{background:#e04343; color:white;}
        """)
        self.btn_min.clicked.connect(self.showMinimized)
        self.btn_max.clicked.connect(self.toggle_max)
        self.btn_close.clicked.connect(self.close)
        title_layout.addWidget(self.btn_min)
        title_layout.addWidget(self.btn_max)
        title_layout.addWidget(self.btn_close)

        # ========== 下方主体区域（侧边栏 + 箭头按钮 + 页面栈） ==========
        body_widget = QWidget()
        body_layout = QHBoxLayout(body_widget)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        # 左侧侧边栏
        self.sidebar = QWidget()
        # 去掉 setFixedWidth
        self.sidebar.setMaximumWidth(70)
        self.sidebar.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Expanding)
        self.sidebar.setStyleSheet("background-color:#2b2b2b;")
        side_layout = QVBoxLayout(self.sidebar)
        side_layout.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        side_layout.setSpacing(12)
        side_layout.setContentsMargins(0, 5, 0, 20)

        for i in range(5):
            btn = QPushButton(f"菜单{i + 1}")
            btn.setFixedHeight(50)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            side_layout.addWidget(btn)
        side_layout.addSpacerItem(QSpacerItem(20, 40, QSizePolicy.Minimum, QSizePolicy.Expanding))
        btn_setting = QPushButton("设置")
        btn_setting.setFixedHeight(50)
        btn_setting.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        btn_setting.setStyleSheet("""
        QPushButton{
            background:transparent;
            color:#ffffff;
            border:0px;
            border-radius:8px;
        }
        QPushButton:hover{
            background:#4068b3;
        }
        """)
        btn_setting.clicked.connect(lambda: self.stack.setCurrentIndex(5))
        side_layout.addWidget(btn_setting)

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

        def toggle_sidebar():
            if self.sidebar_expanded:
                self.sidebar_anim.setStartValue(70)
                self.sidebar_anim.setEndValue(0)
                self.toggle_btn.setText("→")
            else:
                self.sidebar_anim.setStartValue(0)
                self.sidebar_anim.setEndValue(70)
                self.toggle_btn.setText("←")
            self.sidebar_anim.start()
            self.sidebar_expanded = not self.sidebar_expanded

        self.toggle_btn.clicked.connect(toggle_sidebar)

        # 右侧页面栈
        self.stack = QStackedWidget()
        self.stack.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        for _ in range(5):
            page = QWidget()
            page.setStyleSheet("background-color:#383838;")
            self.stack.addWidget(page)

        page_setting = QWidget()
        page_setting.setStyleSheet("background-color:#383838;")
        set_layout = QVBoxLayout(page_setting)
        btn_run = QPushButton("启动")
        btn_run.setFixedSize(500, 45)
        btn_run.setStyleSheet("""
        QPushButton{
            background:rgba(255,255,255,35);
            color:#ffffff;
            border:1px solid black;
            border-radius:6px;
        }
        QPushButton:hover{
            background:rgba(255,255,60);
        }
        """)

        def run_script():
            self.prog_win = CircularProgress(
                r"G:\the location of software\dns_tool.bl.py",
                "https://portswigger.net/web-security"
            )
            self.prog_win.show()
            self.prog_win.start_script()

        btn_run.clicked.connect(run_script)
        set_layout.addWidget(btn_run)
        self.stack.addWidget(page_setting)

        body_layout.addWidget(self.sidebar)
        body_layout.addWidget(self.toggle_btn)
        body_layout.addWidget(self.stack)

        root_layout.addWidget(title_bar)
        root_layout.addWidget(body_widget)
        self.title_bar = title_bar

    def toggle_max(self):
        if self.isMaximized():
            self.showNormal()
            self.btn_max.setText("□")
        else:
            self.showMaximized()
            self.btn_max.setText("🗖")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.title_bar.underMouse():
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton and self.title_bar.underMouse():
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())
