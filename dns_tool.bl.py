# # import re
# # import subprocess
# # import sys
# # import time
# # import websockets
# # import json
# # import asyncio
# #
# # backup_map = {}
# #
# # def run_cmd(cmd):
# #     try:
# #         ret = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding="utf-8", errors="ignore")
# #         print(f"\n[CMD] {cmd}")
# #         print(f"stdout:\n{ret.stdout}")
# #         if ret.stderr.strip():
# #             print(f"stderr:\n{ret.stderr}")
# #         return ret.returncode, ret.stdout, ret.stderr
# #     except Exception as e:
# #         print(f"命令异常: {e}")
# #         return -1, "", str(e)
# #
# # def get_all_adapters():
# #     cmd = 'powershell -Command "Get-NetAdapter | Select-Object -ExpandProperty InterfaceAlias"'
# #     _, out, _ = run_cmd(cmd)
# #     adapters = [x.strip() for x in out.splitlines() if x.strip()]
# #     return adapters
# #
# # def backup_all():
# #     adapters = get_all_adapters()
# #     backup_map.clear()
# #     for name in adapters:
# #         print(f"\n----- 备份网卡【{name}】 -----")
# #         code, out, _ = run_cmd(f'netsh interface ipv4 show dns "{name}"')
# #         if code != 0:
# #             print(f"网卡 {name} 备份失败，跳过")
# #             continue
# #         if "通过DHCP获取" in out:
# #             backup_map[name] = (True, [])
# #             print(f"{name}：DHCP自动")
# #         else:
# #             dns_list = re.findall(r"\d+\.\d+\.\d+\.\d+", out)
# #             backup_map[name] = (False, dns_list)
# #             print(f"{name}：DNS={dns_list}")
# #     print("\n✅ 所有网卡DNS备份完成")
# #
# # def set_dhcp_all():
# #     adapters = get_all_adapters()
# #     for name in adapters:
# #         print(f"\n----- 网卡【{name}】切换DHCP -----")
# #         c1,_,_ = run_cmd(f'netsh interface ipv4 set dnsservers name="{name}" source=dhcp')
# #         c2,_,_ = run_cmd(f'netsh interface ipv6 set dnsservers name="{name}" source=dhcp')
# #         if c1 !=0 or c2 !=0:
# #             print(f"网卡 {name} 设置DHCP失败，跳过")
# #             continue
# #         run_cmd(f'ipconfig /release "{name}"')
# #         run_cmd(f'ipconfig /renew "{name}"')
# #     run_cmd("ipconfig /flushdns")
# #     run_cmd("ipconfig /registerdns")
# #     print("\n✅ 全部网卡已切DHCP")
# #
# # def restore_all():
# #     if not backup_map:
# #         print("⚠️ 无备份记录，跳过恢复")
# #         return
# #     for name, (is_dhcp, dns_list) in backup_map.items():
# #         print(f"\n----- 恢复网卡【{name}】 -----")
# #         if is_dhcp:
# #             c1,_,_ = run_cmd(f'netsh interface ipv4 set dnsservers name="{name}" source=dhcp')
# #             c2,_,_ = run_cmd(f'netsh interface ipv6 set dnsservers name="{name}" source=dhcp')
# #             if c1 !=0 or c2 !=0:
# #                 print(f"{name} 恢复DHCP失败，跳过")
# #                 continue
# #             run_cmd(f'ipconfig /release "{name}"')
# #             run_cmd(f'ipconfig /renew "{name}"')
# #         else:
# #             if not dns_list:
# #                 print(f"{name} 无DNS数据，跳过")
# #                 continue
# #             c1,_,_ = run_cmd(f'netsh interface ipv4 set dnsservers name="{name}" static {dns_list[0]}')
# #             if c1 !=0:
# #                 print(f"{name} 设置主DNS失败，跳过")
# #                 continue
# #             for idx, dns in enumerate(dns_list[1:], start=2):
# #                 run_cmd(f'netsh interface ipv4 add dnsservers name="{name}" address={dns} index={idx}')
# #     run_cmd("ipconfig /flushdns")
# #     run_cmd("ipconfig /registerdns")
# #     print("\n✅ 全部网卡DNS恢复完成")
# #
# # async def monitor_tab(target_url, debug_port=9222):
# #     ws_url = f"ws://127.0.0.1:{debug_port}/devtools/browser"
# #     async with websockets.connect(ws_url) as websocket:
# #         await websocket.send(json.dumps({"id":1, "method":"Target.getTargets"}))
# #         while True:
# #             resp = json.loads(await websocket.recv())
# #             if "result" in resp and "targetInfos" in resp["result"]:
# #                 targets = resp["result"]["targetInfos"]
# #                 found = any(t["url"] == target_url for t in targets if t["type"] == "page")
# #                 if not found:
# #                     return
# #             await websocket.send(json.dumps({"id":1, "method":"Target.getTargets"}))
# #             await asyncio.sleep(1)
# #
# # def main():
# #     print("==== 自动DNS切换工具 ====")
# #     backup_all()
# #     set_dhcp_all()
# #     target_url = "https://portswigger.net/web-security"
# #     edge_path = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
# #     # 开启调试端口
# #     p = subprocess.Popen([
# #         edge_path,
# #         "--remote-debugging-port=9222",
# #         "--new-window",
# #         target_url
# #     ])
# #     print("\n⏳ 等待页面加载...")
# #     time.sleep(8)
# #     print("\n🔍 CDP精准监控目标标签页，关闭标签自动恢复DNS")
# #     try:
# #         asyncio.run(monitor_tab(target_url, 9222))
# #     except Exception:
# #         pass
# #     print("\n⚠️ 目标标签页关闭，开始恢复DNS备份")
# #     restore_all()
# #     print("\n程序结束")
# #
# # if __name__ == "__main__":
# #     try:
# #         main()
# #     except Exception as e:
# #         import traceback
# #         print(f"\n异常：{e}")
# #         traceback.print_exc()
# import re
# import subprocess
# import sys
# import time
# import websockets
# import json
# import asyncio
#
# backup_map = {}
#
#
# def run_cmd(cmd):
#     try:
#         ret = subprocess.run(
#             cmd,
#             shell=True,
#             capture_output=True,
#             text=True,
#             encoding="utf-8",
#             errors="ignore"
#         )
#         return ret.returncode, ret.stdout, ret.stderr
#     except Exception:
#         return -1, "", ""
#
#
# def get_all_adapters():
#     cmd = 'powershell -Command "Get-NetAdapter | Select-Object -ExpandProperty InterfaceAlias"'
#     _, out, _ = run_cmd(cmd)
#     return [x.strip() for x in out.splitlines() if x.strip()]
#
#
# def backup_all():
#     adapters = get_all_adapters()
#     backup_map.clear()
#     for name in adapters:
#         code, out, _ = run_cmd(f'netsh interface ipv4 show dns "{name}"')
#         if code != 0:
#             continue
#         if "通过DHCP获取" in out:
#             backup_map[name] = (True, [])
#         else:
#             dns_list = re.findall(r"\d+\.\d+\.\d+\.\d+", out)
#             backup_map[name] = (False, dns_list)
#
#
# def set_dhcp_all():
#     adapters = get_all_adapters()
#     for name in adapters:
#         c1, _, _ = run_cmd(f'netsh interface ipv4 set dnsservers name="{name}" source=dhcp')
#         c2, _, _ = run_cmd(f'netsh interface ipv6 set dnsservers name="{name}" source=dhcp')
#         if c1 != 0 or c2 != 0:
#             continue
#         run_cmd(f'ipconfig /release "{name}"')
#         run_cmd(f'ipconfig /renew "{name}"')
#     run_cmd("ipconfig /flushdns")
#     run_cmd("ipconfig /registerdns")
#
#
# def restore_all():
#     if not backup_map:
#         return
#     for name, (is_dhcp, dns_list) in backup_map.items():
#         if is_dhcp:
#             c1, _, _ = run_cmd(f'netsh interface ipv4 set dnsservers name="{name}" source=dhcp')
#             c2, _, _ = run_cmd(f'netsh interface ipv6 set dnsservers name="{name}" source=dhcp')
#             if c1 != 0 or c2 != 0:
#                 continue
#             run_cmd(f'ipconfig /release "{name}"')
#             run_cmd(f'ipconfig /renew "{name}"')
#         else:
#             if not dns_list:
#                 continue
#             c1, _, _ = run_cmd(f'netsh interface ipv4 set dnsservers name="{name}" static {dns_list[0]}')
#             if c1 != 0:
#                 continue
#             for idx, dns in enumerate(dns_list[1:], start=2):
#                 run_cmd(f'netsh interface ipv4 add dnsservers name="{name}" address={dns} index={idx}')
#     run_cmd("ipconfig /flushdns")
#     run_cmd("ipconfig /registerdns")
#
#
# async def monitor_tab(target_url, debug_port=9222):
#     ws_url = f"ws://127.0.0.1:{debug_port}/devtools/browser"
#     async with websockets.connect(ws_url) as websocket:
#         await websocket.send(json.dumps({"id": 1, "method": "Target.getTargets"}))
#         while True:
#             resp = json.loads(await websocket.recv())
#             if "result" in resp and "targetInfos" in resp["result"]:
#                 targets = resp["result"]["targetInfos"]
#                 found = any(
#                     t["url"] == target_url
#                     for t in targets
#                     if t["type"] == "page"
#                 )
#                 if not found:
#                     return
#             await websocket.send(json.dumps({"id": 1, "method": "Target.getTargets"}))
#             await asyncio.sleep(1)
#
#
# def main():
#     backup_all()
#     set_dhcp_all()
#
#     target_url = "https://portswigger.net/web-security"
#     edge_path = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
#
#     subprocess.Popen([
#         edge_path,
#         "--remote-debugging-port=9222",
#         "--new-window",
#         target_url
#     ])
#
#     time.sleep(8)
#
#     try:
#         asyncio.run(monitor_tab(target_url, 9222))
#     except Exception:
#         pass
#
#     restore_all()
#
#
# if __name__ == "__main__":
#     try:
#         main()
#     except Exception:
#         pass
import re
import subprocess
import sys
import time
import websockets
import json
import asyncio

