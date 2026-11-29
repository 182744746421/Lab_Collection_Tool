from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout
class PageSetting(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("设置页面"))
