from __future__ import annotations
import sys
import ctypes
import os
from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, Qt, QSize
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QVBoxLayout,
    QWidget,
    QToolButton,
    QSizePolicy,
    QMessageBox, QStackedWidget
)
from page_menu import PageMenu
from page_proxy import PageProxy
from page_setting import PageSetting

SIDEBAR_COLLAPSED = 32
SIDEBAR_EXPANDED = 60
ANIM_MS = 180
ICON_SIZE = QSize(24, 24)
BTN_HEIGHT = 70


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def elevate():
    script_path = os.path.realpath(__file__)
    exe_path = sys.executable
    # 直接传脚本路径，不再拼接argv[1:]，规避参数错乱
    ret = ctypes.windll.shell32.ShellExecuteW(
        None,
        "runas",
        exe_path,
        f'"{script_path}"',
        os.path.dirname(script_path),
        1
    )
    if ret <= 32:
        QMessageBox.critical(None, "权限失败", "获取管理员授权失败，请手动以管理员权限启动程序！")
        sys.exit(1)
    sys.exit(0)


class Sidebar(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("cards")
        self._icon_paths: dict[str, str] = {}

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
        layout.setContentsMargins(0, 0, 0, 0)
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
            self._icon_paths[text] = icon_path
            try:
                from core.theme import current_mode
                from core.widgets import tinted_icon
                btn.setIcon(tinted_icon(icon_path) if current_mode() == "light"
                            else QIcon(icon_path))
            except Exception:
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

        for btn in [self.btn_menu, self.btn_proxy, self.btn_setting]:
            h = QHBoxLayout()
            h.addStretch(1)
            h.addWidget(btn)
            h.addStretch(1)
            layout.addLayout(h)

        layout.insertStretch(0, 1)
        layout.addStretch(1)

        self.btn_menu.hide()
        self.btn_proxy.hide()
        self.btn_setting.hide()

        try:
            from core.theme import register_restyler
            register_restyler(self)
        except Exception:
            pass

        self._anim = QPropertyAnimation(self, b"sidebarWidth")
        self._anim.setDuration(ANIM_MS)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def apply_theme(self) -> None:
        """切浅色/深色时把侧栏图标重新染色（白图标在浅色下看不见）"""
        try:
            from core.theme import current_mode
            from core.widgets import tinted_icon
            light = current_mode() == "light"
            for btn in (self.btn_menu, self.btn_proxy, self.btn_setting):
                path = self._icon_paths.get(btn.text(), "")
                if not path:
                    continue
                btn.setIcon(tinted_icon(path, "#3A4150" if light else "#E7EBF5"))
        except Exception:
            pass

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


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        try:                                   # 直接实例化 MainWindow 时也能用上新提示框
            from core import dialogs as _dialogs
            _dialogs.install()
        except Exception:
            pass
        if not is_admin():
            elevate()

        self.setWindowTitle("靶场工具")
        self.resize(1180, 720)

        root = QWidget()
        root.setObjectName("root")
        root.setStyleSheet("QWidget#root{background:#11141a;}")

        main_layout = QHBoxLayout(root)
        main_layout.setContentsMargins(0,0,0,0)
        main_layout.setSpacing(0)

        self.sidebar = Sidebar()
        self.stack = QStackedWidget()

        self.page_menu = PageMenu()
        self.page_proxy = PageProxy()
        self.page_setting = PageSetting()

        self.stack.addWidget(self.page_menu)
        self.stack.addWidget(self.page_proxy)
        self.stack.addWidget(self.page_setting)

        self.sidebar.btn_menu.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.sidebar.btn_proxy.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        self.sidebar.btn_setting.clicked.connect(lambda: self.stack.setCurrentIndex(2))

        main_layout.addWidget(self.sidebar)
        main_layout.addWidget(self.stack)

        self.setCentralWidget(root)

        try:
            from core.theme import register_restyler
            register_restyler(self)
        except Exception:
            pass

    # ------------------------------------------------------------
    # 原生标题栏 / 上边框：刷成界面底色，深色下不再突兀
    # ------------------------------------------------------------
    def apply_theme(self) -> None:
        try:
            from core.theme import current_mode, palette
            from core.winframe import apply_frame
            c = palette()
            apply_frame(self, current_mode() == "dark", c["page"], c["text"])
        except Exception:
            pass

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.apply_theme()

    # ------------------------------------------------------------
    # 单实例：被第二个进程唤醒时，把已有窗口叫到前台
    # ------------------------------------------------------------
    def bring_to_front(self) -> None:
        try:
            if self.isMinimized():
                self.showNormal()
            else:
                self.show()
            self.raise_()
            self.activateWindow()
            self.setWindowState((self.windowState() & ~Qt.WindowMinimized) | Qt.WindowActive)
        except Exception:
            pass

    # ------------------------------------------------------------
    # 退出收尾：本工具开出去的代理一律收掉，不留残留
    # ------------------------------------------------------------
    def closeEvent(self, event) -> None:
        try:
            si = getattr(self, "_single_instance", None)
            if si is not None:
                si.stop()
        except Exception:
            pass
        try:
            self._shutdown_proxies()
        except Exception:
            pass
        try:
            from core import local_lab
            local_lab.shutdown_all()
        except Exception:
            pass
        super().closeEvent(event)

    def _shutdown_proxies(self) -> None:
        import re

        try:
            from core.bridge import shared_bridge
            from core.config import load_config
            from core.logbus import log
            from core.proxy import (disable_windows_proxy, read_system_proxy,
                                    restore_system_proxy)
        except Exception:
            return

        # 1) 系统代理如果还指着我们起的本地桥，就还原/关闭
        try:
            info = read_system_proxy()
            ports = {int(m) for m in re.findall(r"127\.0\.0\.1:(\d{2,5})",
                                                f"{info.get('raw') or ''} {info.get('http') or ''} "
                                                f"{info.get('https') or ''}")}
            ours = {p for p in ports if 15800 <= p <= 15900}
            b = shared_bridge()
            if b is not None and getattr(b, "port", None):
                ours.add(int(b.port))
            if info.get("enable") and ours:
                backup = (load_config() or {}).get("sys_proxy_backup") or {}
                ok, msg = (restore_system_proxy(backup) if backup
                           else disable_windows_proxy())
                log(f"退出：系统代理已{'恢复原设置' if ok and backup else '关闭'}"
                    f"{'' if ok else '（失败：' + msg + '）'}", "ok" if ok else "error")
            elif info.get("enable") and info.get("raw") in ("", None):
                pass
        except Exception:
            pass

        # 2) 停本地 HTTP 桥
        try:
            b = shared_bridge()
            if b is not None and getattr(b, "running", False):
                b.stop()
                log("退出：本地 HTTP 桥已停止", "info")
        except Exception:
            pass

        # 3) 停「使用指南」网页服务
        try:
            import guide_site
            guide_site.stop_server()
        except Exception:
            pass


def _quit_cleanup() -> None:
    """程序退出兜底：本地靶场环境全部还原"""
    try:
        from core import local_lab
        local_lab.shutdown_all()
    except Exception:
        pass


def run() -> int:
    """入口：main.py 和直接运行本文件都走这里

    同一时间只允许一个实例：
    - 已有实例在跑 -> 通知它把窗口叫到前台，本进程直接退出（返回 0）
    - 没有实例 -> 自己占住本地管道，正常开窗
    """
    app = QApplication(sys.argv)

    # ---- 窗口图标（左上角那个小图标 / 任务栏 / Alt+Tab 共用）
    # 想换图标：替换 assets\app.ico 即可，代码不用动
    try:
        _base = os.path.dirname(os.path.abspath(__file__))
        _ico = os.path.join(_base, "assets", "app.ico")
        if os.path.isfile(_ico):
            app.setWindowIcon(QIcon(_ico))
    except Exception:
        pass

    # ---- 提示框：全部换成圆角卡片样式（必须在任何弹窗出现之前装）
    try:
        from core import dialogs as _dialogs
        _dialogs.install()
    except Exception:
        pass

    # ---- 外观：先装好主题钩子，再建任何窗口，这样代理页/菜单页的深色样式能整体换成浅色
    settings = {}
    try:
        from core import certs as _certs
        from core import settings as _S
        from core import theme as _theme

        _S.ensure_dirs()
        _certs.install_env()          # hosts 被 Steam++ 劫持时，用补好证书的 CA 包
        settings = _S.get_settings()
        _theme.install_recolor_hook()
        _theme.apply_appearance(app, settings)
    except Exception:
        settings = {}

    try:
        from single_instance import SingleInstance, activate_existing
    except Exception:                       # 缺文件不影响启动
        SingleInstance = None
        activate_existing = None

    if activate_existing is not None and activate_existing():
        return 0

    win = MainWindow()
    app.aboutToQuit.connect(_quit_cleanup)

    if SingleInstance is not None:
        si = SingleInstance(on_activate=win.bring_to_front)
        if si.start():
            win._single_instance = si    # 挂在窗口上，避免被回收
        else:
            try:
                from core.logbus import log
                log("单实例管道创建失败，本次不做互斥", "warn")
            except Exception:
                pass

    win.show()
    if settings.get("start_min"):
        win.showMinimized()

    if settings.get("check_update"):
        import threading

        def _bg_check():
            try:
                from core import settings as _S
                from core.logbus import log
                info = _S.check_update(8.0)
                if info.get("ok"):
                    log(f"启动检查更新：远端最新 {info['sha']}（{info.get('date', '')[:10]}）", "info")
                else:
                    log(f"启动检查更新失败：{info.get('error')}", "warn")
            except Exception:
                pass

        threading.Thread(target=_bg_check, daemon=True).start()

    return app.exec()


if __name__ == "__main__":
    sys.exit(run())
