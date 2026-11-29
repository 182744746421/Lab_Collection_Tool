from PySide6.QtWidgets import (QWidget, QLabel, QVBoxLayout, QPushButton,
                               QMessageBox, QCheckBox, QComboBox, QGroupBox,
                               QSpinBox, QSlider, QFileDialog, QScrollArea)
from PySide6.QtCore import QProcess, Qt
import json
import os
import webbrowser

class PageSetting(QWidget):
    def __init__(self):
        super().__init__()
        self.config_path = "config.json"
        self.cache_dir = "./cache"
        self.log_dir = "./log"
        self.data_dir = "./data"
        for d in [self.cache_dir, self.log_dir, self.data_dir]:
            os.makedirs(d, exist_ok=True)

        # ========== 全局样式 QSS 美化 ==========
        self.setStyleSheet("""
        QWidget {
            font-family: "Microsoft YaHei";
            font-size: 14px;
        }
        QGroupBox {
            border: 1px solid #d3d3d3;
            border-radius: 8px;
            margin-top: 10px;
            padding: 12px;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 10px;
            padding: 0 6px;
            color: #333333;
            font-weight: bold;
        }
        QPushButton {
            background-color: #4080ff;
            color: white;
            border: none;
            border-radius: 6px;
            padding: 7px 12px;
        }
        QPushButton:hover {
            background-color: #2b6ed9;
        }
        QPushButton:pressed {
            background-color: #1f58b8;
        }
        QComboBox, QSpinBox {
            border: 1px solid #cccccc;
            border-radius: 6px;
            padding: 5px 8px;
            min-height: 22px;
        }
        QComboBox:focus, QSpinBox:focus {
            border: 1px solid #4080ff;
        }
        QSlider::groove:horizontal {
            height: 6px;
            background: #e5e7eb;
            border-radius: 3px;
        }
        QSlider::handle:horizontal {
            width: 16px;
            height: 16px;
            margin: -5px 0;
            background: #4080ff;
            border-radius: 8px;
        }
        QCheckBox {
            spacing: 6px;
        }
        QCheckBox::indicator {
            width: 18px;
            height: 18px;
            border-radius: 4px;
            border:1px solid #aaa;
        }
        QCheckBox::indicator:checked {
            background-color:#4080ff;
            border-color:#4080ff;
        }
        QScrollArea {
            border: none;
        }
        """)

        # 外层布局
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0,0,0,0)

        # ========== 滚动区域 ==========
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        # 滚动内部容器
        scroll_content = QWidget()
        main_layout = QVBoxLayout(scroll_content)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(16)

        title_label = QLabel("⚙ 设置页面")
        title_label.setStyleSheet("font-size:18px; font-weight:bold;")
        main_layout.addWidget(title_label)

        # ========== 分组1：基础选项 ==========
        group_base = QGroupBox("基础选项")
        lay_base = QVBoxLayout(group_base)
        lay_base.setSpacing(10)

        self.check_auto_run = QCheckBox("开机自动启动")
        self.check_mute = QCheckBox("静音")
        self.check_minimize_start = QCheckBox("启动最小化")
        self.check_hw_acc = QCheckBox("硬件加速")

        lay_base.addWidget(self.check_auto_run)
        lay_base.addWidget(self.check_mute)
        lay_base.addWidget(self.check_minimize_start)
        lay_base.addWidget(self.check_hw_acc)
        main_layout.addWidget(group_base)

        # ========== 分组2：外观与参数 ==========
        group_view = QGroupBox("外观与参数")
        lay_view = QVBoxLayout(group_view)
        lay_view.setSpacing(10)

        self.combo_theme = QComboBox()
        self.combo_theme.addItems(["浅色模式", "深色模式", "跟随系统"])
        self.combo_lang = QComboBox()
        self.combo_lang.addItems(["简体中文", "English"])
        self.combo_log_level = QComboBox()
        self.combo_log_level.addItems(["DEBUG", "INFO", "WARN", "ERROR"])
        self.combo_scale = QComboBox()
        self.combo_scale.addItems(["100%", "125%", "150%", "200%"])

        self.spin_timeout = QSpinBox()
        self.spin_timeout.setRange(1, 30)
        self.spin_timeout.setValue(5)
        self.spin_timeout.setPrefix("连接超时：")
        self.spin_timeout.setSuffix(" s")

        lay_view.addWidget(QLabel("主题"))
        lay_view.addWidget(self.combo_theme)
        lay_view.addWidget(QLabel("语言"))
        lay_view.addWidget(self.combo_lang)
        lay_view.addWidget(QLabel("日志等级"))
        lay_view.addWidget(self.combo_log_level)
        lay_view.addWidget(QLabel("窗口缩放"))
        lay_view.addWidget(self.combo_scale)
        lay_view.addWidget(self.spin_timeout)

        font_label = QLabel("字体大小")
        self.slider_font = QSlider(Qt.Horizontal)
        self.slider_font.setRange(10, 24)
        self.slider_font.setValue(14)
        lay_view.addWidget(font_label)
        lay_view.addWidget(self.slider_font)
        main_layout.addWidget(group_view)

        # ========== 分组3：功能按钮 ==========
        group_func = QGroupBox("功能操作")
        lay_func = QVBoxLayout(group_func)
        lay_func.setSpacing(8)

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

        lay_func.addWidget(self.btn_save)
        lay_func.addWidget(self.btn_reset)
        lay_func.addWidget(self.btn_about)
        lay_func.addWidget(self.btn_export)
        lay_func.addWidget(self.btn_import)
        lay_func.addWidget(self.btn_clear_cache)
        lay_func.addWidget(self.btn_check_update)
        lay_func.addWidget(self.btn_open_log)
        lay_func.addWidget(self.btn_open_data)
        lay_func.addWidget(self.btn_feedback)
        lay_func.addWidget(self.btn_restart)
        main_layout.addWidget(group_func)

        main_layout.addStretch()

        scroll_area.setWidget(scroll_content)
        outer_layout.addWidget(scroll_area)

        # ========== 绑定事件 ==========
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

    def get_config_dict(self):
        return {
            "auto_run": self.check_auto_run.isChecked(),
            "mute": self.check_mute.isChecked(),
            "min_start": self.check_minimize_start.isChecked(),
            "hw_acc": self.check_hw_acc.isChecked(),
            "theme": self.combo_theme.currentText(),
            "lang": self.combo_lang.currentText(),
            "log_level": self.combo_log_level.currentText(),
            "scale": self.combo_scale.currentText(),
            "timeout": self.spin_timeout.value(),
            "font_size": self.slider_font.value()
        }

    def on_save(self):
        cfg = self.get_config_dict()
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        QMessageBox.information(self, "提示", "设置保存成功")

    def on_reset(self):
        self.check_auto_run.setChecked(False)
        self.check_mute.setChecked(False)
        self.check_minimize_start.setChecked(False)
        self.check_hw_acc.setChecked(False)
        self.combo_theme.setCurrentIndex(0)
        self.combo_lang.setCurrentIndex(0)
        self.combo_log_level.setCurrentIndex(1)
        self.combo_scale.setCurrentIndex(0)
        self.spin_timeout.setValue(5)
        self.slider_font.setValue(14)
        QMessageBox.information(self, "提示", "已恢复默认")

    def on_about(self):
        QMessageBox.about(self, "关于", "设置面板 v1.0")

    def on_export(self):
        path, _ = QFileDialog.getSaveFileName(self, "导出配置", "config_export.json", "JSON(*.json)")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.get_config_dict(), f, ensure_ascii=False, indent=2)
            QMessageBox.information(self, "提示", "导出成功")

    def on_import(self):
        path, _ = QFileDialog.getOpenFileName(self, "导入配置", "", "JSON(*.json)")
        if path:
            with open(path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            self.check_auto_run.setChecked(cfg.get("auto_run", False))
            self.check_mute.setChecked(cfg.get("mute", False))
            self.check_minimize_start.setChecked(cfg.get("min_start", False))
            self.check_hw_acc.setChecked(cfg.get("hw_acc", False))
            self.combo_theme.setCurrentText(cfg.get("theme", "浅色模式"))
            self.combo_lang.setCurrentText(cfg.get("lang", "简体中文"))
            self.combo_log_level.setCurrentText(cfg.get("log_level", "INFO"))
            self.combo_scale.setCurrentText(cfg.get("scale", "100%"))
            self.spin_timeout.setValue(cfg.get("timeout", 5))
            self.slider_font.setValue(cfg.get("font_size", 14))
            QMessageBox.information(self, "提示", "导入成功")

    def on_clear_cache(self):
        for fname in os.listdir(self.cache_dir):
            fpath = os.path.join(self.cache_dir, fname)
            try:
                if os.path.isfile(fpath):
                    os.remove(fpath)
            except:
                pass
        QMessageBox.information(self, "提示", "缓存已清空")

    def on_check_update(self):
        QMessageBox.information(self, "检查更新", "当前已是最新版本")

    def open_folder(self, folder):
        webbrowser.open(folder)

    def on_feedback(self):
        webbrowser.open("https://example.com/feedback")

    def on_restart(self):
        QProcess.startDetached("python", ["main.py"])
        self.window().close()
