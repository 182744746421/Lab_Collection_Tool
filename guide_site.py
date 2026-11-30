"""
代理中心 · 使用指南网页（内置本地服务器）
------------------------------------------------
用途：
    1) page_proxy 里的「使用指南」按钮调用本模块的 open_guide()，
       自动在 127.0.0.1 起一个只读网页服务，再用默认浏览器打开。
    2) 网页内容是写死的 HTML，不依赖外网、不需要额外依赖（只用标准库）。

对外接口：
    open_guide() -> str        起服务并打开浏览器，返回网址（失败返回 ""）
    start_server() -> str      只起服务，返回网址
    stop_server() -> None      关闭服务
"""

from __future__ import annotations

import contextlib
import http.server
import socket
import threading
import webbrowser

GUIDE_HOST = "127.0.0.1"
GUIDE_PORT = 15901
GUIDE_PORT_MAX = 15980
GUIDE_TITLE = "代理中心 · 使用指南"

_server: "http.server.ThreadingHTTPServer | None" = None
_thread: "threading.Thread | None" = None
_lock = threading.Lock()


# ============================================================
#  网页内容
# ============================================================
HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>代理中心 · 使用指南</title>
<style>
:root{
  --bg:#0B0F16; --panel:#121826; --panel2:#161E2E; --line:#232C40;
  --text:#E6EAF2; --muted:#8B93A7; --blue:#4C7DFF; --green:#5BD08B;
  --red:#FF6B6B; --amber:#E0A33E;
}
*{box-sizing:border-box}
body{
  margin:0; background:
    radial-gradient(1200px 600px at 15% -10%, #16203a 0%, transparent 60%),
    radial-gradient(900px 500px at 95% 0%, #1a1630 0%, transparent 55%),
    var(--bg);
  color:var(--text);
  font:14px/1.75 "Microsoft YaHei UI","Microsoft YaHei",system-ui,-apple-system,sans-serif;
  padding:0 0 80px;
}
.wrap{max-width:1080px;margin:0 auto;padding:0 24px}
header{padding:46px 0 26px}
.brand{display:flex;align-items:center;gap:14px}
.logo{
  width:44px;height:44px;border-radius:12px;flex:0 0 auto;
  background:linear-gradient(135deg,#4C7DFF,#7C5CFF);
  display:grid;place-items:center;font-size:20px;font-weight:800;color:#fff;
  box-shadow:0 8px 24px #4C7DFF33;
}
h1{font-size:24px;margin:0;letter-spacing:.5px}
.sub{color:var(--muted);font-size:13px;margin-top:6px}
.badge{
  display:inline-block;margin-left:10px;padding:2px 9px;border-radius:999px;
  font-size:11px;color:var(--green);border:1px solid #5BD08B55;background:#5BD08B14;
}
nav{
  position:sticky;top:0;z-index:10;margin:6px 0 26px;
  background:#0B0F16e6;backdrop-filter:blur(10px);
  border-bottom:1px solid var(--line);
}
nav .wrap{display:flex;gap:8px;flex-wrap:wrap;padding-top:12px;padding-bottom:12px}
nav a{
  color:var(--muted);text-decoration:none;font-size:13px;
  padding:6px 12px;border-radius:8px;border:1px solid transparent;
}
nav a:hover{color:#fff;border-color:var(--line);background:var(--panel2)}
.card{
  background:linear-gradient(180deg,var(--panel),#101623);
  border:1px solid var(--line);border-radius:16px;padding:22px 24px;margin-bottom:18px;
}
.card h2{
  font-size:16px;margin:0 0 14px;display:flex;align-items:center;gap:10px;
}
.card h2 .n{
  width:24px;height:24px;border-radius:8px;background:#4C7DFF1f;color:#8FB0FF;
  font-size:13px;display:grid;place-items:center;font-weight:700;flex:0 0 auto;
}
h3{font-size:14px;margin:18px 0 8px;color:#C9D3E6}
p{margin:8px 0;color:#C9D3E6}
.muted{color:var(--muted)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px}
.mode{
  border:1px solid var(--line);border-radius:12px;padding:14px 16px;background:#0E1420;
}
.mode .t{font-weight:700;margin-bottom:6px;display:flex;align-items:center;gap:8px}
.dot{width:8px;height:8px;border-radius:50%;display:inline-block}
.k{color:#8FB0FF}
ol,ul{padding-left:22px;margin:8px 0}
li{margin:6px 0;color:#C9D3E6}
li b{color:#fff;font-weight:600}
code{
  background:#0A0E17;border:1px solid #1C2436;border-radius:6px;
  padding:1px 6px;font-family:Consolas,"Cascadia Mono",monospace;font-size:12.5px;color:#9FC3FF;
}
pre{
  background:#0A0E17;border:1px solid #1C2436;border-radius:10px;padding:14px 16px;
  overflow:auto;font-family:Consolas,"Cascadia Mono",monospace;font-size:12.5px;color:#B9C8E4;
}
pre .c{color:#5E6B85}
table{width:100%;border-collapse:collapse;margin-top:10px;font-size:13px}
th,td{border-bottom:1px solid var(--line);padding:10px 12px;text-align:left;vertical-align:top}
th{color:var(--muted);font-weight:600;font-size:12.5px}
.tag{display:inline-block;padding:1px 8px;border-radius:6px;font-size:11.5px}
.tag.ok{color:var(--green);background:#5BD08B14;border:1px solid #5BD08B44}
.tag.bad{color:var(--red);background:#FF6B6B12;border:1px solid #FF6B6B44}
.tag.warn{color:var(--amber);background:#E0A33E14;border:1px solid #E0A33E44}
.flow{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-top:12px}
.step{
  border:1px solid var(--line);background:#0E1420;border-radius:10px;
  padding:10px 14px;font-size:13px;
}
.arrow{color:#4C7DFF}
.note{
  border-left:3px solid var(--blue);background:#4C7DFF0f;border-radius:0 10px 10px 0;
  padding:10px 14px;margin-top:12px;color:#C9D3E6;
}
.note.warn{border-left-color:var(--amber);background:#E0A33E0f}
.note.bad{border-left-color:var(--red);background:#FF6B6B0d}
footer{color:#5E6B85;font-size:12px;text-align:center;padding:28px 0 0}
@media (max-width:640px){h1{font-size:20px}.card{padding:18px}}
</style>
</head>
<body>

<header class="wrap">
  <div class="brand">
    <div class="logo">靶</div>
    <div>
      <h1>代理中心 · 使用指南 <span class="badge">本地网页 · 离线可用</span></h1>
      <div class="sub">靶场工具 —— 给靶场流量单独配代理，并把代理安全地交给 Edge / 系统</div>
    </div>
  </div>
</header>

<nav>
  <div class="wrap">
    <a href="#p1">① 先搞清楚三种模式</a>
    <a href="#p2">② 五步跑通</a>
    <a href="#p3">③ 看懂验证结果</a>
    <a href="#p4">④ 让 Edge 走代理</a>
    <a href="#p5">⑤ 靶场和代理怎么联动</a>
    <a href="#p6">⑥ 报错对照表</a>
    <a href="#p7">⑦ 收尾规矩</a>
    <a href="#p8">⑧ 设置页怎么用</a>
  </div>
</nav>

<main class="wrap">

  <div class="card">
    <h2><span class="n">0</span>这东西到底在干什么</h2>
    <p>你电脑上真正“翻出去”的是 <b>v2rayN / Clash / Burp</b> 这类代理软件，它们在本机开一个端口（比如
      <code>127.0.0.1:10808</code>）。本工具<b>不负责建节点</b>，它负责三件事：</p>
    <ul>
      <li><b>复用</b>：把靶场请求挂到那个本地端口上，只让靶场流量走代理；</li>
      <li><b>搭桥</b>：Windows 系统代理只认 HTTP，SOCKS5 写不进去 —— 工具在本机起一个 HTTP 桥
        <code>127.0.0.1:15800</code>，把 HTTP 转成 SOCKS5 再交给上游；</li>
      <li><b>作证</b>：比对「直连出口 IP」和「代理出口 IP」，IP 变了才算真的生效，不靠猜。</li>
    </ul>
    <div class="note">一句话：<b>代理软件负责翻，本工具负责让靶场和 Edge 正确地用上它，并给出可验证的证据。</b></div>
  </div>

  <div class="card" id="p1">
    <h2><span class="n">1</span>先搞清楚三种模式</h2>
    <div class="grid">
      <div class="mode">
        <div class="t"><span class="dot" style="background:#5BD08B"></span>跟随系统</div>
        <p class="muted">读取 Windows「设置 → 网络 → 代理」里的配置并复用。</p>
        <p>适合：你习惯手动在系统里设代理，工具跟着用。</p>
        <p class="muted">系统代理没开时，本工具打开国外靶场会自动兜底切到「自定义代理」。</p>
      </div>
      <div class="mode">
        <div class="t"><span class="dot" style="background:#4C7DFF"></span>自定义代理（推荐）</div>
        <p class="muted">只把靶场流量送到你填的本地端口，<b>不动系统设置</b>，Edge 其它标签页不受影响。</p>
        <p>适合：日常打靶、只想要靶场走代理。</p>
      </div>
      <div class="mode">
        <div class="t"><span class="dot" style="background:#E0A33E"></span>直连</div>
        <p class="muted">不走任何代理，用本机网络。</p>
        <p>适合：国内靶场、内网环境、代理出问题时快速回退。</p>
      </div>
    </div>
    <div class="note warn">「自定义」和「直连」都<b>不会</b>改 Windows 代理；只有点「应用到系统代理」才会改，而且改完能一键还原。</div>
  </div>

  <div class="card" id="p2">
    <h2><span class="n">2</span>五步跑通（以 v2rayN 为例）</h2>
    <ol>
      <li><b>先把代理软件跑起来</b>：打开 v2rayN，选中一个可用节点并让它生效（托盘图标变亮 / 延迟测试通过）。</li>
      <li><b>确认端口</b>：v2rayN 默认 SOCKS 是 <code>10808</code>，HTTP 是 <code>10809</code>；Clash 混合端口通常是 <code>7890</code>。
        不确定就点面板上的 <b>自动检测本机代理</b>，它会扫常见端口并把结果列在下面，点一条即可填入。</li>
      <li><b>手动配置</b>：使用方式选 <b>自定义代理</b> → 协议选 <code>socks5</code> → 地址填 <code>127.0.0.1:10808</code> → 点 <b>保存配置</b>。</li>
      <li><b>开始验证</b>：等 3～10 秒，看「直连出口 IP」和「代理出口 IP」是不是两个不同地址。</li>
      <li><b>去靶场页</b>：给目标靶场把代理策略选成 <b>自定义代理</b>，之后一键打开就走这条链路。</li>
    </ol>
    <pre><span class="c"># 想先确认端口到底通不通，PowerShell 里敲：</span>
netstat -ano | findstr :10808
<span class="c"># 有输出 = 端口在监听；没输出 = 代理软件没起 / 端口不是这个</span></pre>
  </div>

  <div class="card" id="p3">
    <h2><span class="n">3</span>看懂验证结果</h2>
    <table>
      <tr><th style="width:34%">界面表现</th><th>含义 / 下一步</th></tr>
      <tr>
        <td><span class="tag ok">✔ 代理生效：出口 A → B</span></td>
        <td>两个 IP 不同，海外目标返回 200。<b>这条链路可以直接用</b>。</td>
      </tr>
      <tr>
        <td><span class="tag bad">✘ 上游代理不可用：连国内站点都没通</span></td>
        <td>端口没在监听（软件没开 / 端口填错），或节点已失效。先修代理软件，别改工具。</td>
      </tr>
      <tr>
        <td><span class="tag bad">✘ 海外站点不可达（代理链路是通的…）</span></td>
        <td>代理软件在跑，但出口没翻出去：节点挂了 / 规则把这个域名走了直连。</td>
      </tr>
      <tr>
        <td><span class="tag warn">⚠ 海外可达，但出口 IP 没变</span></td>
        <td>代理规则里该域名命中「直连」，去代理软件把规则改成代理。</td>
      </tr>
      <tr>
        <td><span class="tag warn">⚠ 查不到出口 IP</span></td>
        <td>站点回了，但 IP 探测接口被挡。可以换一个已知能通的目标再验一次。</td>
      </tr>
    </table>
    <div class="note">默认海外目标用 <code>https://tryhackme.com/</code>，因为它在国内通常直连打不开；国内目标用百度做对照，方便判断“代理是不是把国内流量也一起代理了”。</div>
  </div>

  <div class="card" id="p4">
    <h2><span class="n">4</span>让 Edge / 整个系统走代理</h2>
    <p>Edge 只认系统代理，且只认 <b>HTTP 型</b>。所以顺序是固定的：</p>
    <div class="flow">
      <div class="step">填好 SOCKS5 上游</div><div class="arrow">→</div>
      <div class="step">启动本地桥（15800）</div><div class="arrow">→</div>
      <div class="step">应用到系统代理</div><div class="arrow">→</div>
      <div class="step">Edge 正常访问</div><div class="arrow">→</div>
      <div class="step">关闭系统代理</div>
    </div>
    <ol>
      <li><b>启动本地桥</b>：日志出现「本地 HTTP 桥已启动 127.0.0.1:15800 → socks5 …」。</li>
      <li><b>应用到系统代理</b>：按你勾选的「写入协议」往注册表写 ProxyServer —— 勾 HTTP 写 <code>http=</code>，勾 HTTPS 写 <code>https=</code>，勾 FTP 写 <code>ftp=</code>，勾 SOCKS 写 <code>socks=</code>（直指上游，只有 Edge/Chrome 认）。
        绕过列表强制包含 <code>127.0.0.1 / localhost / ::1 / 0.0.0.0</code>（本机服务永不被代理）。</li>
      <li>此时打开 Edge，<b>不用手动去 Windows 设置里填</b>。</li>
      <li>用完点 <b>关闭系统代理</b>；想回到你原来的设置点 <b>恢复上次</b>；想把痕迹清掉点 <b>一键清空</b>。</li>
    </ol>
    <div class="note bad">正常关窗口退出时，程序会<b>自动</b>把系统代理还原（有备份就还原成原样，没备份就关闭），并停掉本地桥、关掉指南网页服务，不会留下没人监听的 15800。</div>
    <p class="muted">手动在系统里设也一样：设置 → 网络和 Internet → 代理 → 手动设置代理，地址填 <code>127.0.0.1</code>，端口填工具里显示的端口（桥端口 15800 / 或代理软件自己的 HTTP 端口如 10809）。</p>
  </div>

  <div class="card" id="p5">
    <h2><span class="n">5</span>靶场和代理怎么联动</h2>
    <ul>
      <li>每个靶场单独记一份策略（跟随系统 / 直连 / 自定义），存在 <code>config.json</code> 里，关掉软件也不丢。</li>
      <li><b>国外靶场</b>（按内置分类判断）第一次打开时，如果没有保存过策略，默认走「自定义代理」。</li>
      <li>策略是「跟随系统」但系统代理没开、而你又填了自定义地址 → 打开时自动切成自定义并回写下拉框，不会让你对着一个死链发呆。</li>
      <li>策略是自定义且协议是 SOCKS5 → 打开前自动把本地桥拉起来，拿到端口再写系统代理。</li>
      <li>Web 靶场：调默认浏览器（Edge）打开；SSH 靶场：生成连接命令并复制到剪贴板，终端里粘贴执行。</li>
    </ul>
  </div>

  <div class="card" id="p6">
    <h2><span class="n">6</span>报错对照表</h2>
    <table>
      <tr><th style="width:36%">现象</th><th>原因 / 处理</th></tr>
      <tr><td><code>[proxy_port] 代理端口 127.0.0.1:10808 没有监听</code></td>
          <td>代理软件没启动，或端口不是 10808。看 v2rayN 的 SOCKS 端口设置，或点「自动检测本机代理」。</td></tr>
      <tr><td><code>WinError 10061 目标计算机积极拒绝</code></td><td>同上：没人监听该端口。先把代理软件起来。</td></tr>
      <tr><td><code>Missing dependencies for SOCKS support</code></td><td>虚拟环境缺 PySocks：<code>.venv\Scripts\pip install pysocks</code>。</td></tr>
      <tr><td><code>REALITY only supports RAW, XHTTP and gRPC</code></td><td>v2rayN 内核版本与节点协议不匹配。在内核设置里换 xray 版本，或换节点。</td></tr>
      <tr><td><code>SOCKS … Max retries exceeded / EOF</code></td><td>节点本身失效（握手被服务端关闭）。换节点，与本工具无关。</td></tr>
      <tr><td><code>ERR_PROXY_CONNECTION_FAILED</code>（Edge）</td><td>系统代理指向的端口没人监听。启动本地桥，或点「关闭系统代理」。</td></tr>
      <tr><td>HTTPS 站点证书告警</td><td>Burp 抓包需导入 Burp 根证书；或勾「忽略证书校验」只做连通性验证。</td></tr>
      <tr><td>验证一直是「不可达」但代理软件显示正常</td><td>多半是规则把目标域名走了直连，去代理软件里把该域名/规则改成代理。</td></tr>
    </table>
  </div>

  <div class="card" id="p7">
    <h2><span class="n">7</span>收尾规矩</h2>
    <ul>
      <li>改系统代理需要管理员权限：程序启动会自提权。</li>
      <li>直接关窗口就行：退出时自动停止本地桥、关闭指南网页、把系统代理恢复原样（有备份还原，无备份关闭）。</li>
      <li>同一时间只允许一个实例：重复双击图标不会开出第二个窗口，只会把已经开着的窗口叫到前台。</li>
      <li>换节点只动代理软件；本工具里一般不用改，除非端口变了。</li>
      <li>「一键清空」会清掉系统代理和本工具保存的自定义策略，慎用。</li>
    </ul>
  </div>
  <div class="card" id="p8">
    <h2><span class="n">8</span>设置页怎么用</h2>
    <ul>
      <li><b>开机自动启动</b>：往 <code>HKCU\Software\Microsoft\Windows\CurrentVersion\Run</code> 写一条
        「LabCollectionTool」；源码模式用 <code>pythonw</code> 启动（不弹黑框），打包成 exe 后直接跑 exe。
        关掉开关就会删掉这条，不留残渣。</li>
      <li><b>启动时最小化</b>：开窗后直接最小化到任务栏，双击托盘/图标恢复。</li>
      <li><b>启动时检查更新</b>：后台拉一次仓库最新提交，只在「日志」里写一行，不弹窗打扰。</li>
      <li><b>验证超时</b>：代理页「开始验证」和靶场探测等多少秒。跨境链路慢就调到 15/20 秒，
        国内直接 3～8 秒足够。</li>
      <li><b>主题</b>：深色 / 浅色 / 跟随系统。浅色会把 <b>代理页、菜单页、侧栏</b> 一起换色，
        保存后点「重启程序」最干净。</li>
      <li><b>界面缩放 / 字号</b>：100～200% 整体倍率，拖滑块即时预览。</li>
      <li><b>配置与数据</b>：配置文件就是程序目录下的 <code>config.json</code>；「导出」存一份备份，
        「导入」会<b>覆盖</b>全部配置（代理策略 / 靶场列表 / 设置项），导入后建议重启。</li>
      <li><b>清理缓存 / 清理日志</b>：只动 <code>cache</code> 和 <code>log</code> 两个目录，不碰配置。</li>
      <li><b>检查更新</b>：这个仓库是私有的，GitHub API 匿名访问会 404，所以优先用本地
        <code>git fetch</code> 比对 <code>origin/master</code>；没装 git 才退回 API。</li>
      <li><b>反馈问题 / 使用指南 / 重启程序</b>：分别打开 GitHub Issues、本页、以及重启自身。</li>
    </ul>
    <div class="note">设置全部写进 <code>config.json</code> 的 <code>settings</code> 子键，
      不会覆盖代理策略和靶场列表 —— 老版本那种「保存一次把代理配置清空」的坑已经修掉。</div>
  </div>

</main>

<footer>靶场工具 · 代理中心使用指南 · 本页由本机 127.0.0.1 提供，离线可用</footer>
</body>
</html>
"""


# ============================================================
#  极简 HTTP 服务
# ============================================================
class _Handler(http.server.BaseHTTPRequestHandler):
    server_version = "RangeToolGuide/1.0"

    def do_GET(self):  # noqa: N802
        if self.path in ("/", "/index.html", "/guide"):
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        else:
            body = b"404 not found"
            self.send_response(404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    def log_message(self, fmt, *args):  # 静音，别往控制台刷
        return


def _port_free(port: int) -> bool:
    with contextlib.closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as s:
        s.settimeout(0.4)
        return s.connect_ex((GUIDE_HOST, port)) != 0


def start_server() -> str:
    """起服务，返回网址；已启动则直接返回现有网址。"""
    global _server, _thread
    with _lock:
        if _server is not None:
            return f"http://{GUIDE_HOST}:{_server.server_address[1]}/"
        last_err: Exception | None = None
        for port in range(GUIDE_PORT, GUIDE_PORT_MAX + 1):
            if not _port_free(port):
                continue
            try:
                srv = http.server.ThreadingHTTPServer((GUIDE_HOST, port), _Handler)
            except OSError as e:
                last_err = e
                continue
            srv.daemon_threads = True
            _server = srv
            _thread = threading.Thread(target=srv.serve_forever, name="guide-web", daemon=True)
            _thread.start()
            return f"http://{GUIDE_HOST}:{port}/"
    if last_err:
        raise last_err
    raise OSError("没有可用端口")


def stop_server() -> None:
    global _server, _thread
    with _lock:
        srv, th = _server, _thread
        _server, _thread = None, None
    if srv is not None:
        try:
            srv.shutdown()
            srv.server_close()
        except Exception:
            pass
    if th is not None and th.is_alive():
        th.join(timeout=1.0)


def open_guide() -> str:
    """起服务并用默认浏览器打开，返回网址；失败返回空字符串。"""
    try:
        url = start_server()
    except Exception:
        return ""
    try:
        webbrowser.open(url)
    except Exception:
        pass
    return url


if __name__ == "__main__":
    u = open_guide()
    print("使用指南已打开：", u or "启动失败")
    if u:
        try:
            input("回车关闭服务…")
        except EOFError:
            pass
    stop_server()
