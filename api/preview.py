"""仅由临时预览入口挂载。多窗口共用一轮练习，旧页面不能覆盖新进度。"""
from datetime import date, timedelta
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response

import content
from repositories.store import ProgressStore, today_str
from services.reading_service import ReadingService
from services.vocabulary_service import VocabularyService


class Practice:
    def __init__(self, store):
        self.store = store
        self.vocab = VocabularyService(content.vocabulary(), store)
        self.reading = ReadingService(content.reading(), store)
        self.papers = [
            {"label": e["label"], "passages": [
                {"id": p["id"], "title": p["title"]} for p in e["careful"]
            ]} for e in self.reading.exams
        ]
        self.passages = {p["id"]: (e, p) for e in self.reading.exams for p in e["careful"]}
        self.selected = next(iter(self.passages))
        self.answers = {}
        self.day = None

    def refresh_day(self):
        if self.day != today_str():
            self.day = today_str()
            self.session = self.vocab.start_session()
            self.total = len(self.session.pending)
            self.detail = None
            self.can_undo = False
            self.revision = uuid4().hex

    def streak(self):
        # 创建词队列也会产生空的 activity 条目，只有实际学习才算一天。
        active = {key for key, row in self.store.data["activity"].items()
                  if any(row.get(k) for k in ("words", "questions", "minutes"))}
        day = date.today()
        if day.isoformat() not in active:
            day -= timedelta(days=1)
        count = 0
        while day.isoformat() in active:
            count += 1
            day -= timedelta(days=1)
        return count

    def snapshot(self):
        word = self.detail or self.session.current
        card = None
        if word:
            card = {k: word.get(k) for k in ("word", "phonetic", "pos", "exam_freq", "example")}
            card["source"] = next(iter(word["exam_examples"]), None)
            if self.detail:
                card.update(meaning=word["meaning"], notes=word["exam_notes"],
                            next_review=self.vocab.state(word["word"])["next_review"])
        exam, passage = self.passages[self.selected]
        questions = [{k: q[k] for k in ("num", "stem", "options")} for q in passage["questions"]]
        return {
            "revision": self.revision, "streak": self.streak(),
            "word": card, "starred": bool(word and self.store.is_starred(word["word"])),
            "done": self.total - len(self.session.pending), "total": self.total,
            "canUndo": self.can_undo, "papers": self.papers, "label": exam["label"],
            "passage": {**passage, "questions": questions},
            "answers": self.answers.get(self.selected, {}).copy(),
        }

    def answer(self, value):
        exam, passage = self.passages[self.selected]
        number, choice = value[:-1], value[-1:]
        if not choice or choice not in "ABCD" or not any(
                str(q["num"]) == number for q in passage["questions"]):
            raise HTTPException(400, "题号或选项无效。")
        answers = self.answers.setdefault(self.selected, {})
        if number in answers:
            raise HTTPException(409, "此题已作答，请刷新查看解析。")
        results = self.reading.grade_careful(exam["id"], self.selected, {number: choice})
        result = next(r for r in results if r["qid"] == number)
        self.store.record_answer(result["key"], result["prompt"], result["answer"], choice,
                                 result["correct"], "仔细阅读", exam_id=exam["id"], qid=number)
        answers[number] = result

    def apply(self, action, value):
        current = self.session.current
        if action == "open" and value in self.passages:
            self.selected = value
        elif action == "answer":
            self.answer(value)
        elif action == "star" and (self.detail or current):
            self.vocab.toggle_star((self.detail or current)["word"])
        elif action == "undo" and self.can_undo:
            self.session.undo()
            self.detail = None
            self.can_undo = False
        elif action == "next" and self.detail:
            self.detail = None
        elif current and not self.detail and action in ("know", "fuzzy", "forget"):
            self.session.rate(action)
            self.detail = current
            self.can_undo = True
        elif current and not self.detail and action == "reduce":
            self.session.reduce()
            self.can_undo = True
        else:
            raise HTTPException(400, "当前不能进行这项操作。")
        self.revision = uuid4().hex


def mount_preview(app: FastAPI, store: ProgressStore):
    practice = Practice(store)

    @app.get("/api/preview")
    def resume(response: Response):
        response.headers["Cache-Control"] = "no-store"
        with store.lock:
            practice.refresh_day()
            return practice.snapshot()

    @app.post("/api/preview")
    def update(request: Request, data: dict):
        if request.headers.get("x-coach") != "study":
            raise HTTPException(403, "请从本地学习页操作。")
        with store.lock:
            practice.refresh_day()
            if data.get("revision") != practice.revision:
                raise HTTPException(409, "进度已更新，请重新加载。")
            value = data.get("value", "")
            if not isinstance(value, str):
                raise HTTPException(400, "参数无效。")
            if data.get("action") == "minute":
                store.touch("minutes")
                return practice.snapshot()
            practice.apply(data.get("action"), value)
            return practice.snapshot()
