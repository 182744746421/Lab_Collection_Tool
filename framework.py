# # # """第 2 课：用布局搭出「侧边栏 + 顶栏 + 内容区」骨架。
# # #
# # # 要点（这三点是所有界面布局的地基）：
# # # 1. 不要用绝对坐标 move()，窗口一缩放就散架；用 Layout 让 Qt 帮你算位置。
# # # 2. 盒子模型：QHBoxLayout 横着排、QVBoxLayout 竖着排，可以无限嵌套。
# # # 3. addStretch() 是“弹簧”，把剩余空间吃掉；setStretch(1, 1) 是“按比例分配”。
# # #
# # # 本课故意不上色，只加浅灰底色方便看清每个区块。运行：python 02_layout.py
# # #
# # # 加餐（第 4 课的内容提前用）：侧栏会悬停伸缩——鼠标移上去展开成 224，移开收回 76。
# # # 完整版（图标、导航项、文字藏起来）见 04_hover_sidebar.py。
# # # """
# # #
# # # from __future__ import annotations
# # #
# # # import sys
# # #
# # # from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation
# # # from PySide6.QtGui import QFont
# # # from PySide6.QtWidgets import (
# # #     QApplication,
# # #     QFrame,
# # #     QHBoxLayout,
# # #     QLabel,
# # #     QMainWindow,
# # #     QVBoxLayout,
# # #     QWidget,
# # # )
# # #
# # # SIDEBAR_COLLAPSED = 76   # 收起宽度：只够放一句短提示
# # # SIDEBAR_EXPANDED = 224   # 展开宽度：和 03_style.py 一致
# # # ANIM_MS = 180            # 动画时长：160~200ms 手感最好
# # #
# # # # 占位方块和侧栏共用同一张"皮肤"
# # # CARD_QSS = (
# # #     "QFrame#cards { background: #171B23; border: 1px solid #1F2531; border-radius : 12px; }"
# # #     "QFrame#cards:hover { border: 1px solid #6C8CFF; }"
# # # )
# # #
# # #
# # # class Sidebar(QFrame):
# # #     """会悬停伸缩的侧栏：平时 76，鼠标进来变 224，出去再收回。
# # #
# # #     就三件事：
# # #     1. 宽度做成 Qt 属性 sidebarWidth，交给 QPropertyAnimation 逐帧改；
# # #     2. enterEvent 展开、leaveEvent 收回；
# # #     3. setter 里用 setFixedWidth —— 左边固定，只向右伸缩。
# # #     """
# # #
# # #     def __init__(self, parent: QWidget | None = None) -> None:
# # #         super().__init__(parent)
# # #         self.setObjectName("cards")          # 和第 2 课的占位方块共用同一张皮肤
# # #         self.setStyleSheet(CARD_QSS)
# # #
# # #         self._width = float(SIDEBAR_COLLAPSED)
# # #         self._expanded = False
# # #         self.setFixedWidth(SIDEBAR_COLLAPSED)
# # #
# # #         layout = QVBoxLayout(self)
# # #         label = QLabel("侧边栏")
# # #         label.setFont(QFont("Microsoft YaHei UI", 11))
# # #         label.setStyleSheet("color: #8B93A7;background: transparent; border: none;")
# # #         layout.addWidget(label)
# # #         layout.addStretch(1)   # 弹簧：把标签顶到最上面（侧栏内容都是从顶部排的）
# # #
# # #         # 动画只负责"把 sidebarWidth 从 A 改到 B"，逐帧调用交给 Qt 的定时器
# # #         self._anim = QPropertyAnimation(self, b"sidebarWidth", self)
# # #         self._anim.setDuration(ANIM_MS)
# # #         self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)  # 先快后慢，手感自然
# # #
# # #     # -------- 可被动画驱动的属性：动画每一帧都会调 setter
# # #     def _get_sidebar_width(self) -> float:
# # #         return self._width
# # #
# # #     def _set_sidebar_width(self, width: float) -> None:
# # #         self._width = float(width)
# # #         self.setFixedWidth(round(self._width))   # 定点：左边固定、右边伸缩
# # #
# # #     sidebarWidth = Property(float, _get_sidebar_width, _set_sidebar_width)
# # #
# # #     # -------- 展开 / 收回
# # #     def set_expanded(self, expanded: bool) -> None:
# # #         if expanded == self._expanded:
# # #             return                               # 已经在目标状态，别重复启动动画
# # #         self._expanded = expanded
# # #         self._anim.stop()                        # 打断上一次动画，从当前宽度接着走
# # #         self._anim.setStartValue(self._width)
# # #         self._anim.setEndValue(float(SIDEBAR_EXPANDED if expanded else SIDEBAR_COLLAPSED))
# # #         self._anim.start()
# # #
# # #     # -------- 鼠标进出：Qt 只在真的进出侧栏时发这两个事件，
# # #     # 鼠标在侧栏内部挪到子控件上不会触发（所以里面放按钮也不会抖）
# # #     def enterEvent(self, event) -> None:
# # #         super().enterEvent(event)
# # #         self.set_expanded(True)
# # #
# # #     def leaveEvent(self, event) -> None:
# # #         super().leaveEvent(event)
# # #         self.set_expanded(False)
# # #
# # #
# # # def box(text: str = "", height: int | None = None) -> QFrame:
# # #     """造一个占位方块，方便看清布局占了多少地方。"""
# # #     frame = QFrame()
# # #     frame.setObjectName("cards")
# # #     frame.setStyleSheet(CARD_QSS)
# # #     layout = QVBoxLayout(frame)
# # #     label = QLabel(text)
# # #     label.setFont(QFont("Microsoft YaHei UI", 11))
# # #     label.setStyleSheet("color: #8B93A7;background: transparent; border: none;")
# # #     layout.addWidget(label)
# # #     # 标签进 frame 的布局
# # #     if height is not None:
# # #         frame.setFixedHeight(height)
# # #     return frame
# # #
# # #
# # # class MainWindow(QMainWindow):
# # #     def __init__(self) -> None:
# # #         super().__init__()
# # #         self.setWindowTitle("靶场工具")
# # #         self.resize(1180, 720)
# # #
# # #         root = QWidget()
# # #         root.setObjectName("root")
# # #         root.setStyleSheet("QWidget#root{background:  #0E1014;}")
# # #         self.setCentralWidget(root)
# # #
# # #         # 最外层：左边侧栏，右边主区域
# # #         row = QHBoxLayout(root)
# # #         row.setContentsMargins(0, 0, 0, 0)
# # #         row.setSpacing(0)
# # #         # 代码	含义
# # #         # QHBoxLayout(root)	横向布局，直接挂到 root（构造传 parent = 自动 setLayout）
# # #         # margins(0,0,0,0)	默认内边距约 9px，不清零窗口四周会有一圈空隙
# # #         # spacing(0)	左右两栏之间不要缝隙
# # #
# # #         sidebar = Sidebar()          # 会悬停伸缩：鼠标移上去展开，移开收回
# # #         row.addWidget(sidebar)
# # #
# # #         # 右侧：上面顶栏，下面内容区（竖向）
# # #         right = QWidget()
# # #         column = QVBoxLayout(right)
# # #         column.setContentsMargins(0, 0, 0, 0)
# # #         column.setSpacing(0)
# # #         row.addWidget(right, 1)  # 1 = 占满剩下的空间
# # #
# # #         topbar = box(height=64)
# # #         column.addWidget(topbar)
# # #
# # #         # 内容区：留白 + 三张卡片横排 + 下面一大块
# # #         content = QWidget()
# # #         content_layout = QVBoxLayout(content)
# # #         content_layout.setContentsMargins(24, 24, 24, 24)
# # #         content_layout.setSpacing(16)
# # #         # spacing 16	content 孩子之间隔 16
# # #         column.addWidget(content, 1)
# # #
# # #         cards = QHBoxLayout()
# # #         cards.setSpacing(16)
# # #         for i in range(1, 4):
# # #             cards.addWidget(box(height=104), 1)  # 三等分
# # #         content_layout.addLayout(cards)
# # #
# # #         content_layout.addWidget(box(), 1)
# # #
# # #         # ---- 给控件加真实文字后的样子（先注释掉，熟悉了再打开看）----
# # #         # 侧边栏里其实就是一个竖排：logo、若干导航项、底部用户信息
# # #         # nav = QVBoxLayout(sidebar_contents)
# # #         # nav.addWidget(QPushButton("工作台")); ... nav.addStretch()
# # #
# # #
# # # def create_window() -> MainWindow:
# # #     return MainWindow()
# # #
# # #
# # # def main() -> None:
# # #     app = QApplication(sys.argv)
# # #     window = create_window()
# # #     window.show()
# # #     sys.exit(app.exec())
# # #
# # #
# # # if __name__ == "__main__":
# # #     main()
# # #
# # #
# # #
# # from __future__ import annotations
# # import sys
# # from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, Qt
# # from PySide6.QtGui import QFont
# # from PySide6.QtWidgets import (
# #     QApplication,
# #     QFrame,
# #     QHBoxLayout,
# #     QLabel,
# #     QMainWindow,
# #     QVBoxLayout,
# #     QWidget,
# # )
# #
# # SIDEBAR_COLLAPSED = 50   # 收起宽度0，直接消失
# # SIDEBAR_EXPANDED = 224   # 展开宽度
# # ANIM_MS = 180            # 动画时长：160~200ms 手感最好
# #
# # # 占位卡片样式（顶栏、内容卡片用，保留圆角）
# # CARD_QSS = (
# #     "QFrame#cards { background: #171B23; border: 1px solid #1F2531; border-radius : 12px; }"
# #     "QFrame#cards:hover { border: 1px solid #6C8CFF; }"
# # )
# #
# #
# # class Sidebar(QFrame):
# #     """会悬停伸缩的侧栏：平时宽度0完全消失，鼠标进来展开224，出去再收回消失。
# #      就三件事：
# #      1. 宽度做成 Qt 属性 sidebarWidth，交给 QPropertyAnimation 逐帧改；
# #      2. enterEvent 展开、leaveEvent 收回；
# #      3. setter 里用 setFixedWidth —— 左边固定，只向右伸缩。
# #      """
# #
# #     def __init__(self, parent: QWidget | None = None) -> None:
# #         super().__init__(parent)
# #         self.setObjectName("cards")
# #
# #         # 侧边栏单独样式：取消圆角，直角
# #         self.setStyleSheet(
# #             "QFrame#cards { background: #171B23; border: 1px solid #1F2531; border-radius:0px; }"
# #             "QFrame#cards:hover { border: 1px solid #6C8CFF; }"
# #         )
# #
# #         self._width = float(SIDEBAR_COLLAPSED)
# #         self._expanded = False
# #         self.setFixedWidth(SIDEBAR_COLLAPSED)
# #
# #         layout = QVBoxLayout(self)
# #         layout.setContentsMargins(0,0,0,0)  # 布局内外边距清零
# #         layout.setSpacing(16)               # 三个选项之间间距16px
# #
# #         # 三个竖排标签，整体垂直居中
# #         lab1 = QLabel("A")
# #         lab2 = QLabel("B")
# #         lab3 = QLabel("C")
# #         for lab in [lab1, lab2, lab3]:
# #             lab.setFont(QFont("Microsoft YaHei UI", 11))
# #             lab.setStyleSheet("color: #8B93A7;background: transparent; border: none;")
# #             lab.setAlignment(Qt.AlignCenter) # 文字水平居中
# #             layout.addWidget(lab)
# #
# #         layout.insertStretch(0,1) # 上方弹簧
# #         layout.addStretch(1)      # 下方弹簧，三个控件整体垂直居中
# #
# #         # 动画只负责"把 sidebarWidth 从 A 改到 B"，逐帧调用交给 Qt 的定时器
# #         self._anim = QPropertyAnimation(self, b"sidebarWidth", self)
# #         self._anim.setDuration(ANIM_MS)
# #         self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)  # 先快后慢，手感自然
# #
# #     # -------- 可被动画驱动的属性：动画每一帧都会调 setter
# #     def _get_sidebar_width(self) -> float:
# #         return self._width
# #
# #     def _set_sidebar_width(self, width: float) -> None:
# #         self._width = float(width)
# #         self.setFixedWidth(round(self._width))   # 定点：左边固定，只向右伸缩
# #         self.updateGeometry()
# #
# #         # 宽度小于等于76收起状态：隐藏文字；大于76展开：显示文字
# #         if self._width <= SIDEBAR_COLLAPSED:
# #             self.lab1.hide()
# #             self.lab2.hide()
# #             self.lab3.hide()
# #         else:
# #             self.lab1.show()
# #             self.lab2.show()
# #             self.lab3.show()
# #
# #         # 通知布局刷新，保证缩放生效
# #     sidebarWidth = Property(float, _get_sidebar_width, _set_sidebar_width)
# #
# #     # -------- 展开 / 收回
# #     def set_expanded(self, expanded: bool) -> None:
# #         if expanded == self._expanded:
# #             return                               # 已经在目标状态，别重复启动动画
# #         self._expanded = expanded
# #         self._anim.stop()                        # 打断上一次动画，从当前宽度接着走
# #         self._anim.setStartValue(self._width)
# #         self._anim.setEndValue(float(SIDEBAR_EXPANDED if expanded else SIDEBAR_COLLAPSED))
# #         self._anim.start()
# #
# #     # -------- 鼠标进出：Qt 只在真的进出侧栏时发这两个事件，
# #     # 鼠标在侧栏内部挪到子控件上不会触发（所以里面放按钮也不会抖）
# #     def enterEvent(self, event) -> None:
# #         super().enterEvent(event)
# #         self.set_expanded(True)
# #
# #     def leaveEvent(self, event) -> None:
# #         super().leaveEvent(event)
# #         self.set_expanded(False)
# #
# #
# # def box(text: str = "", height: int | None = None) -> QFrame:
# #     """造一个占位方块，方便看清布局占了多少地方。"""
# #     frame = QFrame()
# #     frame.setObjectName("cards")
# #     frame.setStyleSheet(CARD_QSS)
# #     layout = QVBoxLayout(frame)
# #     label = QLabel(text)
# #     label.setFont(QFont("Microsoft YaHei UI", 11))
# #     label.setStyleSheet("color: #8B93A7;background: transparent; border: none;")
# #     label.setAlignment(Qt.AlignCenter)
# #     layout.addWidget(label)
# #     # 标签进 frame 的布局
# #     if height is not None:
# #         frame.setFixedHeight(height)
# #     return frame
# #
# #
# # class MainWindow(QMainWindow):
# #     def __init__(self) -> None:
# #         super().__init__()
# #         self.setWindowTitle("靶场工具")
# #         self.resize(1180, 720)
# #
# #         root = QWidget()
# #         root.setObjectName("root")
# #         root.setStyleSheet("QWidget#root{background:  #0E1014;}")
# #         self.setCentralWidget(root)
# #
# #         # 最外层：左边侧栏，右边主区域
# #         row = QHBoxLayout(root)
# #         row.setContentsMargins(0, 0, 0, 0)
# #         row.setSpacing(0)
# #         # 代码    含义
# #         # QHBoxLayout(root) 横向布局，直接挂到 root（构造传 parent = 自动 setLayout）
# #         # margins(0,0,0,0)  默认内边距约 9px，不清零窗口四周会有一圈空隙
# #         # spacing(0)    左右两栏之间不要缝隙
# #
# #         sidebar = Sidebar()
# #         # 会悬停伸缩：鼠标移上去展开，移开收回直接消失
# #         row.addWidget(sidebar)
# #
# #         # 右侧：上面顶栏，下面内容区（竖向）
# #         right = QWidget()
# #         column = QVBoxLayout(right)
# #         column.setContentsMargins(0, 0, 0, 0)
# #         column.setSpacing(0)
# #         row.addWidget(right, 1)  # 1 = 占满剩下的空间
# #
# #         topbar = box("顶栏", height=64)
# #         column.addWidget(topbar)
# #
# #         # 内容区：留白 + 三张卡片横排 + 下面一大块
# #         content = QWidget()
# #         content_layout = QVBoxLayout(content)
# #         content_layout.setContentsMargins(24, 24, 24, 24)
# #         content_layout.setSpacing(16)
# #         # spacing 16    content 孩子之间隔 16
# #         column.addWidget(content, 1)
# #
# #         cards = QHBoxLayout()
# #         cards.setSpacing(16)
# #         for i in range(1, 4):
# #             cards.addWidget(box(f"卡片{i}", height=104), 1)  # 三等分
# #         content_layout.addLayout(cards)
# #
# #         content_layout.addWidget(box("内容区主体"), 1)
# #
# #         # ---- 给控件加真实文字后的样子（先注释掉，熟悉了再打开看）----
# #         # 侧边栏里其实就是一个竖排：logo、若干导航项、底部用户信息
# #         # nav = QVBoxLayout(sidebar_contents)
# #
# #
# # if __name__ == "__main__":
# #     app = QApplication(sys.argv)
# #     win = MainWindow()
# #     win.show()
# #     sys.exit(app.exec())
from __future__ import annotations
import sys
from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, Qt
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

