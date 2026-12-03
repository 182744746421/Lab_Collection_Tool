# -*- coding: utf-8 -*-
"""生成两张图：系统设计图 + 主流程图（给设计文档 / PPT 用）"""
import os
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = r"G:\the location of software\设计文档"
os.makedirs(OUT_DIR, exist_ok=True)

FONT = r"C:\Windows\Fonts\msyh.ttc"
FONT_B = r"C:\Windows\Fonts\msyhbd.ttc"

INK = "#0F2138"
INK2 = "#243352"
CY = "#0E9E8E"
CY_L = "#E6F5F2"
OR = "#E07A3E"
GREY = "#6B7488"
LINE = "#C9D2DE"
BG = "#F7F9FB"
WHITE = "#FFFFFF"


def f(size, bold=False):
    return ImageFont.truetype(FONT_B if bold else FONT, size)


def text(d, xy, s, size=26, bold=False, fill=INK, anchor="mm", spacing=8):
    """多行文字；anchor 支持 lm / rm / mm / la / ma / ra"""
    font = f(size, bold)
    lines = s.split("\n")
    hs = [d.textbbox((0, 0), ln, font=font)[3] - d.textbbox((0, 0), ln, font=font)[1] for ln in lines]
    total = sum(hs) + spacing * (len(lines) - 1)
    ha = anchor[0] if anchor else "m"
    va = anchor[1] if len(anchor) > 1 else "m"
    y = xy[1] - total / 2 if va == "m" else xy[1]
    for ln, h in zip(lines, hs):
        if ha == "l":
            d.text((xy[0], y), ln, font=font, fill=fill, anchor="la")
        elif ha == "r":
            d.text((xy[0], y), ln, font=font, fill=fill, anchor="ra")
        else:
            d.text((xy[0], y), ln, font=font, fill=fill, anchor="ma")
        y += h + spacing


def card(d, box, title, sub="", fill=WHITE, edge=LINE, bar=CY, tsize=30, ssize=22):
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, radius=14, fill=fill, outline=edge, width=2)
    d.rounded_rectangle((x0, y0, x0 + 8, y1), radius=4, fill=bar)
    cx = (x0 + x1) / 2 + 4
    cy = (y0 + y1) / 2
    if sub:
        text(d, (cx, cy - 26), title, tsize, True, INK)
        text(d, (cx, cy + 28), sub, ssize, False, GREY)
    else:
        text(d, (cx, cy), title, tsize, True, INK)


def arrow(d, p0, p1, fill=CY, width=4, head=14):
    d.line([p0, p1], fill=fill, width=width)
    import math
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    for a in (ang - 0.42, ang + 0.42):
        d.line([p1, (p1[0] - head * math.cos(a), p1[1] - head * math.sin(a))],
               fill=fill, width=width)


def diamond(d, cx, cy, w, h, label, fill="#FFF6EE", edge=OR, size=24):
    d.polygon([(cx, cy - h / 2), (cx + w / 2, cy), (cx, cy + h / 2), (cx - w / 2, cy)],
              fill=fill, outline=edge, width=2)
    text(d, (cx, cy), label, size, True, INK)


# ---------------------------------------------------------------- 图 1：系统设计图
W, H = 2600, 1600
img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)

d.rectangle((0, 0, W, 150), fill=INK)
text(d, (70, 62), "靶场工具 · 系统设计图", 54, True, WHITE, anchor="lm")
text(d, (W - 70, 66), "v1.2.6　PySide6 桌面端　·　WSL2 原生 Docker Engine", 30, False, "#9FD6CE", anchor="rm")

bands = [
    (210, 470, "交\n互\n层", "#FFFFFF", [
        ("PageMenu", "靶场菜单 / 详情页 / 环境卡 / 加载动画"),
        ("LabLoadingOverlay", "靶纸加载动画，进度跟真实阶段走"),
        ("PageSetting", "设置中心：主题 / 背景 / 自启"),
        ("PageProxy", "代理中心：系统代理读写 / 上游探测"),
    ]),
    (500, 760, "核\n心\n服\n务\n层", "#FFFFFF", [
        ("LocalLabManager", "状态机 idle→running→stopped · 1.5s 监视"),
        ("detect_env", "环境探测：WSL docker / Desktop / php -v"),
        ("download_async", "curl 6 路分段下载 · 断点续传 · 取消"),
        ("lab_source", "源码下载：ghfast → ghproxy → codeload"),
    ]),
    (790, 1050, "系\n统\n适\n配\n层", "#FFFFFF", [
        ("WSL 适配", "wsl -d Ubuntu -u root -- /usr/bin/docker"),
        ("PHP 运行时", "runtime/php 免安装，php -S 起服务"),
        ("代理与提权", "netsh winhttp + 注册表 + runas 单条提权"),
        ("本地状态", "config.json / cache / labs / Downloads"),
    ]),
    (1080, 1400, "外\n部\n依\n赖", "#FFFFFF", [
        ("WSL2 · Ubuntu 26.04", "docker.io 29.1.3（dockerd + containerd）"),
        ("Docker Engine 29.1.3", "systemd 托管，开机自启"),
        ("国内可信镜像站", "DaoCloud → 1Panel → 1ms.run → 官方"),
        ("GitHub / php.net", "Releases 分发 + ghfast 源码加速"),
    ]),
]

