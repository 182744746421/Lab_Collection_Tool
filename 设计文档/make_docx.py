# -*- coding: utf-8 -*-
import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

OUT = r"G:\the location of software\设计文档"
FIG1 = os.path.join(OUT, "靶场工具-系统设计图.png")
FIG2 = os.path.join(OUT, "靶场工具-主流程图.png")
DOCX = os.path.join(OUT, "靶场工具-流程表与设计图.docx")

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(2.2)
sec.top_margin = Cm(2.2)
sec.bottom_margin = Cm(2.0)

st = doc.styles["Normal"]
st.font.name = "宋体"
st.font.size = Pt(10.5)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
st.paragraph_format.line_spacing = 1.35
st.paragraph_format.space_after = Pt(6)


def run_font(r, name="宋体", size=10.5, bold=False, color=None):
    r.font.name = name
    r.font.size = Pt(size)
    r.bold = bold
    r._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    if color:
        r.font.color.rgb = RGBColor(*color)


def body(txt, size=10.5, bold=False, indent=True, space_before=0, space_after=6, align=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    if indent:
        p.paragraph_format.first_line_indent = Pt(21)
    if align:
        p.alignment = align
    run_font(p.add_run(txt), size=size, bold=bold)
    return p


def heading(txt, level=1):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.keep_with_next = True
    run_font(p.add_run(txt), name="微软雅黑", size=14 if level == 1 else 12, bold=True, color=(15, 33, 56))
    return p


def caption(txt):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(10)
    run_font(p.add_run(txt), size=9, color=(107, 116, 136))
    return p


def shade(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:color"), "auto")
    sh.set(qn("w:fill"), hex_color)
    tcPr.append(sh)


def no_split(row):
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:cantSplit")
    trPr.append(el)


def repeat_head(row):
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    trPr.append(el)


def cell_text(cell, txt, size=9, bold=False, color=None, align=WD_ALIGN_PARAGRAPH.LEFT):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.15
    run_font(p.add_run(txt), size=size, bold=bold, color=color)


# 封面标题
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(6)
run_font(p.add_run("靶场工具 · 流程表与设计图"), name="微软雅黑", size=20, bold=True, color=(15, 33, 56))

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(4)
run_font(p.add_run("软件设计说明（配套 PPT 答辩材料）"), size=11, color=(107, 116, 136))

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(16)
run_font(p.add_run("版本 v1.2.6　·　2026 年 12 月　·　PySide6 桌面端 / WSL2 Docker Engine"), size=9, color=(107, 116, 136))

body("本文档给出靶场工具的系统分层设计图、主流程图，以及与之对应的启动流程表和环境自举流程表。"
     "全部实现细节与软件内代码一致：Windows 侧不安装 Docker Desktop，Docker 引擎安装在 WSL2 的 Ubuntu 发行版中，"
     "界面统一以 wsl -d Ubuntu -u root -- /usr/bin/docker 调用引擎；PHP 靶场使用内置的免安装 PHP 运行时以 php -S 起服务。")

# 一、系统设计图
heading("一、系统设计图")
body("整体为四层结构：交互层负责页面与动画，核心服务层负责生命周期与下载，系统适配层封装 WSL、PHP、代理与本地状态，"
     "外部依赖层是可替换的第三方组件。层与层之间只通过明确的函数出口交互，因此更换镜像站或引擎后端不影响上层页面。")
doc.add_picture(FIG1, width=Cm(16.4))
doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
caption("图 1　靶场工具系统设计图（v1.2.6）")

# 二、主流程图
heading("二、主流程图")
body("主流程以“选中靶场 → 点一键配置环境”为唯一起点：先判断是否已在运行、备份当前环境，再按靶场配置分成 Docker 与 PHP 两条路线，"
     "任意路线探活成功即进入就绪态，失败则统一走还原分支；运行期间每 1.5 秒轮询一次状态，退出时自动还原。"
     "右侧为一次性的环境自举流程，只在用户点“一键安装 Docker Engine（WSL2）”时执行。")
doc.add_picture(FIG2, width=Cm(16.4))
doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
caption("图 2　靶场工具主流程图（含环境自举分支）")

# 三、启动流程表
doc.add_page_break()
heading("三、启动流程表")
body("下表逐步对应软件中的实际函数与判定条件，可用于答辩讲解与后续维护对照。", space_after=8)

rows = [
    ("1", "选中靶场", "在靶场列表点击卡片或「启动」", "读取 labs 清单，进入详情页，读取该靶场的启动配置", "详情页显示正确名称、端口与镜像／目录信息", "配置缺失时禁用启动按钮并提示"),
    ("2", "一键配置环境", "点击「一键配置环境」", "创建后台线程，调用 LocalLabManager.start(key)，加载动画开始播放", "状态 idle→starting，按钮置灰", "线程异常时捕获并回到 idle"),
    ("3", "第 1/3 步 备份环境", "worker 启动", "记录系统代理设置、目标端口占用情况、同名容器，写入 cache/state", "快照文件写入成功", "快照失败则中止并提示，不做后续动作"),
    ("4", "路线判定", "备份完成", "按靶场配置选择 Docker 路线或 PHP 路线", "选定 backend 并写日志", "两条路线均不可用则直接进入还原"),
    ("5", "第 2/3 步 确认引擎", "Docker 路线", "ensure_docker：wsl 内 systemctl start docker（失败退回 service docker start），随后轮询 docker info", "docker info 返回 ServerVersion", "引擎起不来则提示安装引擎并输出日志尾行"),
    ("6", "镜像准备", "引擎就绪", "按序尝试 DaoCloud → 1Panel → 1ms.run → 官方源执行 docker pull", "镜像在本地镜像列表中存在", "全部源失败则跳过该镜像并进入还原"),
    ("7", "第 3/3 步 起容器", "镜像就绪", "docker rm -f 同名容器后 docker run -d --name <key> -p 127.0.0.1:<port>:<容器端口>", "容器状态 Up", "run 报错则收集 stderr 并还原"),
    ("8", "URL 探活", "容器启动", "循环 GET http://127.0.0.1:<port>，间隔 300 ms，总超时 60 s", "HTTP 200", "超时或非 200 则还原并提示端口／镜像排查"),
    ("9", "PHP 路线", "判定为 PHP 靶场", "定位 labs/<slug> 源码目录，启动 php -S 127.0.0.1:<port> -t 目录，子进程托管", "进程存活且探活 200", "端口占用则换端口重试一次，仍失败还原"),
    ("10", "就绪", "任一路线探活成功", "状态置 running，写入 url；加载动画收尾；仅调用一次 openUrl 打开浏览器", "浏览器打开靶场首页，按钮显示「已就绪」", "openUrl 失败则展示可复制的地址"),
    ("11", "运行监视", "每 1.5 s 定时器", "_tick 检查容器／进程存活与端口连通", "界面状态与实际一致", "检测到退出则自动还原并提示"),
    ("12", "关闭与退出", "点击停止或关闭主窗口", "_restore：删除容器、结束 php 进程、恢复代理与端口占用", "回到 idle，state 清理完成", "还原失败则保留日志供排查"),
]

cols = [Cm(1.1), Cm(2.5), Cm(2.2), Cm(5.8), Cm(2.6), Cm(2.4)]
tb = doc.add_table(rows=1, cols=6)
tb.style = "Table Grid"
tb.alignment = WD_TABLE_ALIGNMENT.CENTER
tb.autofit = False
hdr = ["序号", "阶段", "触发条件", "主要动作", "成功判据", "失败回退"]
for i, h in enumerate(hdr):
    c = tb.rows[0].cells[i]
    c.width = cols[i]
    cell_text(c, h, size=9, bold=True, color=(255, 255, 255), align=WD_ALIGN_PARAGRAPH.CENTER)
    shade(c, "0F2138")
for r in rows:
    cells = tb.add_row().cells
    for i, v in enumerate(r):
        cells[i].width = cols[i]
        cell_text(cells[i], v, size=8.5,
                  align=WD_ALIGN_PARAGRAPH.CENTER if i in (0, 1) else WD_ALIGN_PARAGRAPH.LEFT)
repeat_head(tb.rows[0])
for r in tb.rows:
    no_split(r)
caption("表 1　启动主流程表（对应 LocalLabManager 状态机）")

# 四、环境自举流程表
heading("四、环境自举流程表")
body("环境自举是软件内「一键安装 Docker Engine（WSL2）」按钮背后的完整动作序列，全部在 WSL Ubuntu 中以 root 执行，"
     "完成后 Windows 侧无需安装任何 Docker 组件。", space_after=8)

boot = [
    ("E1", "校验 WSL", "wsl.exe 是否存在，wsl -l -q 是否含 Ubuntu", "存在且发行版可用", "提示先执行 wsl --install -d Ubuntu"),
    ("E2", "安装引擎", "apt-get update 后 apt-get install -y --no-install-recommends docker.io（约 80 MB）", "返回码 0 且出现 docker 可执行文件", "输出 apt 报错尾行，提示换源后重试"),
    ("E3", "写加速源", "写入 /etc/docker/daemon.json，registry-mirrors 依次为 DaoCloud、1Panel、1ms.run", "文件内容校验通过", "保留原文件备份并回显错误"),
    ("E4", "开机自启", "systemctl enable --now docker，失败退回 service docker start", "systemctl is-active 为 active", "提示 WSL 未启用 systemd"),
    ("E5", "免 sudo", "usermod -aG docker 默认用户（getent passwd 1000）", "用户已在 docker 组", "忽略并提示需重新登录 WSL"),
    ("E6", "校验", "执行 docker --version 与 docker info --format 校验服务端", "输出 VERIFY 引擎版本号", "视为安装失败并保留日志"),
]

tb2 = doc.add_table(rows=1, cols=5)
tb2.style = "Table Grid"
tb2.alignment = WD_TABLE_ALIGNMENT.CENTER
tb2.autofit = False
cols2 = [Cm(1.3), Cm(2.4), Cm(7.0), Cm(2.9), Cm(3.0)]
h2 = ["步骤", "阶段", "执行内容", "成功判据", "失败处理"]
for i, h in enumerate(h2):
    c = tb2.rows[0].cells[i]
    c.width = cols2[i]
    cell_text(c, h, size=9, bold=True, color=(255, 255, 255), align=WD_ALIGN_PARAGRAPH.CENTER)
    shade(c, "0E9E8E")
for r in boot:
    cells = tb2.add_row().cells
    for i, v in enumerate(r):
        cells[i].width = cols2[i]
        cell_text(cells[i], v, size=8.5,
                  align=WD_ALIGN_PARAGRAPH.CENTER if i in (0, 1) else WD_ALIGN_PARAGRAPH.LEFT)
repeat_head(tb2.rows[0])
for r in tb2.rows:
    no_split(r)
caption("表 2　环境自举流程表（一键安装 Docker Engine）")

# 五、关键设计决策
heading("五、关键设计决策")
items = [
    ("引擎位置", "Docker Engine 装在 WSL2 Ubuntu 内，Windows 侧不装 Docker Desktop：无桌面 GUI、常驻内存更小，比赛机器无虚拟化冲突风险。"),
    ("调用方式", "界面统一通过 wsl -d Ubuntu -u root -- /usr/bin/docker 调用，容器端口映射对 Windows 的 127.0.0.1 直接可达，无需额外端口转发。"),
    ("镜像来源", "拉取走国内可信站 DaoCloud、1Panel、1ms.run，官方源兜底；安装包本身国内无镜像，仍走官方 CDN，入口探测后择可用地址。"),
    ("探活即就绪", "不以“命令返回 0”判成功，而是以 HTTP 200 探活为唯一就绪判据，避免容器起来了但服务没起来的假就绪。"),
    ("只开一次浏览器", "新增 _opened_key 标记，同一靶场一次启动只允许打开一次页面，杜绝状态广播导致的重复标签页。"),
    ("失败必还原", "任一步失败都走统一还原分支，删除容器、结束进程、恢复代理与端口，保证下次启动环境干净。"),
]
for name, desc in items:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.left_indent = Cm(0.6)
    run_font(p.add_run("● "), size=10.5, color=(14, 158, 142))
    run_font(p.add_run(name + "："), size=10.5, bold=True)
    run_font(p.add_run(desc), size=10.5)

doc.save(DOCX)
print("docx ok", os.path.getsize(DOCX))




