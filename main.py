# -*- coding: utf-8 -*-
"""程序入口：PyCharm 里直接运行 main.py 即可

真正的主窗口在 测试框架.py（侧边栏 + 菜单页 / 代理页 / 设置页）。
这里只做一层转发，避免两个入口各维护一份代码。
"""
from __future__ import annotations

import importlib


def main() -> None:
    app_mod = importlib.import_module("测试框架")
    app_mod.run()


if __name__ == "__main__":
    main()
