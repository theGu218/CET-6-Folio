"""开发模式运行：python -m api 启动本地 FastAPI 服务。"""
import os

import uvicorn

from api.app import create_app
from repositories.store import ProgressStore, user_data_dir


def main() -> None:
    port = int(os.environ.get("CET6FOLIO_PORT") or os.environ.get("CET6COACH_PORT") or "8765")
    store = ProgressStore(user_data_dir() / "v3" / "progress.json")
    app = create_app(store)
    uvicorn.run(app, host="127.0.0.1", port=port, proxy_headers=False)


if __name__ == "__main__":
    main()
