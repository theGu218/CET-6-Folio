"""仅由新版启动入口挂载。多窗口共用一轮练习，旧页面不能覆盖新进度。"""
import random
from datetime import date, timedelta
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response

import content
from content.word_forms import EXCLUDE, form_index, passages
from repositories.store import ProgressStore, today_str
from services.reading_service import ReadingService
from services.vocabulary_service import ReviewSession, VocabularyService


MODES = ("daily", "review", "new", "wrong", "star")


def valid_checkpoint(saved):
    if not isinstance(saved, dict):
        return False
    if not saved:
        return True
    try:
        date.fromisoformat(saved["day"])
        return (saved["mode"] in MODES and isinstance(saved["pending"], list)
                and all(isinstance(w, str) for w in saved["pending"])
                and type(saved["total"]) is int and saved["total"] >= len(saved["pending"])
                and isinstance(saved["detail"], str) and isinstance(saved["selected"], str)
                and isinstance(saved["repeats"], dict)
                and all(type(n) is int and 0 <= n <= 3 for n in saved["repeats"].values())
                and isinstance(saved["choices"], dict)
                and all(isinstance(rows, dict) and all(v in ("A", "B", "C", "D") for v in rows.values())
                        for rows in saved["choices"].values()))
    except (KeyError, TypeError, ValueError):
        return False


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
        self.originals = {
            pid: {"label": e["label"], "section": section, "paragraphs": paragraphs}
            for e in self.reading.exams for pid, section, paragraphs in passages(e)
        }
        self.library = {
            "words": {item["word"]: item for item in self.vocab.words},
            "forms": form_index(self.vocab.words), "excluded": EXCLUDE,
        }
        self.saved = store.data.get("study_v3", {})
        if not valid_checkpoint(self.saved):
            store.load_error = "新版进度格式有误，原存档已保留。"
            self.saved = {}
        self.selected = self.saved.get("selected", "")
        if self.selected not in self.passages:
            self.selected = next(iter(self.passages))
        self.choices = self.saved.get("choices", {})
        self.day = None

    def start(self, mode, *, new_day=False):
        # “模糊”的跨日复习从明天开始，今天还需保留本轮未完成的重复练习。
        repeats = {} if new_day else self.session.repeats.copy()
        self.session = self.vocab.start_session(mode)
        self.session.repeats = repeats
        if mode == "daily":
            queued = {item["word"] for item in self.session.pending}
            for word in repeats:
                state = self.vocab.state(word)
                if (word not in queued and not state["reduced"] and state["last_rating"] == "fuzzy"
                        and self.vocab.item(word)):
                    self.session.pending.append(self.vocab.item(word))
        self.mode = mode
        self.total = len(self.session.pending)
        self.detail = None
        self.can_undo = False

    def refresh_day(self):
        if self.day == today_str():
            return
        self.day = today_str()
        self.revision = uuid4().hex
        if self.saved.get("day") != self.day:
            self.start("daily", new_day=True)
            return
        # 只保存词名，词条内容始终从当前词库读取。
        pending = [self.vocab.item(w) for w in self.saved["pending"]]
        self.session = ReviewSession(self.vocab, [w for w in pending if w], random)
        self.session.repeats = self.saved["repeats"].copy()
        self.mode = self.saved["mode"]
        self.total = self.saved["total"]
        self.detail = self.vocab.item(self.saved["detail"])
        self.can_undo = False

    def checkpoint(self):
        self.saved = {
            "day": self.day, "mode": self.mode, "total": self.total,
            "pending": [w["word"] for w in self.session.pending],
            "repeats": self.session.repeats.copy(),
            "detail": self.detail["word"] if self.detail else "",
            "selected": self.selected, "choices": self.choices,
        }
        self.store.data["study_v3"] = self.saved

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
        answers = self.choices.get(self.selected, {})
        grades = self.reading.grade_careful(exam["id"], self.selected, answers)
        fields = ("status", "needs_review", "reduced", "next_review", "wrong_count", "seen")
        states = {w: {key: row.get(key) for key in fields}
                  for w, row in self.store.data["words"].items()}
        return {
            "coreLeft": sum(w["tier"] == "高频核心" and not states.get(w["word"], {}).get("seen")
                            and not states.get(w["word"], {}).get("reduced") for w in self.vocab.words),
            "mode": self.mode, "states": states, "bookmarks": self.store.data["starred"].copy(),
            "examDate": self.store.settings.get("exam_date", ""),
            "revision": self.revision, "streak": self.streak(),
            "word": card, "starred": bool(word and self.store.is_starred(word["word"])),
            "done": self.total - len(self.session.pending), "total": self.total,
            "canUndo": self.can_undo, "papers": self.papers, "label": exam["label"],
            "passage": {**passage, "questions": questions},
            "answers": {r["qid"]: r for r in grades if r["qid"] in answers},
        }

    def prepare_answer(self, value):
        exam, passage = self.passages[self.selected]
        number, choice = value[:-1], value[-1:]
        if not choice or choice not in "ABCD" or not any(
                str(q["num"]) == number for q in passage["questions"]):
            raise HTTPException(400, "题号或选项无效。")
        if number in self.choices.get(self.selected, {}):
            raise HTTPException(409, "此题已作答，请刷新查看解析。")
        results = self.reading.grade_careful(exam["id"], self.selected, {number: choice})
        result = next(r for r in results if r["qid"] == number)
        def record():
            self.store.record_answer(result["key"], result["prompt"], result["answer"], choice,
                                     result["correct"], "仔细阅读", exam_id=exam["id"], qid=number)
            self.choices.setdefault(self.selected, {})[number] = choice
        return record

    def prepare_plan(self, value):
        try:
            exam, new, review = value.split("|")
            if exam and date.fromisoformat(exam).isoformat() != exam:
                raise ValueError
            new, review = int(new), int(review)
            if not 1 <= new <= 200 or not 1 <= review <= 500:
                raise ValueError
        except ValueError:
            raise HTTPException(400, "请检查考试日期与每日词量。") from None

        def plan():
            changed = (new, review) != (self.store.settings["daily_words"],
                                         self.store.settings["daily_review_limit"])
            self.store.update_settings(exam_date=exam, daily_words=new, daily_review_limit=review)
            if changed:
                self.start("daily")
        return plan

    def set_reduced(self, word, reduced):
        self.vocab.set_reduced(word, reduced)
        self.can_undo = False
        if self.detail and self.detail["word"] == word:
            self.detail = None
        if reduced:
            pending = self.session.pending
            size = len(pending)
            pending[:] = [w for w in pending if w["word"] != word]
            self.total -= size - len(pending)

    def prepare(self, action, value):
        # 在开启批量保存前校验，拒绝无效请求时要保留原有的撤销令牌。
        current = self.session.current
        if action == "minute":
            return lambda: self.store.touch("minutes")
        if action == "plan":
            return self.prepare_plan(value)
        if action == "mode" and value in MODES:
            return lambda: self.start(value)
        if action in ("bookmark", "markReduced", "restore") and value in self.library["words"]:
            if action == "bookmark":
                return lambda: self.vocab.toggle_star(value)
            return lambda: self.set_reduced(value, action == "markReduced")
        if action == "open" and value in self.passages:
            return lambda: setattr(self, "selected", value)
        if action == "answer":
            return self.prepare_answer(value)
        if action == "star" and (self.detail or current):
            return lambda: self.vocab.toggle_star((self.detail or current)["word"])
        if action == "undo" and self.can_undo:
            return self.undo
        if action == "next" and self.detail:
            return lambda: setattr(self, "detail", None)
        if current and not self.detail and action in ("know", "fuzzy", "forget", "reduce"):
            return lambda: self.rate(action)
        raise HTTPException(400, "当前不能进行这项操作。")

    def undo(self):
        self.session.undo()
        self.detail = None
        self.can_undo = False

    def rate(self, action):
        if action == "reduce":
            self.session.reduce()
        else:
            self.detail = self.session.current
            self.session.rate(action)
            if self.detail not in self.session.pending:
                self.session.repeats.pop(self.detail["word"], None)
        self.can_undo = True


