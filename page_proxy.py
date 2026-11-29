from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout
class PageProxy(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("代理页面"))