SIDEBAR_COLLAPSED = 32   # 收起宽度76，只显示图标，文字隐藏
SIDEBAR_EXPANDED = 76   # 展开宽度224，文字显示
ANIM_MS = 180            # 动画时长：160~200ms 手感最好

# # 占位卡片样式（顶栏、内容卡片用，保留圆角）
# CARD_QSS = (
#     "QFrame#cards { background: #171B23; border: 1px solid #1F2531; border-radius : 12px; }"
#     "QFrame#cards:hover { border: 1px solid #6C8CFF; }"
# )


class Sidebar(QFrame):
    """会悬停伸缩的侧栏：平时 76，鼠标进来变 224，出去再收回。
     就三件事：
     1. 宽度做成 Qt 属性 sidebarWidth，交给 QPropertyAnimation 逐帧改；
     2. enterEvent 展开、leaveEvent 收回；
     3. setter 里用 setFixedWidth —— 左边固定，只向右伸缩。
     """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("cards")

        # 侧边栏单独样式：取消圆角，直角
        self.setStyleSheet(
            "QFrame#cards { background: #171B23; border: 1px solid #1F2531; border-radius:0px; }"
            "QFrame#cards:hover { border: 1px solid #6C8CFF; }"
        )

        self._width = float(SIDEBAR_COLLAPSED)
        self._expanded = False
        self.setFixedWidth(SIDEBAR_COLLAPSED)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)  # 布局内外边距清零
        layout.setSpacing(16)               # 三个选项之间间距16px

        # 三个竖排标签，整体垂直居中
        self.lab1 = QLabel("侧")
        self.lab2 = QLabel("边")
        self.lab3 = QLabel("栏")
        for lab in [self.lab1, self.lab2, self.lab3]:
            lab.setFont(QFont("Microsoft YaHei UI", 11))
            lab.setStyleSheet("color: #8B93A7;background: transparent; border: none;")
            lab.setAlignment(Qt.AlignCenter) # 文字水平居中
            layout.addWidget(lab)

        layout.insertStretch(0,1) # 上方弹簧
        layout.addStretch(1)      # 下方弹簧，三个控件整体垂直居中

        # 动画只负责"把 sidebarWidth 从 A 改到 B"，逐帧调用交给 Qt 的定时器
        self._anim = QPropertyAnimation(self, b"sidebarWidth", self)
        self._anim.setDuration(ANIM_MS)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)  # 先快后慢，手感自然

    # -------- 可被动画驱动的属性：动画每一帧都会调 setter
    def _get_sidebar_width(self) -> float:
        return self._width

    def _set_sidebar_width(self, width: float) -> None:
        self._width = float(width)
        self.setFixedWidth(round(self._width))   # 定点：左边固定，只向右伸缩
        self.updateGeometry()                    # 通知布局刷新，保证缩放生效

        # 宽度小于等于76收起状态：隐藏文字；大于76展开：显示文字
        if self._width > SIDEBAR_COLLAPSED:
            self.lab1.hide()
            self.lab2.hide()
            self.lab3.hide()
        else:
            self.lab1.show()
            self.lab2.show()
            self.lab3.show()

    sidebarWidth = Property(float, _get_sidebar_width, _set_sidebar_width)

    # -------- 展开 / 收回
    def set_expanded(self, expanded: bool) -> None:
        if expanded == self._expanded:
            return                               # 已经在目标状态，别重复启动动画
        self._expanded = expanded
        self._anim.stop()                        # 打断上一次动画，从当前宽度接着走
        self._anim.setStartValue(self._width)
        self._anim.setEndValue(float(SIDEBAR_EXPANDED if expanded else SIDEBAR_COLLAPSED))
        self._anim.start()

    # -------- 鼠标进出：Qt 只在真的进出侧栏时发这两个事件，
    # 鼠标在侧栏内部挪到子控件上不会触发（所以里面放按钮也不会抖）
    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self.set_expanded(True)

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self.set_expanded(False)


