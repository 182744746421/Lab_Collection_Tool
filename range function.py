import webbrowser
import sys
# ============================== 一、国内普通网络可直接访问靶场（8 个）==============================
def open_portswigger():#PortSwigger Web Security Academy
    url = "https://portswigger.net/web-security"
    webbrowser.open(url)
    return 0

def open_xctf():#攻防世界XCTF
    webbrowser.open("https://adworld.xctf.org.cn/")
    return 0

def open_ctfshow():#CTFSHOW
    webbrowser.open("https://ctf.show/")
    return 0

def open_buuctf():#BUUCTF
    webbrowser.open("https://buuoj.cn/")
    return 0

def open_bugku():#Bugku CTF
    webbrowser.open("https://ctf.bugku.com/")
    return 0

def open_ctfhub():#CTFHub
    webbrowser.open("https://www.ctfhub.com/")
    return 0

def open_nssctf():#NSSCTF
    webbrowser.open("https://www.nssctf.cn/")
    return 0

def open_vulnstack():#VulnStack 红日靶场
    webbrowser.open("http://vulnstack.qiyuanxuetang.net/vuln/")
    return 0

def open_xuanyu():#玄域靶场
    webbrowser.open("https://www.shangsec.com/#/")
    return 0

# ============================== 二、国内常规网络无法直连靶场（7 个）==============================
def open_tryhackme():#TryHackMe
    webbrowser.open("https://tryhackme.com/")
    return 0

def open_htb():#Hack The Box
    webbrowser.open("https://www.hackthebox.com/")
    return 0

def open_picoctf():#picoCTF
    webbrowser.open("https://picoctf.org/")
    return 0

def open_overthewire():#OverTheWire
    webbrowser.open("https://overthewire.org/")
    return 0

def open_pentesterlab():#PentesterLab
    webbrowser.open("https://pentesterlab.com/")
    return 0

def open_hacker101():#Hacker101 CTF
    webbrowser.open("https://ctf.hacker101.com/")
    return 0



if __name__ == "__main__":
    ret_code = open_portswigger()
    sys.exit(ret_code)
