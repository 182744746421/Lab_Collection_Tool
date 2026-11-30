# import re
# import subprocess
#
# ##import os
#
# backup_map = {}
#
# def run_cmd(cmd):
#     try:
#         ret = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding="utf-8", errors="ignore")
#         print(f"\n[CMD] {cmd}")
#         print(f"stdout:\n{ret.stdout}")
#         if ret.stderr.strip():
#             print(f"stderr:\n{ret.stderr}")
#         return ret.returncode, ret.stdout, ret.stderr
#     except Exception as e:
#         print(f"命令异常: {e}")
#         return -1, "", str(e)
#
# def get_all_adapters():
#     cmd = 'powershell -Command "Get-NetAdapter | Select-Object -ExpandProperty InterfaceAlias"'
#     _, out, _ = run_cmd(cmd)
#     adapters = [x.strip() for x in out.splitlines() if x.strip()]
#     return adapters
#
# def backup_all():
#     adapters = get_all_adapters()
#     backup_map.clear()
#     for name in adapters:
#         print(f"\n----- 备份网卡【{name}】 -----")
#         code, out, _ = run_cmd(f'netsh interface ipv4 show dns "{name}"')
#         if code != 0:
#             print(f"网卡 {name} 备份失败，跳过")
#             continue
#         if "通过DHCP获取" in out:
#             backup_map[name] = (True, [])
#             print(f"{name}：DHCP自动")
#         else:
#             dns_list = re.findall(r"\d+\.\d+\.\d+\.\d+", out)
#             backup_map[name] = (False, dns_list)
#             print(f"{name}：DNS={dns_list}")
#     print("\n✅ 所有网卡DNS备份完成")
#
# def set_dhcp_all():
#     adapters = get_all_adapters()
#     for name in adapters:
#         print(f"\n----- 网卡【{name}】切换DHCP -----")
#         c1,_,_ = run_cmd(f'netsh interface ipv4 set dnsservers name="{name}" source=dhcp')
#         c2,_,_ = run_cmd(f'netsh interface ipv6 set dnsservers name="{name}" source=dhcp')
#         if c1 !=0 or c2 !=0:
#             print(f"网卡 {name} 设置DHCP失败，跳过")
#             continue
#         run_cmd(f'ipconfig /release "{name}"')
#         run_cmd(f'ipconfig /renew "{name}"')
#     run_cmd("ipconfig /flushdns")
#     run_cmd("ipconfig /registerdns")
#     print("\n✅ 全部网卡已切DHCP")
#
# def restore_all():
#     if not backup_map:
#         print("⚠️ 无备份记录，跳过恢复")
#         return
#     for name, (is_dhcp, dns_list) in backup_map.items():
#         print(f"\n----- 恢复网卡【{name}】 -----")
#         if is_dhcp:
#             c1,_,_ = run_cmd(f'netsh interface ipv4 set dnsservers name="{name}" source=dhcp')
#             c2,_,_ = run_cmd(f'netsh interface ipv6 set dnsservers name="{name}" source=dhcp')
#             if c1 !=0 or c2 !=0:
#                 print(f"{name} 恢复DHCP失败，跳过")
#                 continue
#             run_cmd(f'ipconfig /release "{name}"')
#             run_cmd(f'ipconfig /renew "{name}"')
#         else:
#             if not dns_list:
#                 print(f"{name} 无DNS数据，跳过")
#                 continue
#             c1,_,_ = run_cmd(f'netsh interface ipv4 set dnsservers name="{name}" static {dns_list[0]}')
#             if c1 !=0:
#                 print(f"{name} 设置主DNS失败，跳过")
#                 continue
#             for idx, dns in enumerate(dns_list[1:], start=2):
#                 run_cmd(f'netsh interface ipv4 add dnsservers name="{name}" address={dns} index={idx}')
#     run_cmd("ipconfig /flushdns")
#     run_cmd("ipconfig /registerdns")
#     print("\n✅ 全部网卡DNS恢复完成")
#
# def main():
#     print("==== 自动DNS切换工具 ====")
#     backup_all()
#     set_dhcp_all()
#     input("\n按回车恢复备份DNS并退出...")
#     restore_all()
#     print("\n程序结束")
#     ##os._exit(0)
# if __name__ == "__main__":
#     try:
#         main()
#     except Exception as e:
#         import traceback
#         print(f"\n异常：{e}")
#         traceback.print_exc()



