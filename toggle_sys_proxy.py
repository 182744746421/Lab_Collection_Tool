import requests

proxies = {
    "http": "http://127.0.0.1:8080",
    "https": "http://127.0.0.1:8080"
}
url = "https://adworld.xctf.org.cn/"
try:
    resp = requests.get(url, proxies=proxies, timeout=10)
    print(f"状态码: {resp.status_code}, 连通成功，可以访问平台")
except requests.exceptions.ProxyError:
    print("❌ 代理连接失败，检查Burp是否开启监听")
except Exception as e:
    print("连通失败：", e)
