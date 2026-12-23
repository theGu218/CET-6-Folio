"""核心背词与词库检索 REST API 路由。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Response

from api.schemas import (
    SessionStartRequest,
    VocabRateRequest,
    VocabReduceSessionRequest,
    WordReduceRequest,
)
from api.state import AppState, VOCAB_MODES


def build_vocab_router(state: AppState) -> APIRouter:
    router = APIRouter(prefix="/api/vocab", tags=["vocab"])

    @router.get("/session")
    def get_session(response: Response, mode: str | None = Query(default=None)) -> dict:
        response.headers["Cache-Control"] = "no-store"
        with state.store.lock:
            state.ensure_available()
            state.ensure_today()
            if mode and mode != state.vocab_mode:
                if mode not in VOCAB_MODES:
                    raise HTTPException(400, f"不支持的学习模式：{mode}")
                with state.store.batch():
                    state.start_vocab_session(mode)
                    state.save_checkpoint()
                state.ensure_available()
            return state.vocab_session_snapshot()

    @router.post("/session/start")
    def start_session(body: SessionStartRequest) -> dict:
        with state.store.lock:
            state.ensure_available()
            state.ensure_today()
            with state.store.batch():
                state.start_vocab_session(body.mode)
                state.save_checkpoint()
            state.ensure_available()
            return state.vocab_session_snapshot()

    @router.post("/session/rate")
    def rate_word(body: VocabRateRequest) -> dict:
        with state.store.lock:
            state.ensure_available()
            state.ensure_today()
            assert state.session is not None
            current = state.session.current
            if not current:
                raise HTTPException(409, "当前背词队列已完成。")
            if current["word"].lower() != body.word.strip().lower():
                raise HTTPException(409, "当前单词已变更，请刷新队列后继续。")

            before_pending = len(state.session.pending)
            with state.store.batch():
                new_state = state.session.rate(body.rating)
                requeued = len(state.session.pending) == before_pending
                if not requeued:
                    state.session.repeats.pop(current["word"], None)
                state.can_undo = True
                state.save_checkpoint()
            state.ensure_available()
            return {
                "rated": {
                    "word": current["word"],
                    "rating": body.rating,
                    "status": new_state.get("status", "待复习"),
                    "next_review": new_state.get("next_review", ""),
                    "interval": new_state.get("interval", 0),
                    "requeued": requeued,
                },
                "session": state.vocab_session_snapshot(),
            }

    @router.post("/session/reduce")
    def reduce_current(body: VocabReduceSessionRequest) -> dict:
        with state.store.lock:
            state.ensure_available()
            state.ensure_today()
            assert state.session is not None
            current = state.session.current
            if not current:
                raise HTTPException(409, "当前背词队列已完成。")
            if current["word"].lower() != body.word.strip().lower():
                raise HTTPException(409, "当前单词已变更，请刷新后重试。")
            with state.store.batch():
                state.session.reduce()
                state.can_undo = True
                state.save_checkpoint()
            state.ensure_available()
            return state.vocab_session_snapshot()

    @router.post("/session/undo")
    def undo_last() -> dict:
        with state.store.lock:
            state.ensure_available()
            state.ensure_today()
            assert state.session is not None
            if not state.can_undo:
                raise HTTPException(409, "当前没有可撤销的操作。")
            try:
                with state.store.batch():
                    state.session.undo()
                    state.can_undo = False
                    state.save_checkpoint()
            except ValueError as exc:
                raise HTTPException(409, str(exc)) from None
            state.ensure_available()
            return state.vocab_session_snapshot()

    @router.post("/words/{word}/star")
    def toggle_star(word: str) -> dict:
        with state.store.lock:
            state.ensure_available()
            item = state.vocab.item(word)
            if not item:
                raise HTTPException(404, f"词库中未找到单词：{word}")
            starred = state.vocab.toggle_star(item["word"])
            state.ensure_available()
            return {"word": item["word"], "starred": starred}

    @router.post("/words/{word}/reduce")
    def set_word_reduced(word: str, body: WordReduceRequest) -> dict:
        with state.store.lock:
            state.ensure_available()
            state.ensure_today()
            item = state.vocab.item(word)
            if not item:
                raise HTTPException(404, f"词库中未找到单词：{word}")
            canonical = item["word"]
            with state.store.batch():
                state.vocab.set_reduced(canonical, body.reduced)
                state.can_undo = False
                if body.reduced and state.session is not None:
                    before = len(state.session.pending)
                    state.session.pending[:] = [w for w in state.session.pending if w["word"] != canonical]
                    removed = before - len(state.session.pending)
                    if removed:
                        state.session_total = max(len(state.session.pending), state.session_total - removed)
                state.save_checkpoint()
            state.ensure_available()
            word_state = state.vocab.state(canonical)
            return {
                "word": canonical,
                "reduced": word_state["reduced"],
                "status": word_state["status"],
            }

    @router.get("/words")
    def list_words(
        tab: str = Query(default="all"),
        q: str = Query(default=""),
        tier: str = Query(default=""),
        status: str = Query(default=""),
        sort: str = Query(default="abc"),
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=50, ge=1, le=200),
    ) -> dict:
        with state.store.lock:
            state.ensure_available()
            query = q.strip().lower()
            exact_word = state.forms.get(query) if query else None
            starred_set = set(state.store.data.get("starred", []))

            matched = []
            for item in state.vocab.words:
                word = item["word"]
                wstate = state.vocab.state(word)
                if tab == "star" and word not in starred_set:
                    continue
                if tab == "wrong" and (not wstate.get("needs_review") or wstate.get("reduced")):
                    continue
                if tab == "reduced" and not wstate.get("reduced"):
                    continue
                if tier and item.get("tier") != tier:
                    continue
                if status and wstate.get("status", "未学") != status:
                    continue
                if query:
                    if not (
                        word == exact_word
                        or query in word.lower()
                        or query in (item.get("meaning") or "").lower()
                    ):
                        continue
                matched.append((item, wstate))

            if sort == "freq":
                matched.sort(key=lambda pair: (-pair[0].get("exam_freq", 0), pair[0]["word"].lower()))
            elif sort == "wrong":
                matched.sort(key=lambda pair: (-pair[1].get("wrong_count", 0), pair[0]["word"].lower()))
            else:
                matched.sort(key=lambda pair: pair[0]["word"].lower())

            if exact_word:
                matched.sort(key=lambda pair: 0 if pair[0]["word"] == exact_word else 1)

            total = len(matched)
            start = (page - 1) * page_size
            sliced = matched[start:start + page_size]
            return {
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": [state.serialize_word(item) for item, _ in sliced],
            }

    @router.get("/words/{word}")
    def get_word_detail(word: str) -> dict:
        with state.store.lock:
            state.ensure_available()
            item = state.vocab.item(word)
            if not item:
                raise HTTPException(404, f"词库中未找到单词：{word}")
            return state.serialize_word(item)

    @router.get("/lookup")
    def lookup_word(q: str = Query(default=""), passage_id: str = Query(default="")) -> dict:
        with state.store.lock:
            state.ensure_available()
            return state.lookup_word(q, passage_id)

    @router.get("/core-forms")
    def core_forms() -> dict:
        """返回所有未掌握且未斩的核心词对应词形，供阅读正文按需高亮。"""
        with state.store.lock:
            state.ensure_available()
            active_words = {
                w["word"] for w in state.vocab.words
                if not state.vocab.state(w["word"]).get("reduced")
                and state.vocab.state(w["word"]).get("status") != "已掌握"
            }
            forms = [form for form, canonical in state.forms.items() if canonical in active_words]
            return {"count": len(forms), "forms": forms}

    return router