# import re
# import subprocess
#
# ##import os
#
# backup_map = {}
#
# def run_cmd(cmd):
#     try:
#         ret = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding="utf-8", errors="ignore")
#         print(f"\n[CMD] {cmd}")
#         print(f"stdout:\n{ret.stdout}")
#         if ret.stderr.strip():
#             print(f"stderr:\n{ret.stderr}")
#         return ret.returncode, ret.stdout, ret.stderr
#     except Exception as e:
#         print(f"命令异常: {e}")
#         return -1, "", str(e)
#
# def get_all_adapters():
#     cmd = 'powershell -Command "Get-NetAdapter | Select-Object -ExpandProperty InterfaceAlias"'
#     _, out, _ = run_cmd(cmd)
#     adapters = [x.strip() for x in out.splitlines() if x.strip()]
#     return adapters
#
# def backup_all():
#     adapters = get_all_adapters()
#     backup_map.clear()
#     for name in adapters:
#         print(f"\n----- 备份网卡【{name}】 -----")
#         code, out, _ = run_cmd(f'netsh interface ipv4 show dns "{name}"')
#         if code != 0:
#             print(f"网卡 {name} 备份失败，跳过")
#             continue
#         if "通过DHCP获取" in out:
#             backup_map[name] = (True, [])
#             print(f"{name}：DHCP自动")
#         else:
#             dns_list = re.findall(r"\d+\.\d+\.\d+\.\d+", out)
#             backup_map[name] = (False, dns_list)
#             print(f"{name}：DNS={dns_list}")
#     print("\n✅ 所有网卡DNS备份完成")
#
# def set_dhcp_all():
#     adapters = get_all_adapters()
#     for name in adapters:
#         print(f"\n----- 网卡【{name}】切换DHCP -----")
#         c1,_,_ = run_cmd(f'netsh interface ipv4 set dnsservers name="{name}" source=dhcp')
#         c2,_,_ = run_cmd(f'netsh interface ipv6 set dnsservers name="{name}" source=dhcp')
#         if c1 !=0 or c2 !=0:
#             print(f"网卡 {name} 设置DHCP失败，跳过")
#             continue
#         run_cmd(f'ipconfig /release "{name}"')
#         run_cmd(f'ipconfig /renew "{name}"')
#     run_cmd("ipconfig /flushdns")
#     run_cmd("ipconfig /registerdns")
#     print("\n✅ 全部网卡已切DHCP")
#
# def restore_all():
#     if not backup_map:
#         print("⚠️ 无备份记录，跳过恢复")
#         return
#     for name, (is_dhcp, dns_list) in backup_map.items():
#         print(f"\n----- 恢复网卡【{name}】 -----")
#         if is_dhcp:
#             c1,_,_ = run_cmd(f'netsh interface ipv4 set dnsservers name="{name}" source=dhcp')
#             c2,_,_ = run_cmd(f'netsh interface ipv6 set dnsservers name="{name}" source=dhcp')
#             if c1 !=0 or c2 !=0:
#                 print(f"{name} 恢复DHCP失败，跳过")
#                 continue
#             run_cmd(f'ipconfig /release "{name}"')
#             run_cmd(f'ipconfig /renew "{name}"')
#         else:
#             if not dns_list:
#                 print(f"{name} 无DNS数据，跳过")
#                 continue
#             c1,_,_ = run_cmd(f'netsh interface ipv4 set dnsservers name="{name}" static {dns_list[0]}')
#             if c1 !=0:
#                 print(f"{name} 设置主DNS失败，跳过")
#                 continue
#             for idx, dns in enumerate(dns_list[1:], start=2):
#                 run_cmd(f'netsh interface ipv4 add dnsservers name="{name}" address={dns} index={idx}')
#     run_cmd("ipconfig /flushdns")
#     run_cmd("ipconfig /registerdns")
#     print("\n✅ 全部网卡DNS恢复完成")
#
# def main():
#     print("==== 自动DNS切换工具 ====")
#     backup_all()
#     set_dhcp_all()
#     input("\n按回车恢复备份DNS并退出...")
#     restore_all()
#     print("\n程序结束")
#     ##os._exit(0)
# if __name__ == "__main__":
#     try:
#         main()
#     except Exception as e:
#         import traceback
#         print(f"\n异常：{e}")
#         traceback.print_exc()



import re
import subprocess
import sys
import time
import psutil

backup_map = {}