for (y0, y1, label, fill, items) in bands:
    d.rounded_rectangle((60, y0, 300, y1), radius=16, fill=CY_L, outline=LINE, width=2)
    text(d, (180, (y0 + y1) / 2), label, 30, True, CY)
    n = len(items)
    x0 = 330
    gap = 24
    bw = (W - 60 - x0 - gap * (n - 1)) / n
    for i, (t, s) in enumerate(items):
        bx0 = x0 + i * (bw + gap)
        card(d, (bx0, y0, bx0 + bw, y1), t, s)

# 层间箭头
for ax in (1200,):
    arrow(d, (ax, 470), (ax, 498), width=5, head=16)
    arrow(d, (ax, 760), (ax, 788), width=5, head=16)
    arrow(d, (ax, 1050), (ax, 1078), width=5, head=16)

d.rounded_rectangle((60, 1440, W - 60, 1540), radius=14, fill="#FFFFFF", outline=LINE, width=2)
text(d, (90, 1490),
     "设计取舍：Windows 侧不装 Docker Desktop（省内存、无 GUI）；引擎装进 WSL2，Windows 侧统一用 "
     "wsl -d Ubuntu -u root -- /usr/bin/docker 调用；容器端口映射对 Windows 的 127.0.0.1 仍然可达。",
     24, False, INK2, anchor="lm")

img.save(os.path.join(OUT_DIR, "靶场工具-系统设计图.png"))
print("design ok")




# ---------------------------------------------------------------- 图 2：主流程图
W, H = 2400, 1900
img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)
d.rectangle((0, 0, W, 140), fill=INK)
text(d, (70, 58), "靶场工具 · 主流程图", 54, True, WHITE, anchor="lm")
text(d, (W - 70, 60), "选中靶场 → 一键配置环境 → 就绪 / 还原", 28, False, "#9FD6CE", anchor="rm")

CX = 930
BW = 700
LX = 520
RX = 1340

def box(cx, cy, title, sub="", fill=WHITE, edge=LINE, bar=CY, ts=28, ss=21, w=BW, h=118):
    card(d, (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), title, sub, fill, edge, bar, ts, ss)

def pill(cx, cy, label, fill=INK, fg=WHITE, w=560, size=28):
    d.rounded_rectangle((cx - w / 2, cy - 50, cx + w / 2, cy + 50), radius=50, fill=fill)
    text(d, (cx, cy), label, size, True, fg)

pill(CX, 200, "选中靶场 → 点「一键配置环境」", INK, WHITE, 620)
arrow(d, (CX, 250), (CX, 300))

diamond(d, CX, 390, 620, 150, "已经 running？")
box(1540, 390, "直接连入", "读 url_of() → 打开浏览器（只开一次）", fill="#F3FBF9", edge=CY, w=400, h=130)
arrow(d, (CX + 310, 390), (1540 - 200, 390))
text(d, (CX + 330, 350), "是", 24, True, CY, anchor="lm")
text(d, (CX + 330, 452), "否", 24, True, OR, anchor="lm")
arrow(d, (CX, 465), (CX, 512), fill=OR)

box(CX, 580, "第 1/3 步：备份当前环境", "代理 / 端口占用 / 同名容器 记录到 cache/state")
arrow(d, (CX, 640), (CX, 690))

arrow(d, (CX, 640), (CX, 716))
d.line([(LX, 716), (RX, 716)], fill=GREY, width=3)
arrow(d, (LX, 716), (LX, 838), fill=CY)
arrow(d, (RX, 716), (RX, 838), fill=OR)
text(d, (LX + 24, 682), "① Docker 路线", 26, True, CY, anchor="lm")
text(d, (RX - 24, 682), "② PHP 路线（免 Docker）", 26, True, OR, anchor="rm")

