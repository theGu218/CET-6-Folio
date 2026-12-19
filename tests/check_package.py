"""解压实际 Windows ZIP，在独立数据目录验证服务、词库、自检退出与存档。"""
import json
import os
import socket
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path
from urllib.request import Request, ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "dist/v3/CET6Coach-v3.0.0-windows-x64.zip"


def check(root):
    with zipfile.ZipFile(ARCHIVE) as archive:
        assert not any("progress" in name or name.endswith(".log") for name in archive.namelist())
        archive.extractall(root)
    folder = root / "CET6Coach-portable"
    exe = folder / "CET6Coach.exe"
    assert len(list((folder / "_internal/content/analyses").glob("*.json"))) == 18
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = dict(os.environ, APPDATA=str(root), CET6COACH_NO_BROWSER="1",
               CET6COACH_AUTOCLOSE="4", CET6COACH_PORT=str(port))
    url = f"http://127.0.0.1:{port}/"
    opener = build_opener(ProxyHandler({}))

    def get(path, data=None):
        request = Request(url + path, data=json.dumps(data).encode() if data else None,
                          headers={"X-Coach": "study", "Content-Type": "application/json"})
        with opener.open(request, timeout=5) as response:
            return json.load(response)

    for run in range(2):
        with subprocess.Popen([exe], cwd=root, env=env) as proc:
            try:
                start = time.monotonic()
                while True:
                    try:
                        health = get("api/health")
                        break
                    except OSError:
                        if proc.poll() is not None or time.monotonic() - start > 30:
                            raise
                        time.sleep(.15)
                assert health["desktop"] and health["frontend_ready"]
                assert b"/assets/" in opener.open(url, timeout=3).read()
                state = get("api/preview")
                words = get("api/preview/library")["words"]
                assert len(state["papers"]) == 18 and len(words) == 2163
                assert any(w["exam_examples"] for w in words.values())
                if not run:
                    assert get("api/preview", dict(action="star", revision=state["revision"]))["starred"]
                else:
                    assert state["starred"]
                assert proc.wait(timeout=12) == 0
            finally:
                if proc.poll() is None:
                    proc.terminate()
    assert (root / "CET6Coach/v3/progress.json").exists()
    print("便携包两次自检退出码为 0，资源和重启后的收藏记录正确。")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="六级测试-") as work:
        check(Path(work))
