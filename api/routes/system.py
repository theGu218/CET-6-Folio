"""系统健康检查、今日学习概览与学习时长心跳路由。"""
from __future__ import annotations

import math

from fastapi import APIRouter, Request, Response

from api.state import AppState
from repositories.store import SCHEMA, today_str

APP_VERSION = "3.0.0"


def build_system_router(state: AppState) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["system"])

    @router.get("/health")
    def health(request: Request) -> dict:
        info = {
            "status": "ok",
            "version": APP_VERSION,
            "schema": SCHEMA,
            "frontend_ready": bool(getattr(request.app.state, "frontend_ready", False)),
        }
        if getattr(request.app.state, "desktop", False):
            info["desktop"] = True
        return info

    @router.get("/dashboard")
    def dashboard(response: Response) -> dict:
        response.headers["Cache-Control"] = "no-store"
        with state.store.lock:
            state.ensure_available()
            state.ensure_today()
            today = today_str()
            activity = state.store.data["activity"].get(today, {})
            vocab_summary = state.vocab.summary()
            settings = state.store.settings

            days_left = state.days_until_exam()
            core_left = state.core_words_left()
            suggested_daily = math.ceil(core_left / days_left) if (days_left and days_left > 0 and core_left > 0) else None

            papers = state.papers_overview()
            completed_papers = sum(1 for p in papers if p["completed"])

            # 当前/推荐阅读篇目摘要
            recent_pid = state.reading_draft["passage_id"] if state.reading_draft else state.last_passage_id
            recent_passage = None
            if recent_pid in state.units:
                exam, kind, part = state.units[recent_pid]
                sec_info = next(
                    (s for p in papers if p["id"] == exam["id"] for s in p["sections"] if s["id"] == recent_pid),
                    None,
                )
                recent_passage = {
                    "passage_id": recent_pid,
                    "exam_id": exam["id"],
                    "exam_label": exam["label"],
                    "kind": kind,
                    "title": part["title"] if kind == "careful" else sec_info["title"] if sec_info else kind,
                    "done": sec_info["done"] if sec_info else 0,
                    "total": sec_info["total"] if sec_info else 0,
                    "tested": sec_info["tested"] if sec_info else False,
                    "active_exam": state.is_exam_active(recent_pid),
                }

            # 检查是否有可一键迁入的旧版存档
            legacy = state.legacy_progress_path()
            has_progress = bool(state.store.data["words"] or state.store.data["sessions"] or state.reading_choices)

            return {
                "today": {
                    "date": today,
                    "minutes": int(activity.get("minutes", 0)),
                    "words": int(activity.get("words", 0)),
                    "new_words": int(activity.get("new_words", 0)),
                    "reviews": int(activity.get("reviews", 0)),
                    "questions": int(activity.get("questions", 0)),
                    "new_words_target": int(settings.get("daily_words", 20)),
                    "review_limit": int(settings.get("daily_review_limit", 60)),
                },
                "plan": {
                    "exam_date": settings.get("exam_date", ""),
                    "days_left": days_left,
                    "core_left": core_left,
                    "suggested_daily": suggested_daily,
                    "new_word_order": settings.get("new_word_order", "random"),
                    "auto_pronounce": bool(settings.get("auto_pronounce", True)),
                },
                "streak": state.streak(),
                "vocab": {
                    **vocab_summary,
                    "starred": len(state.store.data.get("starred", [])),
                    "reduced": sum(1 for w in state.vocab.words if state.vocab.state(w["word"]).get("reduced")),
                    "session_mode": state.vocab_mode,
                    "session_done": max(0, state.session_total - len(state.session.pending)) if state.session else 0,
                    "session_total": state.session_total,
                    "has_current": bool(state.session and state.session.current),
                },
                "reading": {
                    "total": len(state.reading.by_id),
                    "completed": completed_papers,
                    "mistakes": len(state.reading.wrong_bank()),
                    "active_exam": state.reading_draft,
                    "recent": recent_passage,
                },
                "weekly": state.store.activity_series(7),
                "legacy_available": bool(legacy and not has_progress),
            }

    @router.post("/activity/tick")
    def activity_tick() -> dict:
        """前台活跃学习满 1 分钟时上报一次，轻量记账不返回大对象。"""
        with state.store.lock:
            state.ensure_available()
            state.ensure_today()
            state.store.touch("minutes", 1)
            state.store.save()
            state.ensure_available()
            return {
                "date": today_str(),
                "minutes_today": state.store.minutes_today(),
                "streak": state.streak(),
            }

    return router
