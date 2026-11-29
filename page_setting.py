import os
import sys
import json
import webbrowser

from PySide6.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QPushButton,
    QMessageBox, QCheckBox, QComboBox, QGroupBox,
    QSpinBox, QSlider, QFileDialog, QScrollArea,
    QGraphicsDropShadowEffect, QGridLayout, QApplication,
)
from PySide6.QtGui import QFont, QColor
from PySide6.QtCore import QProcess, Qt


# 两套配色：深色（现有风格）/ 浅色
_PALETTES = {
    "深色模式": {
        "page": "#11141a", "card": "#181c24", "text": "#e6e6e6", "sub": "#8B93A7",
        "accent": "#3b82f6", "accent_hover": "#2563eb", "accent_press": "#1d4ed8",
        "field": "#1f2430", "border": "#3a404c", "shadow": "rgba(0,0,0,40)",
        "group_border": "#2a2f38",
        "btn": "#262c38", "btn_border": "#3a404c", "btn_hover": "#313947", "btn_text": "#e6e6e6",
    },
    "浅色模式": {
        "page": "#f2f4f8", "card": "#ffffff", "text": "#1f2430", "sub": "#5f6879",
        "accent": "#2563eb", "accent_hover": "#1d4ed8", "accent_press": "#1e40af",
        "field": "#ffffff", "border": "#c9d2e0", "shadow": "rgba(30,40,60,25)",
        "group_border": "#d5dce8",
        "btn": "#e9edf3", "btn_border": "#c9d2e0", "btn_hover": "#dde3ec", "btn_text": "#1f2430",
    },
}

ZOOM_VALUES = {"100%": 1.0, "125%": 1.25, "150%": 1.5, "200%": 2.0}