backup_map = {}

def run_cmd(cmd):
    try:
        ret = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore"
        )
        return ret.returncode, ret.stdout, ret.stderr
    except Exception:
        return -1, "", ""

def get_all_adapters():
    cmd = 'powershell -Command "Get-NetAdapter | Select-Object -ExpandProperty InterfaceAlias"'
    _, out, _ = run_cmd(cmd)
    return [x.strip() for x in out.splitlines() if x.strip()]

def backup_all():
    print("STEP_BACKUP")
    adapters = get_all_adapters()
    backup_map.clear()
    for name in adapters:
        code, out, _ = run_cmd(f'netsh interface ipv4 show dns "{name}"')
        if code != 0:
            continue
        if "通过DHCP获取" in out:
            backup_map[name] = (True, [])
        else:
            dns_list = re.findall(r"\d+\.\d+\.\d+\.\d+", out)
            backup_map[name] = (False, dns_list)

def set_dhcp_all():
    print("STEP_DHCP")
    adapters = get_all_adapters()
    for name in adapters:
        c1, _, _ = run_cmd(f'netsh interface ipv4 set dnsservers name="{name}" source=dhcp')
        c2, _, _ = run_cmd(f'netsh interface ipv6 set dnsservers name="{name}" source=dhcp')
        if c1 != 0 or c2 != 0:
            continue
        run_cmd(f'ipconfig /release "{name}"')
        run_cmd(f'ipconfig /renew "{name}"')
    run_cmd("ipconfig /flushdns")
    run_cmd("ipconfig /registerdns")
    print("DONE")

