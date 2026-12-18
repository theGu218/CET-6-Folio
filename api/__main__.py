"""运行 python -m api 启动只读联调服务。桌面程序仍通过 main.py 启动。"""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn

from api.app import create_app
from repositories.store import ProgressStore


def main() -> None:
    port = int(os.environ.get("CET6COACH_PORT", "8765"))
    with TemporaryDirectory(prefix="cet6-preview-") as tmp:
        store = ProgressStore(Path(tmp) / "progress.json")
        uvicorn.run(create_app(store), host="127.0.0.1", port=port, proxy_headers=False)


if __name__ == "__main__":
    main()
