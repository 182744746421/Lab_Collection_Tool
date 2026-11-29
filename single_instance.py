# -*- coding: utf-8 -*-
"""单实例控制

用途：同一时间只允许一个「靶场工具」在跑。
     第二个进程启动时不再开新窗口，而是通知已在运行的实例把窗口叫到前台，然后自己退出。

实现：Qt 本地套接字（Windows 下就是命名管道），不依赖第三方库。
     服务端收到任何连接 -> 回调 on_activate()（由主窗口负责 show / raise / activateWindow）。
"""

from __future__ import annotations

from typing import Callable, Optional

from PySide6.QtNetwork import QLocalServer, QLocalSocket

DEFAULT_KEY = "RangeTool_SingleInstance_8c21"

MSG_SHOW = b"SHOW\n"


def activate_existing(key: str = DEFAULT_KEY, timeout_ms: int = 400) -> bool:
    """已有实例在跑就把它叫到前台并返回 True；没有实例返回 False。"""
    sock = QLocalSocket()
    sock.connectToServer(key)
    if not sock.waitForConnected(timeout_ms):
        return False
    sock.write(MSG_SHOW)
    sock.flush()
    sock.waitForBytesWritten(timeout_ms)
    sock.disconnectFromServer()
    if sock.state() != QLocalSocket.LocalSocketState.UnconnectedState:
        sock.abort()
    return True


class SingleInstance:
    """服务端：监听本地管道，收到连接就触发回调。"""

    def __init__(self, key: str = DEFAULT_KEY, on_activate: Optional[Callable[[], None]] = None):
        self.key = key
        self.on_activate = on_activate
        self._server: Optional[QLocalServer] = None

    def start(self) -> bool:
        # 上一次崩溃可能留下僵尸管道，先清掉
        QLocalServer.removeServer(self.key)
        srv = QLocalServer()
        # Windows 上只在同一用户范围内可见，避免别的用户/进程误连
        srv.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if not srv.listen(self.key):
            return False
        srv.newConnection.connect(self._on_new_connection)
        self._server = srv
        return True

    def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            self._server = None
            QLocalServer.removeServer(self.key)

    # ---------------- 内部 ----------------
    def _on_new_connection(self) -> None:
        if self._server is None:
            return
        while self._server.hasPendingConnections():
            conn = self._server.nextPendingConnection()
            try:
                conn.waitForReadyRead(200)
                conn.readAll()
                conn.disconnectFromServer()
            except Exception:
                pass
            finally:
                try:
                    conn.deleteLater()
                except Exception:
                    pass
        if self.on_activate:
            try:
                self.on_activate()
            except Exception:
                pass


if __name__ == "__main__":
    import sys
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    if activate_existing():
        print("已存在实例，已通知其显示")
        sys.exit(0)
    si = SingleInstance(on_activate=lambda: print("收到激活请求"))
    print("serve", si.start())
    sys.exit(app.exec())
