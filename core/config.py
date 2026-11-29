# -*- coding: utf-8 -*-
"""配置读写：config.json 固定放在程序目录（打包成 exe 后也在 exe 旁边）"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


CFG_PATH = app_dir() / "config.json"

DEFAULT_CONFIG = {
    "version": 1,
    "global_custom_proxy": {
        "mode": "system",          # system / direct / custom
        "proto": "http",           # http / https / socks5
        "addr": "",
        "user": "",
        "pwd": "",
        "bypass": "",
        "target": "https://adworld.xctf.org.cn/",
    },
    "ranges": {},                  # {靶场名: system/direct/custom}
    "sys_proxy_backup": {},        # 改动系统代理前的原始状态
    "range_list": [],
}


def _merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config() -> dict:
    if not CFG_PATH.exists():
        return json.loads(json.dumps(DEFAULT_CONFIG))
    try:
        with open(CFG_PATH, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except Exception:
        return json.loads(json.dumps(DEFAULT_CONFIG))
    return _merge(DEFAULT_CONFIG, raw)


def save_config(data: dict) -> bool:
    try:
        with open(CFG_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False
