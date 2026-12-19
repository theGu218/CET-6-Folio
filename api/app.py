"""本地服务入口。由启动方传入存档，测试和预览可独立运行。"""
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

import content
from api.reading import completed_papers
from repositories.store import ProgressStore, SCHEMA, resource_path, today_str
from services.reading_service import ReadingService
from services.vocabulary_service import VocabularyService


def create_app(store: ProgressStore, *, frontend_dir: Path | None = None) -> FastAPI:
    app = FastAPI(title="CET-6 Coach", openapi_url=None, docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    dist = frontend_dir if frontend_dir is not None else resource_path("frontend/dist")
    index, assets = dist / "index.html", dist / "assets"
    ready = index.is_file() and assets.is_dir()
    words, papers = content.vocabulary(), content.reading()

    @app.get("/api/health")
    def health():
        info = {"status": "ok", "schema": SCHEMA, "frontend_ready": ready}
        if getattr(app.state, "desktop", False):
            info["desktop"] = True
        return info

    @app.get("/api/dashboard")
    def dashboard(response: Response):
        response.headers["Cache-Control"] = "no-store"
        with store.lock:
            if store.load_error:
                raise HTTPException(503, "学习记录无法读取，原文件已保留。")
            vocab = VocabularyService(words + store.data["imported_words"], store)
            exams = papers + [e for e in store.data["imported_exams"] if e.get("id")]
            reading = ReadingService(exams, store)
            today = today_str()
            activity = store.data["activity"].get(today, {})
            return {
                "today": {
                    "date": today,
                    "new_words_target": int(store.settings["daily_words"]),
                    "review_limit": int(store.settings["daily_review_limit"]),
                    "questions": activity.get("questions", 0),
                },
                "vocab": vocab.summary(),
                "reading": {
                    "total": len(reading.by_id),
                    "completed": completed_papers(reading),
                },
                "weekly": store.activity_series(7),
            }

    @app.get("/")
    def home():
        if not ready:
            raise HTTPException(503, "请在 frontend 目录运行 npm run build 后重启本地服务。")
        return FileResponse(index, headers={
            "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; object-src 'none'",
        })

    if ready:
        app.mount("/assets", StaticFiles(directory=assets), name="assets")
    return app