# def box(text: str = "", height: int | None = None) -> QFrame:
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
#     # 标签进 frame 的布局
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
        root.setStyleSheet("QWidget#root{background:  #0E1014;}")
        self.setCentralWidget(root)

        # 最外层：左边侧栏，右边主区域
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        # 代码    含义
        # QHBoxLayout(root) 横向布局，直接挂到 root（构造传 parent = 自动 setLayout）
        # margins(0,0,0,0)  默认内边距约 9px，不清零窗口四周会有一圈空隙
        # spacing(0)    左右两栏之间不要缝隙

        sidebar = Sidebar()
        # 会悬停伸缩：鼠标移上去展开，移开收回
        row.addWidget(sidebar)

        # 右侧：上面顶栏，下面内容区（竖向）
        right = QWidget()
        column = QVBoxLayout(right)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        row.addWidget(right, 1)  # 1 = 占满剩下的空间

        # topbar = box("顶栏", height=64)
        # column.addWidget(topbar)

        # # 内容区：留白 + 三张卡片横排 + 下面一大块
        # content = QWidget()
        # content_layout = QVBoxLayout(content)
        # content_layout.setContentsMargins(24, 24, 24, 24)
        # content_layout.setSpacing(16)
        # # spacing 16    content 孩子之间隔 16
        # column.addWidget(content, 1)
        #
        # cards = QHBoxLayout()
        # cards.setSpacing(16)
        # for i in range(1, 4):
        #     cards.addWidget(box(f"卡片{i}", height=104), 1)  # 三等分
        # content_layout.addLayout(cards)
        #
        # content_layout.addWidget(box("内容区主体"), 1)

        # ---- 给控件加真实文字后的样子（先注释掉，熟悉了再打开看）----
        # 侧边栏里其实就是一个竖排：logo、若干导航项、底部用户信息
        # nav = QVBoxLayout(sidebar_contents)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())