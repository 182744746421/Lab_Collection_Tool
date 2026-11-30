# import ctypes
# import sys
# import os
# import subprocess
# from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QPushButton, QMessageBox
#
# def is_admin():
#     try:
#         return ctypes.windll.shell32.IsUserAnAdmin()
#     except:
#         return False
#
# if not is_admin():
#     py_path = sys.executable
#     script_path = os.path.abspath(__file__)
#     ctypes.windll.shell32.ShellExecuteW(None, "runas", py_path, f'"{script_path}"', None, 0)
#     sys.exit()
#
# class MainWin(QWidget):
#     def __init__(self):
#         super().__init__()
#         self.setWindowTitle("PySide6 Test")
#         self.resize(400, 220)
#         self.btn = QPushButton("启动")
#         self.btn.clicked.connect(self.on_click)
#         layout = QVBoxLayout(self)
#         layout.addWidget(self.btn)
#
#     def on_click(self):
#         # 修改这里为你要调用的py文件
#         other_py = r"G:\the location of software\circular_progress.py"
#
#         if os.path.exists(other_py):
#             subprocess.Popen(
#             [sys.executable, other_py],
#             stdout = subprocess.PIPE,
#             stderr = subprocess.PIPE,
#             startupinfo = subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESHOWWINDOW, wShowWindow=0))  #静默输出
#             #       creationflags=subprocess.CREATE_NEW_CONSOLE)   #出现独立窗口
#             QMessageBox.information(self, "提示", "已启动目标脚本")
#         else:
#             QMessageBox.warning(self, "提示", "文件不存在")
#
# if __name__ == "__main__":
#     app = QApplication(sys.argv)
#     w = MainWin()
#     w.show()
#     sys.exit(app.exec())
import os
import sys
import subprocess
from PySide6.QtWidgets import QApplication, QWidget, QPushButton, QVBoxLayout, QMessageBox
from PySide6.QtCore import QTimer

class MainWin(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PySide6 Test")
        self.resize(400, 220)
        self.btn = QPushButton("启动")
        self.btn.clicked.connect(self.on_click)
        layout = QVBoxLayout(self)
        layout.addWidget(self.btn)

    def on_click(self):
        other_py = r"G:\the location of software\circular_progress.py"
        if os.path.exists(other_py):
            subprocess.Popen(
                args=[sys.executable, other_py],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                startupinfo=subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESHOWWINDOW, wShowWindow=0)
            )
            msg = QMessageBox(QMessageBox.Information, "提示", "已启动目标脚本", parent=self)
            QTimer.singleShot(1000, msg.close)
            msg.exec()
        else:
            QMessageBox.warning(self, "提示", "文件不存在")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = MainWin()
    w.show()
    sys.exit(app.exec())
