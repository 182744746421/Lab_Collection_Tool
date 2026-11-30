# -*- coding: utf-8 -*-
from PySide6.QtCore import Qt, QUrl, Signal, QSize, QByteArray
from PySide6.QtGui import QDesktopServices, QIcon, QPixmap, QPainter, QColor
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QWidget, QLabel, QVBoxLayout, QHBoxLayout,
                               QPushButton, QListWidget, QListWidgetItem, QStackedWidget,
                               QTextBrowser, QFrame, QLineEdit, QApplication)

# ---------------------- SVG图标工具函数、图标定义 ----------------------
def svg_to_icon(svg_str: str, size=(28, 28)) -> QIcon:
    renderer = QSvgRenderer(QByteArray(svg_str.encode("utf-8")))
    pix = QPixmap(*size)
    pix.fill(Qt.transparent)  # ✅ 直接初始填充透明，从根源避免黑底！

    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()

    return QIcon(pix)


SVG_CN = """
<svg width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
<path d="M12 2L3 5V11C3 16.55 6.84 21.74 12 23C17.16 21.74 21 16.55 21 11V5L12 2Z" stroke="#86c993" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""

SVG_EN = """
<svg width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
<circle cx="12" cy="12" r="9" stroke="#82b8e6" stroke-width="2"/>
<path d="M12 3C14.67 5.67 16 8.67 16 12C16 15.33 14.67 18.33 12 21" stroke="#82b8e6" stroke-width="2"/>
<path d="M3 12H21" stroke="#82b8e6" stroke-width="2"/>
</svg>
"""




# ============ 靶场数据（difficulty：入门 / 中等 / 高阶） ============
RANGE_DATA = {
    "国内靶场": {
        "subtitle": "国内普通网络可直接访问（8 个）",
        "items": [
            {"name": "攻防世界 XCTF", "url": "https://adworld.xctf.org.cn/", "difficulty":"入门", "content": "全网最适合新手入门的综合 CTF 靶场，题目覆盖Web、Pwn、Crypto、Misc等方向，配套大量教程，适合零基础入门。"},
            {"name": "CTFSHOW", "url": "https://ctf.show/", "difficulty":"中等", "content": "主打 Web 安全漏洞实战练习，题目按难度梯度划分，更新速度快，适合系统学习Web漏洞。"},
            {"name": "BUUCTF", "url": "https://buuoj.cn/", "difficulty":"中等", "content": "专注 CTF 历年赛事真题复现，汇集大量国内外CTF真题，适合刷真题、备战比赛。"},
            {"name": "Bugku CTF", "url": "https://ctf.bugku.com/", "difficulty":"入门", "content": "入门门槛极低的综合靶场，题目简单友好，适合刚接触CTF的新手练手。"},
            {"name": "CTFHub", "url": "https://www.ctfhub.com/", "difficulty":"入门", "content": "模块化体系化学习平台，按漏洞类型分类，适合定向学习某一类漏洞。"},
            {"name": "NSSCTF", "url": "https://www.nssctf.cn/", "difficulty":"中等", "content": "国内主流 CTF 社区靶场，有大量原创题目，社区氛围活跃。"},
            {"name": "VulnStack 红日靶场", "url": "http://vulnstack.qiyuanxuetang.net/vuln/", "difficulty":"高阶", "content": "专注内网渗透与红队实战，多台机器组成内网环境，学习横向移动、权限维持等红队技术。"},
            {"name": "玄域靶场", "url": "https://www.shangsec.com/#/", "difficulty":"中等", "content": "涵盖 Web 安全、APP 逆向、接口安全等场景，偏向企业实战场景。"},
        ],
    },
    "国外靶场": {
        "subtitle": "国内常规网络无法直连（7 个，需代理访问）",
        "items": [
            {"name": "PortSwigger Web Security Academy", "url": "https://portswigger.net/web-security", "difficulty":"中等", "content": "全球 Web 安全标杆教学靶场，由BurpSuite厂商出品，覆盖几乎所有主流Web漏洞，理论+实操结合。"},
            {"name": "TryHackMe", "url": "https://tryhackme.com/", "difficulty":"入门", "content": "沉浸式引导式学习平台，房间式靶机，图文引导，适合入门渗透测试。"},
            {"name": "Hack The Box", "url": "https://www.hackthebox.com/", "difficulty":"高阶", "content": "国际顶级实战渗透靶场，靶机贴近真实服务器，难度偏高，适合进阶渗透学习者。"},
            {"name": "picoCTF", "url": "https://picoctf.org/", "difficulty":"入门", "content": "面向初学者的国际公益 CTF 靶场，题目趣味强，适合新手接触CTF。"},
            {"name": "OverTheWire", "url": "https://overthewire.org/", "difficulty":"入门", "content": "主打 Linux 安全基础训练，以命令行闯关形式，锻炼Linux基础与系统安全。"},
            {"name": "PentesterLab", "url": "https://pentesterlab.com/", "difficulty":"中等", "content": "聚焦真实 CVE 漏洞复现与代码审计，适合学习真实漏洞利用。"},
            {"name": "Hacker101 CTF", "url": "https://ctf.hacker101.com/", "difficulty":"中等", "content": "偏向漏洞赏金挖洞方向，适合学习赏金猎人思路。"},
        ],
    },
}

# 美化暗黑样式
STYLE = """
QWidget#PageMenu {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #0B0D12, stop:1 #111419);
}

