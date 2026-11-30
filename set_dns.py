import subprocess
import re

IFACE = "WLAN"
backup_is_dhcp = False
backup_dns_list = []

def run_cmd(cmd):
    ret = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding="gbk", errors="ignore")
    print(f"\n[CMD] {cmd}")
    print(f"stdout:\n{ret.stdout}")
    if ret.stderr.strip():
        print(f"stderr:\n{ret.stderr}")
    return ret.returncode, ret.stdout, ret.stderr

def backup_dns():
    global backup_is_dhcp, backup_dns_list
    code, out, err = run_cmd(f'netsh interface ipv4 show dns "{IFACE}"')
    if "通过DHCP获取" in out:
        backup_is_dhcp = True
        backup_dns_list = []
    else:
        backup_is_dhcp = False
        # 一次性提取全部IPv4，解决同行多IP丢失问题
        backup_dns_list = re.findall(r"\d+\.\d+\.\d+\.\d+", out)
    print(f"【备份完成】DHCP自动={backup_is_dhcp}, DNS列表={backup_dns_list}")

def set_dns_default():
    print("\n===== 设置为系统默认DHCP自动DNS =====")
    run_cmd(f'netsh interface ipv4 set dnsservers name="{IFACE}" source=dhcp')
    run_cmd(f'netsh interface ipv6 set dnsservers name="{IFACE}" source=dhcp')
    run_cmd(f'ipconfig /release "{IFACE}"')
    run_cmd(f'ipconfig /renew "{IFACE}"')
    run_cmd("ipconfig /flushdns")
    run_cmd("ipconfig /registerdns")
    print("✅ 已切换为系统默认DNS")

def restore_backup_dns():
    print("\n===== 恢复备份DNS =====")
    if backup_is_dhcp:
        run_cmd(f'netsh interface ipv4 set dnsservers name="{IFACE}" source=dhcp')
        run_cmd(f'netsh interface ipv6 set dnsservers name="{IFACE}" source=dhcp')
        run_cmd(f'ipconfig /release "{IFACE}"')
        run_cmd(f'ipconfig /renew "{IFACE}"')
    else:
        if backup_dns_list:
            # 主DNS
            run_cmd(f'netsh interface ipv4 set dnsservers name="{IFACE}" static {backup_dns_list[0]}')
            # 依次添加备用DNS
            for idx, dns in enumerate(backup_dns_list[1:], start=2):
                run_cmd(f'netsh interface ipv4 add dnsserver name="{IFACE}" addr={dns} index={idx}')
    run_cmd("ipconfig /flushdns")
    run_cmd("ipconfig /registerdns")
    print("✅ 备份DNS恢复完成")

def main():
    print("=== 步骤1：备份当前DNS ===")
    backup_dns()
    print("\n=== 步骤2：切换到系统默认DNS ===")
    set_dns_default()
    print("\n==============================================")
    print("⚠ 按回车，执行【步骤3：恢复备份DNS】")
    print("==============================================")
    input()
    restore_backup_dns()

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        import traceback
        print(f"\n异常：{e}")
        traceback.print_exc()
        try:
            restore_backup_dns()
        except:
            print("恢复DNS失败，请手动恢复")
    finally:
        input("\n按回车键关闭窗口")