def restore_all():
    if not backup_map:
        return
    for name, (is_dhcp, dns_list) in backup_map.items():
        if is_dhcp:
            c1, _, _ = run_cmd(f'netsh interface ipv4 set dnsservers name="{name}" source=dhcp')
            c2, _, _ = run_cmd(f'netsh interface ipv6 set dnsservers name="{name}" source=dhcp')
            if c1 != 0 or c2 != 0:
                continue
            run_cmd(f'ipconfig /release "{name}"')
            run_cmd(f'ipconfig /renew "{name}"')
        else:
            if not dns_list:
                continue
            c1, _, _ = run_cmd(f'netsh interface ipv4 set dnsservers name="{name}" static {dns_list[0]}')
            if c1 != 0:
                continue
            for idx, dns in enumerate(dns_list[1:], start=2):
                run_cmd(f'netsh interface ipv4 add dnsservers name="{name}" address={dns} index={idx}')
    run_cmd("ipconfig /flushdns")
    run_cmd("ipconfig /registerdns")

async def monitor_tab(target_url, debug_port=9222):
    ws_url = f"ws://127.0.0.1:{debug_port}/devtools/browser"
    async with websockets.connect(ws_url) as websocket:
        await websocket.send(json.dumps({"id": 1, "method": "Target.getTargets"}))
        while True:
            resp = json.loads(await websocket.recv())
            if "result" in resp and "targetInfos" in resp["result"]:
                targets = resp["result"]["targetInfos"]
                found = any(
                    t["url"] == target_url
                    for t in targets
                    if t["type"] == "page"
                )
                if not found:
                    return
            await websocket.send(json.dumps({"id": 1, "method": "Target.getTargets"}))
            await asyncio.sleep(1)

def main():
    backup_all()
    set_dhcp_all()

    target_url = "https://portswigger.net/web-security"
    edge_path = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

    subprocess.Popen([
        edge_path,
        "--remote-debugging-port=9222",
        "--new-window",
        target_url
    ])

    time.sleep(8)

    try:
        asyncio.run(monitor_tab(target_url, 9222))
    except Exception:
        pass

    restore_all()

if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
