"""仅监听本机，随最后一个学习窗口退出。"""
import asyncio
import os
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn
from fastapi import Request
from fastapi.responses import StreamingResponse

from api.app import create_app
from repositories.store import ProgressStore, resource_path, user_data_dir


class Windows:
    def __init__(self):
        self.count = 0
        self.closed = None
        self.lock = threading.Lock()

    def opened(self):
        with self.lock:
            self.count += 1
            self.closed = None

    def disconnected(self, now):
        with self.lock:
            self.count -= 1
            if self.count == 0:
                self.closed = now

    def expired(self, now):
        with self.lock:
            return self.closed is not None and now - self.closed >= 10

    def never_connected(self):
        with self.lock:
            return not self.count and self.closed is None


def open_window(url):
    for binary in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe"):
        for name in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
            root = os.getenv(name)
            if root and (path := Path(root) / binary).is_file():
                try:
                    subprocess.Popen([str(path), "--app=" + url, "--window-size=1280,840"])
                    return
                except OSError:
                    continue
    if not webbrowser.open(url):
        raise RuntimeError("无法打开浏览器，请检查系统默认浏览器设置。")


def _env(name: str, default: str = "") -> str:
    return os.getenv(f"CET6FOLIO_{name}") or os.getenv(f"CET6COACH_{name}") or default


def main():
    if not resource_path("frontend/dist/index.html").is_file():
        raise RuntimeError("未找到前端资源。请完整解压便携包，开发时请先构建前端。")
    store = ProgressStore(user_data_dir() / "v3" / "progress.json")
    app = create_app(store)
    clients = Windows()
    app.state.desktop = True

    @app.get("/api/window")
    async def window(request: Request):
        # 用连接本身记录窗口存活，兼容后台标签页限速及浏览器未发送关闭事件的情况。
        async def events():
            clients.opened()
            try:
                while not server.should_exit and not await request.is_disconnected():
                    yield ": live\n\n"
                    await asyncio.sleep(1)
            finally:
                clients.disconnected(time.monotonic())

        return StreamingResponse(events(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-store"})

    port = int(_env("PORT", "0"))
    auto = float(_env("AUTOCLOSE", "0"))
    launch = _env("NO_BROWSER") != "1"
    config = uvicorn.Config(app, log_config=None, access_log=False, loop="asyncio",
                            http="h11", ws="none", proxy_headers=False, timeout_graceful_shutdown=5)
    server = uvicorn.Server(config)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", port))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}/"
        worker = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        try:
            start = time.monotonic()
            while not server.started:
                if not worker.is_alive() or time.monotonic() - start > 15:
                    raise RuntimeError("本地学习服务启动失败。请检查端口或重新解压。")
                time.sleep(0.05)
            if launch:
                open_window(url)
            start = time.monotonic()
            while worker.is_alive():
                now = time.monotonic()
                if (auto > 0 and now - start >= auto) or clients.expired(now):
                    break
                if launch and clients.never_connected() and now - start > 90:
                    raise RuntimeError("浏览器未连接本地学习服务，请尝试重新打开。")
                time.sleep(0.25)
        finally:
            server.should_exit = True
            worker.join(8)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        if sys.platform == "win32" and _env("NO_BROWSER") != "1":
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, str(exc), "CET-6 Folio 启动失败", 16)
        raise
