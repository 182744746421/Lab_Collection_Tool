# -*- coding: utf-8 -*-
"""靶场工具-制作流程图（开发 / 构建 / 发布链路，按真实代码与框架）"""
import os
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = r"G:\the location of software\设计文档"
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
    font = f(size, bold)
    lines = s.split("\n")
    hs = [d.textbbox((0, 0), ln, font=font)[3] - d.textbbox((0, 0), ln, font=font)[1] for ln in lines]
    total = sum(hs) + spacing * (len(lines) - 1)
    ha, va = (anchor + "m")[:2]
    y = xy[1] - total / 2 if va == "m" else xy[1]
    for ln, h in zip(lines, hs):
        a = {"l": "la", "r": "ra"}.get(ha, "ma")
        d.text((xy[0], y), ln, font=font, fill=fill, anchor=a)
        y += h + spacing


def arrow(d, p0, p1, fill=CY, width=4, head=14, dash=False):
    import math
    if dash:
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        dist = math.hypot(dx, dy)
        n = int(dist // 18)
        for i in range(0, n, 2):
            a = (p0[0] + dx * i / n, p0[1] + dy * i / n)
            b = (p0[0] + dx * (i + 1) / n, p0[1] + dy * (i + 1) / n)
            d.line([a, b], fill=fill, width=3)
    else:
        d.line([p0, p1], fill=fill, width=width)
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    for a in (ang - 0.42, ang + 0.42):
        d.line([p1, (p1[0] - head * math.cos(a), p1[1] - head * math.sin(a))], fill=fill, width=width)


W, H = 2500, 1730
img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)
d.rectangle((0, 0, W, 150), fill=INK)
text(d, (70, 62), "靶场工具 · 制作流程图", 54, True, WHITE, anchor="lm")
text(d, (W - 70, 64), "骨架 → 页面 → 系统能力 → 运行时 → 环境自举 → 打包 → 发布验证",
     26, False, "#9FD6CE", anchor="rm")

ROWS = [
    ("1", "工程\n骨架", INK, [
        "按职责分层：主题、弹窗、配置、日志总线、单实例",
        "        提权、代理、证书、靶场运行时、加载动画",
        "建靶场列表、设置中心、代理中心三个页面 + 靶场清单与配置文件",
    ], ["可运行的空壳主窗口", "统一的目录与常量约定"]),
    ("2", "界面\n与交互", CY, [
        "主窗口侧边栏导航，页面懒加载，切页保留状态",
        "靶场列表页 + 详情页：详情页构造时建一次，切页复用不重建",
        "主题、圆角、配色统一走主题模块；加载动画用靶纸自绘，进度跟真实阶段",
    ], ["列表页 / 详情页 / 设置页 / 代理页", "统一视觉规范"]),
    ("3", "系统能力\n封装", CY, [
        "单实例：命名管道互斥，第二次启动直接激活旧窗口",
        "代理：系统代理读写（注册表 + 命令行），含备份与还原",
        "提权：按需单条命令提权，不申请整机常驻权限；证书与日志总线",
    ], ["单实例锁、代理模块、提权模块", "日志统一出口"]),
    ("4", "靶场\n运行时", "#3C7FB1", [
        "靶场管理状态机：空闲→启动中→运行→关闭中→失败，1.5 s 轮询",
        "Docker 后端走 WSL2 引擎；PHP 后端用内置运行时起本地服务",
        "下载器 6 路分段 + 断点续传；页面探活 200 才判就绪；失败统一还原",
    ], ["一键配置环境闭环", "端口映射在 Windows 侧可达"]),
    ("5", "环境\n自举", "#3C7FB1", [
        "WSL 校验 → 安装 Docker 引擎（约 80 MB）→ 写入三个国内镜像加速源",
        "→ 设为开机自启 → 默认用户免密调用 → 校验引擎版本",
        "PHP 运行时随安装包携带，用户零安装；Docker Desktop 不作为依赖",
    ], ["一键安装 Docker Engine", "免安装 PHP 运行时"]),
    ("6", "打包\n构建", OR, [
        "全量语法校验 → 单目录模式打包出主程序",
        "复制运行时、靶场清单、配置文件进打包目录（合计约 212 MB）",
        "压缩成便携包 → 编译生成带中文向导的安装程序",
    ], ["主程序（单目录）", "安装包 + 便携压缩包"]),
    ("7", "发布\n与验证", OR, [
        "版本号三处同步：程序版本、安装包版本、说明文档下载表",
        "提交指定改动 → 推送到远端仓库（走 HTTP/1.1 规避断连）",
        "创建 GitHub Release 并上传两个安装资产；离屏界面测试 + 安装后实机启动 + 单实例验证",
    ], ["GitHub Release（安装包 + 压缩包）", "验收记录、可回滚的版本序列"]),
]

