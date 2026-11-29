# -*- coding: utf-8 -*-
"""全局日志总线：任意页面调用 log() 即可写进代理页日志面板"""
from PySide6.QtCore import QObject, Signal


class _LogBus(QObject):
    sig_log = Signal(str, str)  # level, text


_bus = _LogBus()


def log(text: str, level: str = "info") -> None:
    """level: info / ok / warn / error"""
    _bus.sig_log.emit(level, str(text))


def bus() -> _LogBus:
    return _bus