QFrame#NavBar {
    background: rgba(23, 27, 35, 0.92);
    border-bottom: 1px solid #242A37;
}

QLabel#NavTitle {
    font-size: 17px;
    font-weight: 700;
    color: #F5F7FA;
    letter-spacing: 0.5px;
}

QLabel#PageHint {
    font-size: 13px;
    color: #8A94A6;
}

/*搜索输入框*/
QLineEdit#SearchEdit{
    background:#171B23;
    border:1px solid #242A37;
    border-radius:10px;
    padding:10px 14px;
    color:#ECEFF4;
    font-size:14px;
}
QLineEdit#SearchEdit:focus{
    border:1px solid #7A9BFF;
}

/* ===== 一级菜单大按钮 ===== */
QPushButton#MenuButton {
    font-size: 16px;
    font-weight: 600;
    color: #ECEFF4;
    text-align: left;
    padding: 22px 28px;
    background: #171B23;
    border: 1px solid #242A37;
    border-radius: 14px;
}

QPushButton#MenuButton:hover {
    border: 1px solid #7A9BFF;
    background: #1C2130;
}

QPushButton#MenuButton:pressed {
    background: #222838;
    border: 1px solid #5078E8;
}

/* ===== 返回按钮 ===== */
QPushButton#BackButton {
    font-size: 14px;
    font-weight: 600;
    color: #7A9BFF;
    background: transparent;
    border: none;
    padding: 6px 10px;
}

QPushButton#BackButton:hover {
    color: #A5BCFF;
}

/* ===== 列表 ===== */
QListWidget {
    background: #171B23;
    border: 1px solid #242A37;
    border-radius: 14px;
    padding:10px;
    outline: none;
    font-size: 15px;
    color: #ECEFF4;
}

QListWidget::item {
    padding: 0px;
    border-radius: 10px;
    color: #D8DEE8;
}

QListWidget::item:hover {
    background: #1E2433;
}

QListWidget::item:selected {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #3B5BDB, stop:1 #5B7DF0);
    color: #FFFFFF;
}

/*美化滚动条*/
QScrollBar:vertical {
    width:8px;
    background:#171B23;
    margin:0px;
}
QScrollBar::handle:vertical {
    background:#343B4B;
    border-radius:4px;
    min-height:20px;
}
QScrollBar::handle:vertical:hover{
    background:#525B70;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height:0px;
}

/* ===== 详情文本区 ===== */
QTextBrowser {
    background: #171B23;
    border: 1px solid #242A37;
    border-radius: 14px;
    padding: 22px;
    font-size: 15px;
    color: #ECEFF4;
    selection-background-color: #3B5BDB;
}

/* ===== 主按钮 ===== */
QPushButton#PrimaryButton {
    font-size: 14px;
    font-weight: 700;
    color: #FFFFFF;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #3B5BDB, stop:1 #5B7DF0);
    border: none;
    border-radius: 10px;
    padding: 12px 20px;
}

QPushButton#PrimaryButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #4567F0, stop:1 #6B8AFF);
}

QPushButton#PrimaryButton:pressed {
    background: #2F4BC7;
}