TOP = 200
RH = 180
GAP = 16
X_BADGE = 110
X_STAGE = 180
X_WORK = 560
BOX_OUT = (1570, 2420)

for i, (num, stage, color, work, out) in enumerate(ROWS):
    y0 = TOP + i * (RH + GAP)
    y1 = y0 + RH
    d.rounded_rectangle((60, y0, W - 60, y1), radius=14, fill=WHITE, outline=LINE, width=2)
    d.rounded_rectangle((60, y0, 68, y1), radius=4, fill=color)

    d.ellipse((X_BADGE - 34, y0 + RH / 2 - 34, X_BADGE + 34, y0 + RH / 2 + 34), fill=color)
    text(d, (X_BADGE, y0 + RH / 2 - 2), num, 28, True, WHITE)

    text(d, (X_STAGE, y0 + RH / 2), stage, 28, True, INK, anchor="lm", spacing=6)

    d.line([(X_WORK - 24, y0 + 34), (X_WORK - 24, y1 - 34)], fill="#E3E9F1", width=2)
    for j, ln in enumerate(work):
        d.text((X_WORK, y0 + 44 + j * 38), ln, font=f(21), fill=INK2, anchor="la")

    bx0, bx1 = BOX_OUT
    d.rounded_rectangle((bx0, y0 + 26, bx1, y1 - 26), radius=10, fill=CY_L, outline="#CFE7E2", width=1)
    text(d, (bx0 + 24, y0 + 52), "产 物", 18, True, CY, anchor="la")
    for j, ln in enumerate(out):
        d.text((bx0 + 24, y0 + 84 + j * 33), ln, font=f(19), fill="#3D5A56", anchor="la")

    if i < len(ROWS) - 1:
        arrow(d, (X_BADGE, y1 + 2), (X_BADGE, y1 + GAP - 2), fill=color, width=4, head=12)

# 回改闭环：第 8 步验证不通过 → 回第 5 步
y8 = TOP + 6 * (RH + GAP) + RH / 2
y5 = TOP + 3 * (RH + GAP) + RH / 2
arrow(d, (46, y8), (30, y8), fill="#E05C5C", width=3, head=10, dash=True)
arrow(d, (30, y8), (30, y5), fill="#E05C5C", width=3, head=10, dash=True)
arrow(d, (30, y5), (44, y5), fill="#E05C5C", width=3, head=10, dash=True)
text(d, (110, 1598), "虚线＝缺陷回改：验证不通过回到第 4 步，改完只重跑第 6、7 步",
     19, False, "#E05C5C", anchor="lm")

# 底部说明条
d.rounded_rectangle((60, 1616, W - 60, 1698), radius=14, fill=WHITE, outline=LINE, width=2)
text(d, (92, 1657),
     "实时线推进、虚线回改。每次迭代的最小改动集：改三处版本号 + 重新打包 + 重新发版；"
     "历史版本保留在发布目录，可随时回退到上一版安装包。",
     21, False, INK2, anchor="lm")

img.save(os.path.join(OUT_DIR, "靶场工具-制作流程图.png"))
print("build flow ok")






