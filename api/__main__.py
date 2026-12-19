"""运行 python -m api 启动新版练习，使用独立存档。"""
import os

import uvicorn

from api.app import create_app
from api.preview import mount_preview
from repositories.store import ProgressStore, user_data_dir


def main() -> None:
    port = int(os.environ.get("CET6COACH_PORT", "8765"))
    store = ProgressStore(user_data_dir() / "v3" / "progress.json")
    app = create_app(store)
    mount_preview(app, store)
    uvicorn.run(app, host="127.0.0.1", port=port, proxy_headers=False)


if __name__ == "__main__":
    main()