def mount_preview(app: FastAPI, store: ProgressStore):
    practice = Practice(store)

    def ensure_available():
        if store.load_error or store.save_failed:
            raise HTTPException(503, "新版进度读写失败。请检查磁盘空间和其他窗口，关闭重复服务后重新启动。")

    @app.get("/api/preview/library")
    def library():
        return practice.library

    @app.get("/api/preview/original")
    def original(passage: str):
        if passage not in practice.originals:
            raise HTTPException(404, "没有找到对应真题。")
        return practice.originals[passage]

    @app.get("/api/preview")
    def resume(response: Response):
        response.headers["Cache-Control"] = "no-store"
        with store.lock:
            ensure_available()
            practice.refresh_day()
            return practice.snapshot()

    @app.post("/api/preview")
    def update(request: Request, data: dict):
        if request.headers.get("x-coach") != "study":
            raise HTTPException(403, "请从本地学习页操作。")
        with store.lock:
            ensure_available()
            practice.refresh_day()
            if data.get("revision") != practice.revision:
                raise HTTPException(409, "进度已更新，请重新加载。")
            value = data.get("value", "")
            if not isinstance(value, str):
                raise HTTPException(400, "参数无效。")
            action = data.get("action")
            perform = practice.prepare(action, value)
            with store.batch():
                perform()
                practice.checkpoint()
            ensure_available()
            if action != "minute":
                practice.revision = uuid4().hex
            return practice.snapshot()