/*复制按钮次要样式*/
QPushButton#SecondaryButton{
    font-size:14px;
    font-weight:600;
    color:#ECEFF4;
    background:#242A37;
    border:none;
    border-radius:10px;
    padding:12px 20px;
}
QPushButton#SecondaryButton:hover{
    background:#2F3646;
}
QPushButton#SecondaryButton:pressed{
    background:#384052;
}
"""


class PageMenu(QWidget):
    """靶场导航菜单页面，供主程序调用"""
    range_opened = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("PageMenu")
        self.setStyleSheet(STYLE)

        self._history = []
        self._current_url = ""
        self._current_category_info = None

        # 低饱和柔和颜色
        self.diff_color_map = {
            "入门":"#5E8F73",
            "中等":"#B58A44",
            "高阶":"#8F5A54"
        }
        self.diff_order = {"入门":0,"中等":1,"高阶":2}

        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # 顶部导航栏
        nav = QFrame()
        nav.setObjectName("NavBar")
        nav.setFixedHeight(56)
        nav_lay = QHBoxLayout(nav)
        nav_lay.setContentsMargins(12, 0, 16, 0)

        self.btn_back = QPushButton("← 返回")
        self.btn_back.setObjectName("BackButton")
        self.btn_back.setCursor(Qt.PointingHandCursor)
        self.btn_back.clicked.connect(self.go_back)
        self.btn_back.setVisible(False)

        self.lab_title = QLabel("靶场导航")
        self.lab_title.setObjectName("NavTitle")

        nav_lay.addWidget(self.btn_back)
        nav_lay.addWidget(self.lab_title)
        nav_lay.addStretch()
        # 页头固定深色，不跟主题变（和设置页/代理页同一条）
        from core import theme as _T
        nav.setStyleSheet(_T.fixed_qss(f"""