def run_cmd(cmd):
    try:
        ret = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding="utf-8", errors="ignore")
        print(f"\n[CMD] {cmd}")
        print(f"stdout:\n{ret.stdout}")
        if ret.stderr.strip():
            print(f"stderr:\n{ret.stderr}")
        return ret.returncode, ret.stdout, ret.stderr
    except Exception as e:
        print(f"命令异常: {e}")
        return -1, "", str(e)

def get_all_adapters():
    cmd = 'powershell -Command "Get-NetAdapter | Select-Object -ExpandProperty InterfaceAlias"'
    _, out, _ = run_cmd(cmd)
    adapters = [x.strip() for x in out.splitlines() if x.strip()]
    return adapters

def backup_all():
    adapters = get_all_adapters()
    backup_map.clear()
    for name in adapters:
        print(f"\n----- 备份网卡【{name}】 -----")
        code, out, _ = run_cmd(f'netsh interface ipv4 show dns "{name}"')
        if code != 0:
            print(f"网卡 {name} 备份失败，跳过")
            continue
        if "通过DHCP获取" in out:
            backup_map[name] = (True, [])
            print(f"{name}：DHCP自动")
        else:
            dns_list = re.findall(r"\d+\.\d+\.\d+\.\d+", out)
            backup_map[name] = (False, dns_list)
            print(f"{name}：DNS={dns_list}")
    print("\n✅ 所有网卡DNS备份完成")

def set_dhcp_all():
    adapters = get_all_adapters()
    for name in adapters:
        print(f"\n----- 网卡【{name}】切换DHCP -----")
        c1,_,_ = run_cmd(f'netsh interface ipv4 set dnsservers name="{name}" source=dhcp')
        c2,_,_ = run_cmd(f'netsh interface ipv6 set dnsservers name="{name}" source=dhcp')
        if c1 !=0 or c2 !=0:
            print(f"网卡 {name} 设置DHCP失败，跳过")
            continue
        run_cmd(f'ipconfig /release "{name}"')
        run_cmd(f'ipconfig /renew "{name}"')
    run_cmd("ipconfig /flushdns")
    run_cmd("ipconfig /registerdns")
    print("\n✅ 全部网卡已切DHCP")

def restore_all():
    if not backup_map:
        print("⚠️ 无备份记录，跳过恢复")
        return
    for name, (is_dhcp, dns_list) in backup_map.items():
        print(f"\n----- 恢复网卡【{name}】 -----")
        if is_dhcp:
            c1,_,_ = run_cmd(f'netsh interface ipv4 set dnsservers name="{name}" source=dhcp')
            c2,_,_ = run_cmd(f'netsh interface ipv6 set dnsservers name="{name}" source=dhcp')
            if c1 !=0 or c2 !=0:
                print(f"{name} 恢复DHCP失败，跳过")
                continue
            run_cmd(f'ipconfig /release "{name}"')
            run_cmd(f'ipconfig /renew "{name}"')
        else:
            if not dns_list:
                print(f"{name} 无DNS数据，跳过")
                continue
            c1,_,_ = run_cmd(f'netsh interface ipv4 set dnsservers name="{name}" static {dns_list[0]}')
            if c1 !=0:
                print(f"{name} 设置主DNS失败，跳过")
                continue
            for idx, dns in enumerate(dns_list[1:], start=2):
                run_cmd(f'netsh interface ipv4 add dnsservers name="{name}" address={dns} index={idx}')
    run_cmd("ipconfig /flushdns")
    run_cmd("ipconfig /registerdns")
    print("\n✅ 全部网卡DNS恢复完成")

def check_target_page_exist(target_url):
    for proc in psutil.process_iter(["name", "cmdline"]):
        if proc.info["name"] and proc.info["name"].lower() == "msedge.exe":
            cmd = proc.info["cmdline"]
            if cmd and any(target_url in arg for arg in cmd):
                return True
    return False

def main():
    print("==== 自动DNS切换工具 ====")
    backup_all()
    set_dhcp_all()
    target_url = "https://portswigger.net/web-security"
    edge_path = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    subprocess.Popen([edge_path, "--new-window", target_url])
    print("\n⏳ 等待页面加载（延时8秒）...")
    time.sleep(30)
    print("\n🔍 开始监控目标页面，关闭页面后自动恢复DNS...")
    while check_target_page_exist(target_url):
        time.sleep(1)
    print("\n⚠️ 目标页面已关闭，开始恢复DNS备份")
    restore_all()
    print("\n程序结束")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        import traceback
        print(f"\n异常：{e}")
        traceback.print_exc()
