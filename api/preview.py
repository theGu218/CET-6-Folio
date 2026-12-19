"""仅由新版启动入口挂载。多窗口共用一轮练习，旧页面不能覆盖新进度。"""
import json
import random
from datetime import date, timedelta
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response

import content
from api.reading import ReadingPractice
from content.word_forms import EXCLUDE, form_index, passages
from repositories.store import ProgressStore, today_str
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
                and all(isinstance(rows, dict) and all(isinstance(v, str) for v in rows.values())
                        for rows in saved["choices"].values()))
    except (KeyError, TypeError, ValueError):
        return False


class Practice:
    def __init__(self, store):
        self.store = store
        self.vocab = VocabularyService(content.vocabulary(), store)
        exams = content.reading()
        self.originals = {
            pid: {"label": e["label"], "section": section, "paragraphs": paragraphs}
            for e in exams for pid, section, paragraphs in passages(e)
        }
        self.library = {
            "words": {item["word"]: item for item in self.vocab.words},
            "forms": form_index(self.vocab.words), "excluded": EXCLUDE,
        }
        self.saved = store.data.get("study_v3", {})
        if not valid_checkpoint(self.saved):
            store.load_error = "新版进度格式有误，原存档已保留。"
            self.saved = {}
        self.reading = ReadingPractice(exams, store, self.saved)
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
            **self.reading.checkpoint(),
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
            "canUndo": self.can_undo, **self.reading.snapshot(),
        }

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
        if action in ("open", "answer", "exam", "pick", "submit", "learn", "report", "retry", "reason"):
            return self.reading.prepare(action, value)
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


def check_restore(candidate):
    trial = Practice(candidate)
    if candidate.load_error:
        raise ValueError(candidate.load_error)
    trial.refresh_day()
    json.dumps(trial.snapshot(), allow_nan=False)
    json.dumps(candidate.data, ensure_ascii=False, allow_nan=False).encode()


def mount_preview(app: FastAPI, store: ProgressStore):
    practice = Practice(store)

    def ensure_available():
        if store.load_error or store.save_failed:
            raise HTTPException(503, "新版进度读写失败。请检查磁盘空间和其他窗口，关闭重复服务后重新启动。")

    def sync():
        ensure_available()
        practice.refresh_day()
        if practice.reading.expired():
            with store.batch():
                practice.reading.submit()
                practice.checkpoint()
            ensure_available()
            practice.revision = uuid4().hex
            return True
        return False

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
            sync()
            return practice.snapshot()

    @app.post("/api/preview")
    def update(request: Request, data: dict):
        nonlocal practice
        if request.headers.get("x-coach") != "study":
            raise HTTPException(403, "请从本地学习页操作。")
        with store.lock:
            if sync() and data.get("action") == "submit":
                return practice.snapshot()
            if data.get("revision") != practice.revision:
                raise HTTPException(409, "进度已更新，请重新加载。")
            value = data.get("value", "")
            if not isinstance(value, str):
                raise HTTPException(400, "参数无效。")
            action = data.get("action")
            if action == "backup":
                return Response(json.dumps(store.data, ensure_ascii=False), media_type="application/json",
                                headers={"Cache-Control": "no-store"})
            if action in ("restoreBackup", "reset"):
                if practice.reading.draft:
                    raise HTTPException(409, "请先交卷，再更改学习记录。")
                try:
                    if action == "restoreBackup":
                        store.restore_payload(value, check_restore)
                    elif value == "RESET":
                        store.reset()
                    else:
                        raise HTTPException(400, "请确认重置操作。")
                except (TypeError, ValueError, KeyError, AttributeError, RecursionError, OverflowError):
                    raise HTTPException(400, "无法读取这份备份，请检查文件内容和版本。") from None
                except OSError:
                    raise HTTPException(503, "无法备份或保存，请检查磁盘空间及其他学习窗口。") from None
                practice = Practice(store)
                sync()
                return practice.snapshot()
            perform = practice.prepare(action, value)
            with store.batch():
                perform()
                practice.checkpoint()
            ensure_available()
            if action != "minute":
                practice.revision = uuid4().hex
            return practice.snapshot()