# 左列：Docker
box(LX, 900, "第 2/3 步：确认引擎在跑", "ensure_docker → wsl systemctl start docker", fill="#F3FBF9")
arrow(d, (LX, 962), (LX, 1010))
box(LX, 1070, "拉镜像（按序回退）", "DaoCloud → 1Panel → 1ms.run → 官方", fill="#F3FBF9")
arrow(d, (LX, 1132), (LX, 1180))
box(LX, 1240, "第 3/3 步：起容器", "docker rm -f → docker run -d --name -p", fill="#F3FBF9")
arrow(d, (LX, 1302), (LX, 1346))
diamond(d, LX, 1426, 560, 150, "URL 探活 200？", fill="#F3FBF9", edge=CY)

# 右列：PHP
box(RX, 900, "第 2/3 步：定位源码", "labs/<slug> 或面板 www 目录", fill="#FFF6EE", edge=OR, bar=OR)
arrow(d, (RX, 962), (RX, 1010))
box(RX, 1070, "第 3/3 步：起内置服务器", "php -S 127.0.0.1:<port> -t 源码目录", fill="#FFF6EE", edge=OR, bar=OR)
arrow(d, (RX, 1132), (RX, 1180))
diamond(d, RX, 1260, 520, 150, "URL 探活 200？", fill="#FFF6EE", edge=OR)

# 成功汇合
pill(CX, 1602, "标记 running → 靶纸动画收尾 → 打开浏览器", CY, WHITE, 700, 26)
arrow(d, (LX, 1502), (LX, 1540), fill=CY, width=4)
arrow(d, (LX, 1540), (700, 1540), fill=CY, width=4)
arrow(d, (700, 1540), (700, 1552), fill=CY, width=4, head=10)
text(d, (LX + 52, 1480), "是", 24, True, CY, anchor="lm")

arrow(d, (RX, 1336), (RX, 1540), fill=OR, width=4)
arrow(d, (RX, 1540), (1160, 1540), fill=OR, width=4)
arrow(d, (1160, 1540), (1160, 1552), fill=OR, width=4, head=10)
text(d, (RX - 52, 1378), "是", 24, True, OR, anchor="rm")

# 失败路径
box(CX, 1770, "还原环境 → 提示原因", "删容器 / 杀进程 / 恢复代理与端口，回到 idle",
    fill="#FFF2F0", edge="#E05C5C", bar="#E05C5C")
arrow(d, (LX - 280, 1426), (LX - 350, 1426), fill="#E05C5C", width=4)
arrow(d, (LX - 350, 1426), (LX - 350, 1690), fill="#E05C5C", width=4)
arrow(d, (LX - 350, 1690), (CX - 300, 1706), fill="#E05C5C", width=4)
text(d, (LX - 300, 1404), "否", 24, True, "#E05C5C", anchor="lm")

arrow(d, (RX + 260, 1260), (1730, 1260), fill="#E05C5C", width=4)
arrow(d, (1730, 1260), (1730, 1690), fill="#E05C5C", width=4)
arrow(d, (1730, 1690), (1230, 1690), fill="#E05C5C", width=4)
text(d, (RX + 280, 1232), "否", 24, True, "#E05C5C", anchor="lm")

# 右侧：环境自举（一次性）
PX = 2060
d.rounded_rectangle((PX - 320, 620, PX + 320, 1720), radius=18, fill="#FFFFFF", outline=LINE, width=2)
text(d, (PX, 676), "环境自举（一次性）", 30, True, INK)
text(d, (PX, 722), "「一键安装 Docker Engine（WSL2）」", 22, False, CY)
steps = [
    ("① 校验 WSL", "wsl.exe 存在 / wsl -l -q 有 Ubuntu"),
    ("② 安装引擎", "apt install docker.io（约 80 MB）"),
    ("③ 写加速源", "/etc/docker/daemon.json 三个镜像站"),
    ("④ 开机自启", "systemctl enable --now docker"),
    ("⑤ 免 sudo", "usermod -aG docker 默认用户"),
    ("⑥ 校验", "docker --version / docker info"),
]
yy = 780
for i, (t, s) in enumerate(steps):
    d.rounded_rectangle((PX - 280, yy, PX + 280, yy + 104), radius=12, fill="#F3FBF9", outline=LINE, width=1)
    text(d, (PX, yy + 36), t, 24, True, INK)
    text(d, (PX, yy + 74), s, 20, False, GREY)
    if i < len(steps) - 1:
        arrow(d, (PX, yy + 104), (PX, yy + 128), width=3, head=10)
    yy += 128
text(d, (PX, 1676), "没装 WSL → 提示 wsl --install -d Ubuntu", 20, False, OR)

img.save(os.path.join(OUT_DIR, "靶场工具-主流程图.png"))
print("flow ok")



