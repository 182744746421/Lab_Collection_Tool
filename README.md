# 靶场工具 · Lab Collection Tool

一个 Windows 桌面端（PySide6）的靶场集成工具：把 XSS-Labs、DVWA、Pikachu、SQLi-Labs、Upload-Labs、Juice Shop 收进一个界面，一键起环境、一键进浏览器、退出自动还原。

## 下载

到 [Releases](https://github.com/182744746421/Lab_Collection_Tool/releases) 下最新版，两个包内容一样：

| 文件 | 适合 | 说明 |
|---|---|---|
| `LabTool_v1.2.7_setup.exe` | 想省事 | 双击安装，装到 `Program Files\靶场工具`，自动建开始菜单/桌面快捷方式 |
| `LabTool_v1.2.7_win64.zip` | 想便携 | 解压即用，不写注册表，删目录就干净 |

软件自带 **PHP 8.4 运行时** 和 **XSS-Labs 源码**，不需要装小皮面板、也不用自己装 PHP；走 Docker 的靶场会把引擎装进 WSL2 的 Ubuntu（软件内一键安装，约 80 MB），不需要 Docker Desktop；镜像拉取自动走国内可信镜像站。

## 功能

- **靶场导航**：按难度分级的靶场清单、搜索、自定义靶场增删改
- **一键配置环境**：自动备份当前环境 → 启动 Docker 容器 / PHP 内置服务器 → 打开浏览器 → 退出时还原系统代理与端口
- **打开靶场的加载动画**：自绘靶纸，进度弧跟真实启动进度走，弧尾弹头带拖尾，跨档打弹孔，完成时"命中靶心"再打开浏览器；`Esc` 可跳过动画
- **DNS 守护 + 标签页监控**：打开国内/国外靶场时自动备份并切到 DHCP 默认 DNS，用系统默认浏览器打开，按标签页监控，页面关掉自动还原（一次 UAC）\n- **代理中心**：系统代理读写、上游代理检测、协议补全
- **设置中心**：深/浅主题、背景样式、开机自启、单实例

## 本地跑源码

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python 测试框架.py
```

## 打包

```bash
# 1) exe（onedir）
.venv\Scripts\python -m PyInstaller 测试框架.spec --noconfirm --distpath dist --workpath build

# 2) 把 runtime\php、labs\ 拷到 dist\靶场工具 同级（spec 有意不打进 exe）

# 3) 安装包（需要 Inno Setup 6）
"C:\Program Files\...\ISCC.exe" installer.iss
```

## 靶场入口

| 靶场 | 依赖 | 地址 |
|---|---|---|
| XSS-Labs | 自带 PHP | http://127.0.0.1:8085/ |
| DVWA | Docker | http://127.0.0.1/ |
| Pikachu | Docker | http://127.0.0.1:8082/ |
| SQLi-Labs | Docker | http://127.0.0.1:8083/ |
| Upload-Labs | Docker | http://127.0.0.1:8084/ |
| Juice Shop | Docker | http://127.0.0.1:3000/ |

> 仅用于本地学习与授权测试环境。


