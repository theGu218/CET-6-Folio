"""FastAPI 应用工厂：统一挂载分模块 REST API 与 Vue 3 前端静态产物。"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from api.routes.reading import build_reading_router
from api.routes.settings import build_settings_router
from api.routes.system import build_system_router
from api.routes.vocab import build_vocab_router
from api.state import AppState
from repositories.store import ProgressStore, resource_path


def create_app(store: ProgressStore, *, frontend_dir: Path | None = None) -> FastAPI:
    app = FastAPI(title="CET-6 Folio", openapi_url=None, docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    dist = frontend_dir if frontend_dir is not None else resource_path("frontend/dist")
    index = dist / "index.html"
    assets = dist / "assets"
    ready = index.is_file() and assets.is_dir()

    state = AppState(store)
    app.state.coach = state
    app.state.frontend_ready = ready

    app.include_router(build_system_router(state))
    app.include_router(build_vocab_router(state))
    app.include_router(build_reading_router(state))
    app.include_router(build_settings_router(state))

    @app.get("/")
    def home():
        if not ready:
            raise HTTPException(503, "未找到前端构建产物，请在 frontend 目录运行 npm run build。")
        return FileResponse(
            index,
            headers={
                "Cache-Control": "no-store",
                "Content-Security-Policy": (
                    "default-src 'self'; "
                    "style-src 'self' 'unsafe-inline'; "
                    "img-src 'self' data:; "
                    "frame-ancestors 'none'; object-src 'none'"
                ),
            },
        )

    if ready:
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    return app