QFrame#NavBar {{ background: {_T.CHROME_BG}; border-bottom: 1px solid {_T.CHROME_LINE}; }}
QLabel#NavTitle {{ color: {_T.CHROME_TITLE}; }}
QPushButton#BackButton {{ color: #7A9BFF; background: transparent; border: none; padding: 6px 10px; }}
QPushButton#BackButton:hover {{ color: #A5BCFF; }}
"""))
        root_lay.addWidget(nav)

        self.stack = QStackedWidget()
        root_lay.addWidget(self.stack)
        self.stack.addWidget(self._build_home_page())    #0
        self.stack.addWidget(self._build_list_page())    #1
        self.stack.addWidget(self._build_detail_page())  #2

    def _build_home_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(40, 36, 40, 36)
        lay.setSpacing(18)
        tip_label = QLabel("选择靶场类型")
        tip_label.setStyleSheet("color:#E4E7ED;font-size:15px;")
        lay.addWidget(tip_label)

        self.menu_buttons = {}
        icon_map = {
            "国内靶场": svg_to_icon(SVG_CN),
            "国外靶场": svg_to_icon(SVG_EN),
        }

        for category, info in RANGE_DATA.items():
            btn = QPushButton()
            btn.setText(f"{category}\n共 {len(info['items'])} 个靶场")
            btn.setObjectName("MenuButton")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setMinimumHeight(80)
            btn.setIcon(icon_map[category])
            btn.setIconSize(QSize(28, 28))
            btn.clicked.connect(lambda checked=False, c=category: self.show_list(c))
            lay.addWidget(btn)
            self.menu_buttons[category] = btn

        lay.addStretch()
        hint = QLabel("提示：国外靶场需自备网络代理环境，仅用于合法授权的安全学习。")
        hint.setObjectName("PageHint")
        lay.addWidget(hint)
        return page

    def _build_list_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(40, 20, 40, 28)
        lay.setSpacing(12)

        self.lab_list_sub = QLabel()
        self.lab_list_sub.setObjectName("PageHint")
        lay.addWidget(self.lab_list_sub)

        self.search_edit = QLineEdit()
        self.search_edit.setObjectName("SearchEdit")
        self.search_edit.setPlaceholderText("🔍 搜索靶场名称...")
        self.search_edit.textChanged.connect(self._on_search_text_change)
        lay.addWidget(self.search_edit)

        self.list_widget = QListWidget()
        self.list_widget.setCursor(Qt.PointingHandCursor)
        self.list_widget.itemClicked.connect(self._on_item_clicked)
        lay.addWidget(self.list_widget)

        self.empty_tip = QLabel("没有找到匹配的靶场")
        self.empty_tip.setAlignment(Qt.AlignCenter)
        self.empty_tip.setStyleSheet("color:#8A94A6;font-size:14px;")
        self.empty_tip.hide()
        lay.addWidget(self.empty_tip)
        return page

    def _build_detail_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(40, 20, 40, 28)
        lay.setSpacing(12)

        self.detail_view = QTextBrowser()
        self.detail_view.setOpenExternalLinks(False)
        lay.addWidget(self.detail_view, 1)

        bottom = QHBoxLayout()
        bottom.addStretch()
        self.btn_copy = QPushButton("复制链接")
        self.btn_copy.setObjectName("SecondaryButton")
        self.btn_copy.setCursor(Qt.PointingHandCursor)
        self.btn_copy.clicked.connect(self._copy_url_to_clipboard)
        bottom.addWidget(self.btn_copy)

        self.btn_open = QPushButton("打开官网")
        self.btn_open.setObjectName("PrimaryButton")
        self.btn_open.setCursor(Qt.PointingHandCursor)
        self.btn_open.clicked.connect(self._open_current_url)
        bottom.addWidget(self.btn_open)
        lay.addLayout(bottom)
        return page

    def _goto(self, index, title, push=True):
        if push:
            self._history.append((self.stack.currentIndex(), self.lab_title.text()))
        self.stack.setCurrentIndex(index)
        self.lab_title.setText(title)
        self.btn_back.setVisible(bool(self._history))
        if index == 1:
            self.search_edit.clear()

    def go_back(self):
        if not self._history:
            return
        index, title = self._history.pop()
        self.stack.setCurrentIndex(index)
        self.lab_title.setText(title)
        self.btn_back.setVisible(bool(self._history))

    def show_list(self, category):
        info = RANGE_DATA[category]
        self._current_category_info = info
        self.list_widget.clear()
        self.empty_tip.hide()

        sorted_items = sorted(info["items"], key=lambda x: self.diff_order.get(x.get("difficulty",""),99))

        for item in sorted_items:
            li = QListWidgetItem()
            li.setSizeHint(QSize(0, 48))
            w = QWidget()
            lay = QHBoxLayout(w)
            lay.setContentsMargins(10,4,10,4)
            lay.setSpacing(12)

            name_label = QLabel(item["name"])
            name_label.setStyleSheet("color:#D8DEE8;font-size:15px;")

            tag_label = QLabel(item["difficulty"])
            c = self.diff_color_map.get(item["difficulty"],"#888888")
            tag_label.setStyleSheet(f"""
                background:{c};color:#000;
                padding:3px 10px;
                border-radius:14px;
                font-size:13px;font-weight:bold;
            """)

            lay.addWidget(name_label)
            lay.addStretch()
            lay.addWidget(tag_label)

            li.setData(Qt.UserRole, item)
            self.list_widget.addItem(li)
            self.list_widget.setItemWidget(li, w)

        self.lab_list_sub.setText(info["subtitle"])
        self._goto(1, category)

    def _on_search_text_change(self, keyword: str):
        if not self._current_category_info:
            return
        kw = keyword.lower().strip()
        self.list_widget.clear()
        self.empty_tip.hide()

        matched_items = [i for i in self._current_category_info["items"] if kw in i["name"].lower()]
        matched_items.sort(key=lambda x: self.diff_order.get(x.get("difficulty",""),99))

        if not matched_items:
            self.empty_tip.setVisible(True)
            return
        self.empty_tip.setVisible(False)

        for item in matched_items:
            li = QListWidgetItem()
            li.setSizeHint(QSize(0, 48))
            w = QWidget()
            lay = QHBoxLayout(w)
            lay.setContentsMargins(10,4,10,4)
            lay.setSpacing(12)

            name_label = QLabel(item["name"])
            name_label.setStyleSheet("color:#D8DEE8;font-size:15px;")

            tag_label = QLabel(item["difficulty"])
            c = self.diff_color_map.get(item["difficulty"],"#888888")
            tag_label.setStyleSheet(f"""
                background:{c};color:#000;
                padding:3px 10px;
                border-radius:14px;
                font-size:13px;font-weight:bold;
            """)

            lay.addWidget(name_label)
            lay.addStretch()
            lay.addWidget(tag_label)

            li.setData(Qt.UserRole, item)
            self.list_widget.addItem(li)
            self.list_widget.setItemWidget(li, w)

    def _on_item_clicked(self, item):
        data = item.data(Qt.UserRole)
        if data:
            self.show_detail(data)

    def show_detail(self, data: dict):
        color = self.diff_color_map.get(data["difficulty"], "#888888")

        from core import theme as _T
        c = _T.palette()
        html = f"""
        <h2 style="color:{c['text']};margin:0;font-size:20px;font-weight:bold;">{data['name']}</h2>
        <p style="color:{c['accent2']};font-size:14px;margin-top:2px;">{data['url']}</p>
        <hr style="border:none;border-top:1px solid {c['border']};margin:14px 0;">
        <p style="color:{c['text2']};line-height:2.0;font-size:15px;">{data['content']}</p>
        """

        self.detail_view.setHtml(html)
        self._current_url = data["url"]
        self._goto(2, "靶场详情")

    def _open_current_url(self):
        if not self._current_url:
            return
        QDesktopServices.openUrl(QUrl(self._current_url))
        self.range_opened.emit(self._current_url)

    def _copy_url_to_clipboard(self):
        if not self._current_url:
            return
        clipboard = QApplication.clipboard()
        clipboard.setText(self._current_url)
        self.btn_copy.setToolTip("✅链接已复制！")
        self.btn_copy.showToolTip()