class PageSetting(QWidget):
    def __init__(self):
        super().__init__()
        self.config_path = "config.json"
        self.cache_dir = "./cache"
        self.log_dir = "./log"
        self.data_dir = "./data"
        for d in [self.cache_dir, self.log_dir, self.data_dir]:
            os.makedirs(d, exist_ok=True)

        # ========== 分组1：基础选项 ==========
        group_base = QGroupBox("基础选项")
        lay_base = QVBoxLayout(group_base)
        lay_base.setSpacing(12)

        self.check_auto_run = QCheckBox("开机自动启动")
        self.check_mute = QCheckBox("静音")
        self.check_minimize_start = QCheckBox("启动最小化")
        self.check_hw_acc = QCheckBox("硬件加速")

        lay_base.addWidget(self.check_auto_run)
        lay_base.addWidget(self.check_mute)
        lay_base.addWidget(self.check_minimize_start)
        lay_base.addWidget(self.check_hw_acc)

        shadow1 = QGraphicsDropShadowEffect()
        shadow1.setBlurRadius(14)
        shadow1.setColor(QColor(0, 0, 0, 40))
        shadow1.setOffset(0, 4)

        # ========== 分组2：外观与参数 ==========
        group_view = QGroupBox("外观与参数")
        lay_view = QVBoxLayout(group_view)
        lay_view.setSpacing(12)

        self.combo_theme = QComboBox()
        self.combo_theme.addItems(["浅色模式", "深色模式", "跟随系统"])
        self.combo_zoom = QComboBox()
        self.combo_zoom.addItems(["100%", "125%", "150%", "200%"])
        self.spin_timeout = QSpinBox()
        self.spin_timeout.setRange(1, 60)
        self.spin_timeout.setValue(26)
        self.spin_timeout.setPrefix("连接超时：")
        self.spin_timeout.setSuffix(" s")
        self.slider_font = QSlider(Qt.Horizontal)
        self.slider_font.setRange(10, 24)
        self.slider_font.setValue(14)

        lay_view.addWidget(QLabel("主题"))
        lay_view.addWidget(self.combo_theme)
        lay_view.addWidget(QLabel("窗口缩放"))
        lay_view.addWidget(self.combo_zoom)
        lay_view.addWidget(self.spin_timeout)
        lay_view.addWidget(QLabel("字体大小"))
        lay_view.addWidget(self.slider_font)

        shadow2 = QGraphicsDropShadowEffect()
        shadow2.setBlurRadius(14)
        shadow2.setColor(QColor(0, 0, 0, 40))
        shadow2.setOffset(0, 4)

        # ========== 分组3：功能按钮 ==========
        group_func = QGroupBox("功能操作")
        lay_func = QGridLayout(group_func)
        lay_func.setSpacing(10)

        self.btn_save = QPushButton("保存")
        self.btn_reset = QPushButton("重置")
        self.btn_about = QPushButton("关于")
        self.btn_export = QPushButton("导出配置")
        self.btn_import = QPushButton("导入配置")
        self.btn_clear_cache = QPushButton("清除缓存")
        self.btn_check_update = QPushButton("检查更新")
        self.btn_open_log = QPushButton("打开日志文件夹")
        self.btn_open_data = QPushButton("打开数据目录")
        self.btn_feedback = QPushButton("反馈问题")
        self.btn_restart = QPushButton("重启程序")

        btn_list = [
            self.btn_save, self.btn_reset,
            self.btn_about, self.btn_export,
            self.btn_import, self.btn_clear_cache,
            self.btn_check_update, self.btn_open_log,
            self.btn_open_data, self.btn_feedback,
            self.btn_restart,
        ]
        for idx, btn in enumerate(btn_list):
            row = idx // 2
            col = idx % 2
            lay_func.addWidget(btn, row, col)

        shadow3 = QGraphicsDropShadowEffect()
        shadow3.setBlurRadius(14)
        shadow3.setColor(QColor(0, 0, 0, 40))
        shadow3.setOffset(0, 4)

        # ========== 组装滚动布局 ==========
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        scroll_content = QWidget()
        main_layout = QVBoxLayout(scroll_content)
        main_layout.setContentsMargins(22, 22, 22, 22)
        main_layout.setSpacing(18)

        title_label = QLabel("⚙ 设置页面")
        title_label.setObjectName("SettingTitle")
        main_layout.addWidget(title_label)

        main_layout.addWidget(group_base)
        main_layout.addWidget(group_view)
        main_layout.addWidget(group_func)
        main_layout.addStretch()

        scroll_area.setWidget(scroll_content)
        outer_layout.addWidget(scroll_area)

        # ========== 事件绑定 ==========
        self.btn_save.clicked.connect(self.on_save)
        self.btn_reset.clicked.connect(self.on_reset)
        self.btn_about.clicked.connect(self.on_about)
        self.btn_export.clicked.connect(self.on_export)
        self.btn_import.clicked.connect(self.on_import)
        self.btn_clear_cache.clicked.connect(self.on_clear_cache)
        self.btn_check_update.clicked.connect(self.on_check_update)
        self.btn_open_log.clicked.connect(lambda: self.open_folder(self.log_dir))
        self.btn_open_data.clicked.connect(lambda: self.open_folder(self.data_dir))
        self.btn_feedback.clicked.connect(self.on_feedback)
        self.btn_restart.clicked.connect(self.on_restart)

        # 外观项一改就实时预览（不用等保存）
        self.combo_theme.currentTextChanged.connect(lambda *_: self._apply_appearance())
        self.combo_zoom.currentTextChanged.connect(lambda *_: self._apply_appearance())
        self.slider_font.valueChanged.connect(lambda *_: self._apply_appearance())

        # 加载配置（会回填控件，触发上面的实时预览）
        self.load_config()
        self._apply_appearance()

    # ------------------------------------------------------------------ 外观
    def _zoom_factor(self) -> float:
        return ZOOM_VALUES.get(self.combo_zoom.currentText(), 1.0)

    def _current_font_pt(self) -> int:
        return max(8, round(self.slider_font.value() * self._zoom_factor()))

    def _palette(self) -> dict:
        # “跟随系统”无法在运行期可靠读取系统色，兜底按深色处理
        key = self.combo_theme.currentText()
        return _PALETTES.get(key, _PALETTES["深色模式"])

    def _build_qss(self) -> str:
        c = self._palette()
        pt = self._current_font_pt()
        return f"""
        QWidget {{
            font-family: "Microsoft YaHei";
            font-size: {pt}px;
            background-color: {c['page']};
            color: {c['text']};
        }}
        QGroupBox {{
            border: 1px solid {c['group_border']};
            border-radius: 10px;
            margin-top: 12px;
            padding: 14px;
            background-color: {c['card']};
        }}
        QGroupBox::title {{
            subcontrol-origin: margin;
            left: 12px;
            padding: 0 6px;
            color: {c['text']};
            font-weight: bold;
        }}
        QLabel#SettingTitle {{
            font-size: {pt + 6}px;
            font-weight: bold;
            color: {c['text']};
        }}
        QPushButton {{
            background-color: {c['btn']};
            color: {c['btn_text']};
            border: 1px solid {c['btn_border']};
            border-radius: 7px;
            padding: 9px 14px;
            font-weight: 500;
        }}
        QPushButton:hover {{ background-color: {c['btn_hover']}; }}
        QPushButton:pressed {{ background-color: {c['btn_hover']}; }}
        QComboBox, QSpinBox {{
            border: 1px solid {c['border']};
            border-radius: 7px;
            padding: 6px 8px;
            min-height: 24px;
            background: {c['field']};
            color: {c['text']};
        }}
        QComboBox:focus, QSpinBox:focus {{ border: 1px solid {c['accent']}; }}
        QComboBox::drop-down {{ border: none; }}
        QSlider::groove:horizontal {{
            height: 6px; background: {c['group_border']}; border-radius: 3px;
        }}
        QSlider::handle:horizontal {{
            width: 18px; height: 18px; margin: -6px 0;
            background: {c['accent']}; border-radius: 9px;
        }}
        QCheckBox {{ spacing: 8px; color: {c['text']}; }}
        QCheckBox::indicator {{
            width: 20px; height: 20px; border-radius: 5px;
            border: 1px solid {c['border']}; background: {c['field']};
        }}
        QCheckBox::indicator:checked {{
            background-color: {c['accent']}; border-color: {c['accent']};
        }}
        QScrollArea {{ border: none; background-color: {c['page']}; }}
        QScrollBar:vertical {{
            width: 9px; background: {c['group_border']}; border-radius: 5px;
        }}
        QScrollBar::handle:vertical {{ background: {c['border']}; border-radius: 5px; }}
        QScrollBar::handle:vertical:hover {{ background: {c['accent']}; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
        """

    def _apply_appearance(self) -> None:
        """把当前主题 / 缩放 / 字体应用到全局字体与本页样式。"""
        app = QApplication.instance()
        if app is not None:
            app.setFont(QFont("Microsoft YaHei", self._current_font_pt()))
        self.setStyleSheet(self._build_qss())

    def apply_from_config(self) -> None:
        """主窗口启动时调用：按已落盘配置刷新外观。"""
        self._apply_appearance()

    # ------------------------------------------------------------------ 配置
    def load_config(self) -> None:
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                self.check_auto_run.setChecked(cfg.get("auto_run", False))
                self.check_mute.setChecked(cfg.get("mute", False))
                self.check_minimize_start.setChecked(cfg.get("min_start", False))
                self.check_hw_acc.setChecked(cfg.get("hw_acc", False))
                self.combo_theme.setCurrentText(cfg.get("theme", "深色模式"))
                self.combo_zoom.setCurrentText(cfg.get("zoom", "100%"))
                self.spin_timeout.setValue(cfg.get("timeout", 26))
                self.slider_font.setValue(cfg.get("font_size", 14))
            except Exception as e:
                print(f"加载配置失败：{e}")

    def get_config_dict(self) -> dict:
        return {
            "auto_run": self.check_auto_run.isChecked(),
            "mute": self.check_mute.isChecked(),
            "min_start": self.check_minimize_start.isChecked(),
            "hw_acc": self.check_hw_acc.isChecked(),
            "theme": self.combo_theme.currentText(),
            "zoom": self.combo_zoom.currentText(),
            "timeout": self.spin_timeout.value(),
            "font_size": self.slider_font.value(),
        }

    def on_save(self) -> None:
        cfg = self.get_config_dict()
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        self._apply_auto_run(cfg["auto_run"])
        QMessageBox.information(self, "提示", "设置保存成功")

    def on_reset(self) -> None:
        self.check_auto_run.setChecked(False)
        self.check_mute.setChecked(False)
        self.check_minimize_start.setChecked(False)
        self.check_hw_acc.setChecked(False)
        self.combo_theme.setCurrentText("深色模式")
        self.combo_zoom.setCurrentText("100%")
        self.spin_timeout.setValue(26)
        self.slider_font.setValue(14)
        self._apply_appearance()
        QMessageBox.information(self, "提示", "已重置为默认设置")

    def on_about(self) -> None:
        QMessageBox.about(self, "关于", "Lab Collection Tool\n设置面板 v1.0")

    def on_export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "导出配置", "config_export.json", "JSON(*.json)")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.get_config_dict(), f, ensure_ascii=False, indent=2)
            QMessageBox.information(self, "提示", "导出成功")

    def on_import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "导入配置", "", "JSON(*.json)")
        if path:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                self.check_auto_run.setChecked(cfg.get("auto_run", False))
                self.check_mute.setChecked(cfg.get("mute", False))
                self.check_minimize_start.setChecked(cfg.get("min_start", False))
                self.check_hw_acc.setChecked(cfg.get("hw_acc", False))
                self.combo_theme.setCurrentText(cfg.get("theme", "深色模式"))
                self.combo_zoom.setCurrentText(cfg.get("zoom", "100%"))
                self.spin_timeout.setValue(cfg.get("timeout", 26))
                self.slider_font.setValue(cfg.get("font_size", 14))
                self._apply_appearance()
                QMessageBox.information(self, "提示", "导入成功")
            except Exception as e:
                print(f"导入配置失败：{e}")
                QMessageBox.warning(self, "错误", "导入配置文件失败")

    def on_clear_cache(self) -> None:
        for fname in os.listdir(self.cache_dir):
            fpath = os.path.join(self.cache_dir, fname)
            try:
                if os.path.isfile(fpath):
                    os.remove(fpath)
            except Exception as e:
                print(f"删除缓存失败：{e}")
        QMessageBox.information(self, "提示", "缓存已清空")

    def on_check_update(self) -> None:
        QMessageBox.information(self, "检查更新", "当前已是最新版本")

    def open_folder(self, folder: str) -> None:
        webbrowser.open(folder)

    def on_feedback(self) -> None:
        webbrowser.open("https://example.com/feedback")

    def on_restart(self) -> None:
        QProcess.startDetached(sys.executable, [os.path.abspath(__file__).replace("page_setting.py", "main.py")])
        self.window().close()

    # ------------------------------------------------------------------ 开机自启
    def _apply_auto_run(self, enabled: bool) -> None:
        """勾选开机自启 -> 写当前用户注册表 Run 项；取消 -> 删除。"""
        if sys.platform != "win32":
            return
        try:
            import winreg
        except Exception as e:
            print(f"无法访问注册表：{e}")
            return

        app_name = "LabCollectionTool"
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        main_py = os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py")
        cmd = f'"{sys.executable}" "{main_py}"'
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as k:
                if enabled:
                    winreg.SetValueEx(k, app_name, 0, winreg.REG_SZ, cmd)
                else:
                    try:
                        winreg.DeleteValue(k, app_name)
                    except OSError:
                        pass
        except Exception as e:
            print(f"开机自启设置失败：{e}")
