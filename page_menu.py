from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout, QPushButton
class PageMenu(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("菜单页面"))
        self.btn_test = QPushButton("页面内按钮")
        lay.addWidget(self.btn_test)
        # 页面内部信号绑定
        self.btn_test.clicked.connect(self.on_click)
    def on_click(self):
        print("菜单页按钮点击")
