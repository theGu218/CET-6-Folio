"""解压实际 Windows ZIP，在独立数据目录验证服务、词库、重启持久化与自检退出。"""
import json
import os
import socket
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "dist/v3/CET6Coach-v3.1.0-windows-x64.zip"


def check(root: Path):
    with zipfile.ZipFile(ARCHIVE) as archive:
        assert not any("progress" in name or name.endswith(".log") for name in archive.namelist())
        archive.extractall(root)
    folder = root / "CET6Coach-portable"
    exe = folder / "CET6Coach.exe"
    assert len(list((folder / "_internal/content/analyses").glob("*.json"))) == 18

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    env = dict(
        os.environ,
        APPDATA=str(root),
        CET6COACH_NO_BROWSER="1",
        CET6COACH_AUTOCLOSE="4",
        CET6COACH_PORT=str(port),
    )
    url = f"http://127.0.0.1:{port}/"
    opener = build_opener(ProxyHandler({}))

    def call(path: str, method: str = "GET", data=None):
        req = Request(
            url + path,
            data=json.dumps(data).encode("utf-8") if data is not None else None,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        with opener.open(req, timeout=5) as response:
            return json.load(response)

    starred_word = ""
    for run in range(2):
        with subprocess.Popen([exe], cwd=root, env=env) as proc:
            try:
                start = time.monotonic()
                while True:
                    try:
                        health = call("api/health")
                        break
                    except OSError:
                        if proc.poll() is not None or time.monotonic() - start > 30:
                            raise
                        time.sleep(0.15)
                assert health["desktop"] and health["frontend_ready"]
                assert b"/assets/" in opener.open(url, timeout=3).read()

                papers = call("api/reading/papers")["papers"]
                assert len(papers) == 18

                words_res = call("api/vocab/words?page=1&page_size=20")
                assert words_res["total"] == 2163

                session = call("api/vocab/session")
                assert session["current_word"] is not None
                if run == 0:
                    starred_word = session["current_word"]["word"]
                    res = call(f"api/vocab/words/{starred_word}/star", method="POST")
                    assert res["starred"] is True
                else:
                    detail = call(f"api/vocab/words/{starred_word}")
                    assert detail["starred"] is True

                assert proc.wait(timeout=12) == 0
            finally:
                if proc.poll() is None:
                    proc.terminate()

    assert (root / "CET6Coach/v3/progress.json").exists()
    print("便携包两次自检退出码为 0，资源、REST API 和重启后的收藏持久化全部通过。")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="六级测试-") as work:
        check(Path(work))
