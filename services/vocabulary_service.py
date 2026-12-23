"""自评和选择题共用复习进度。相同学习日只推进一次，例句不影响掌握。"""
from __future__ import annotations

import random
import re
from copy import deepcopy
from datetime import date, timedelta
from uuid import uuid4

MODES = ("en_zh", "zh_en", "context")
MODE_NAMES = {"en_zh": "英译汉", "zh_en": "汉译英", "context": "语境选择"}
MODE_STAGE = {"en_zh": 1, "zh_en": 2, "context": 3}
INTERVALS = (1, 2, 4, 7, 15, 30)
TIER_ORDER = ("高频核心", "基础回顾", "六级拓展")


def schedule(state: dict, rating: str, today: date) -> None:
    """更新一个词的复习安排。只在第一次跨日认出时延长间隔。"""
    day = today.isoformat()
    days = state["correct_days"]
    reps = state["reps"]
    interval = state["interval"]
    ease = state["ease"]
    if rating == "forget":
        state.update(status="学习中", reps=0, interval=1, needs_review=True,
                     ease=max(1.3, round(ease - 0.25, 2)), next_review=day)
        state["lapses"] += 1
        return
    tomorrow = (today + timedelta(days=1)).isoformat()
    if rating == "fuzzy":
        state.update(status="学习中", interval=max(1, round(interval * 0.6)),
                     ease=max(1.3, round(ease - 0.15, 2)), next_review=tomorrow)
        return

    state["needs_review"] = False
    if state["last_seen"] == day or day in days:
        if state.get("last_rating") in ("forget", "fuzzy") or state["next_review"] <= day:
            state.update(status="待复习", next_review=tomorrow)
        return
    days.append(day)
    reps += 1
    interval = INTERVALS[reps - 1] if reps <= 3 else min(60, round(interval * ease))
    state.update(reps=reps, interval=interval, ease=min(3.0, round(ease + 0.08, 2)),
                 next_review=(today + timedelta(days=interval)).isoformat())
    state["successful_reviews"] += 1
    mastered = len(days) >= 3 and reps >= 4 and interval >= 15
    state["status"] = "已掌握" if mastered else "待复习"
    if mastered:
        state["stage"] = 4


class _Undo:
    """保存上一次变更涉及的单词及计数，其他模块的数据不回滚。"""

    def __init__(self, data: dict, word: str, day: str | None):
        self.token = uuid4().hex
        self.data = data
        self.word = word
        self.day = day
        self.state = deepcopy(data["words"].get(word))
        self.history = deepcopy(data["word_history"].get(word))
        self.activity = deepcopy(data["activity"].get(day))

    def restore(self):
        for table, value in (("words", self.state), ("word_history", self.history)):
            if value is None:
                self.data[table].pop(self.word, None)
            else:
                self.data[table][self.word] = value
        if self.day is None:
            return
        bucket = self.data["activity"][self.day]
        for key in ("words", "new_words", "reviews"):
            if self.activity is not None and key not in self.activity:
                bucket.pop(key, None)
            else:
                bucket[key] = (self.activity or {}).get(key, 0)
        if self.activity is None and not any(bucket.values()):
            del self.data["activity"][self.day]


class VocabularyService:
    def __init__(self, words: list[dict], store):
        self.by_word = {}
        for item in words:
            self.by_word.setdefault(item["word"].lower(), item)
        self.words = list(self.by_word.values())
        self.store = store
        self._undo: _Undo | None = None

    # ---------------- 状态 ----------------
    def state(self, word: str) -> dict:
        return self.store.word_state(word)

    def item(self, word: str) -> dict | None:
        return self.by_word.get(word.lower())

    def next_mode(self, word: str) -> str:
        state = self.state(word)
        item = self.item(word)
        stage = state.get("stage", 0)
        if item is None:
            return "en_zh"
        if stage >= 2 and item.get("example"):
            return "context"
        if stage >= 1:
            return "zh_en"
        return "en_zh"

    # ---------------- 三个队列 ----------------
    def due_words(self, today: str | None = None, rng: random.Random | None = None) -> list[dict]:
        """到期旧词：到期日早的先复习；**同一天到期**的组内随机，避免按字母序出题。"""
        today = today or date.today().isoformat()
        rng = rng or random
        due = []
        for item in self.words:
            state = self.state(item["word"])
            if not state.get("seen"):
                continue
            if state.get("reduced"):
                continue
            if (state.get("next_review") or today) <= today:
                due.append(item)
        due.sort(key=lambda x: self.state(x["word"]).get("next_review", ""))
        buckets: dict[str, list[dict]] = {}
        for item in due:
            day = self.state(item["word"]).get("next_review", "")
            buckets.setdefault(day, []).append(item)
        result: list[dict] = []
        for day in sorted(buckets):
            group = buckets[day]
            rng.shuffle(group)
            result.extend(group)
        return result

    def new_words(self, limit: int = 20, rng: random.Random | None = None) -> list[dict]:
        """先按词库分层，层内默认随机，也可按真题出现次数优先。"""
        if limit <= 0:
            return []
        rng = rng or random
        result: list[dict] = []
        for tier in TIER_ORDER:
            pool = []
            for item in self.words:
                if item.get("tier") != tier:
                    continue
                state = self.state(item["word"])
                if state.get("seen") or state.get("reduced"):
                    continue
                pool.append(item)
            rng.shuffle(pool)
            if self.store.settings.get("new_word_order") == "exam_freq":
                pool.sort(key=lambda item: item.get("exam_freq", 0), reverse=True)
            for item in pool:
                result.append(item)
                if len(result) >= limit:
                    return result
        return result

    def wrong_words(self) -> list[dict]:
        """待强化错词：**最近答错**的排前面，其次按累计答错次数。"""
        items = [item for item in self.words if self.state(item["word"]).get("needs_review")
                 and not self.state(item["word"])["reduced"]]

        def sort_key(item: dict) -> tuple[str, int]:
            state = self.state(item["word"])
            return (state.get("last_wrong") or "", state.get("wrong_count", 0))

        return sorted(items, key=sort_key, reverse=True)

    def starred_words(self) -> list[dict]:
        return [item for item in self.words if self.store.is_starred(item["word"])]

    def daily_queue(self) -> list[dict]:
        return self.queue("daily")

    def queue(self, mode: str = "daily", rng: random.Random | None = None) -> list[dict]:
        """按日扣减已学的不同词数。当天已评过的错词再练不另占额度。"""
        if mode == "wrong":
            return self.wrong_words()
        if mode == "star":
            return [item for item in self.starred_words() if not self.state(item["word"])["reduced"]]
        if mode not in ("daily", "review", "new"):
            raise ValueError("未知的学习队列")
        today = date.today().isoformat()
        activity = self.store.data["activity"].get(today, {})
        settings = self.store.settings
        result = []
        if mode != "new":
            remaining = int(settings.get("daily_review_limit", 60)) - activity.get("reviews", 0)
            due = self.due_words(today, rng)
            # 稳定排序，强化词在前，各组仍按到期日排序、同日随机。
            due.sort(key=lambda item: not self.state(item["word"])["needs_review"])
            for item in due:
                if self.state(item["word"])["last_seen"] != today:
                    if remaining <= 0:
                        continue
                    remaining -= 1
                result.append(item)
        if mode != "review":
            remaining = int(settings.get("daily_words", 20)) - activity.get("new_words", 0)
            result.extend(self.new_words(remaining, rng))
        return result

    def start_session(self, mode: str = "daily", rng: random.Random | None = None) -> ReviewSession:
        return ReviewSession(self, self.queue(mode, rng), rng or random)

    # ---------------- 出题 ----------------
    def make_question(self, item: dict, mode: str | None = None, rng: random.Random | None = None) -> dict:
        rng = rng or random
        word = item["word"]
        mode = mode or self.next_mode(word)
        if mode == "context" and not item.get("example"):
            mode = "zh_en"
        if mode == "en_zh":
            prompt = word
            sub = f"{item.get('phonetic', '')}　{item.get('pos', '')}"
            correct = item.get("short_meaning") or item["meaning"]
            pool = [w for w in self._same_pos(word) if (w.get("short_meaning") or w.get("meaning")) != correct]
            distractors = self._pick(pool, "short_meaning", correct, rng)
            options = [correct] + distractors
        elif mode == "zh_en":
            prompt = (item.get("short_meaning") or item.get("meaning") or "").strip()
            if self._leaks_answer(prompt, word):
                # 释义里混进了目标单词（脏数据）会让题干直接等于答案，降级成英译汉
                return self.make_question(item, "en_zh", rng)
            sub = f"{item.get('pos', '')} · 选择对应的英文单词"
            correct = word
            distractors = self._pick(self._same_pos(word), "word", correct, rng)
            options = [correct] + distractors
        else:
            example = item.get("example") or ""
            blank = self._blank_out(example, word)
            if blank == example:
                mode = "zh_en"
                return self.make_question(item, "zh_en", rng)
            prompt = blank
            sub = "根据句意，选择最合适的单词填空"
            correct = word
            pool = [w for w in self._same_pos(word) if w.get("example")]
            if len(pool) < 3:
                pool = self._same_pos(word)
            distractors = self._pick(pool, "word", correct, rng)
            options = [correct] + distractors
        rng.shuffle(options)
        return {
            "word": word, "mode": mode, "mode_name": MODE_NAMES[mode],
            "prompt": prompt, "sub": sub, "options": options,
            "answer": options.index(correct), "correct": correct,
            "example": item.get("example", ""), "example_zh": item.get("example_zh", ""),
            "meaning": item["meaning"], "pos": item.get("pos", ""),
            "phonetic": item.get("phonetic", ""),
        }

    @staticmethod
    def _leaks_answer(prompt: str, word: str) -> bool:
        """题干里是否已经出现了目标单词（汉译英题不应该出现）。"""
        if not prompt:
            return True
        pattern = r"(?<![a-z])" + re.escape(word.lower()) + r"(?![a-z])"
        return re.search(pattern, prompt.lower()) is not None

    def _same_pos(self, word: str) -> list[dict]:
        base = self.item(word) or {}
        pos = set((base.get("pos") or "").replace("，", " ").split())
        pool = []
        for other in self.words:
            if other["word"].lower() == word.lower():
                continue
            other_pos = set((other.get("pos") or "").replace("，", " ").split())
            if not pos or not other_pos or pos & other_pos:
                pool.append(other)
        return pool

    @staticmethod
    def _blank_out(example: str, word: str) -> str:
        pattern = re.compile(r"\b" + re.escape(word) + r"\w*\b", re.I)
        return pattern.sub("______", example, count=1)

    def _pick(self, pool: list[dict], key: str, correct: str, rng: random.Random,
              count: int = 3) -> list[str]:
        """挑干扰项：同词性优先、长度接近正确答案，避免一眼能排除的选项。"""
        def value_of(item: dict) -> str:
            return (item.get(key) or item.get("meaning") or "").strip()

        correct = (correct or "").strip()
        candidates: list[str] = []
        seen = {correct}
        for item in pool:
            value = value_of(item)
            if not value or value in seen:
                continue
            if len(value) < 2 or len(value) > 26:      # 太短/太长都不适合做选项
                continue
            if correct and (value in correct or correct in value):
                continue                                  # 包含关系容易变成送分题
            seen.add(value)
            candidates.append(value)

        rng.shuffle(candidates)
        correct_len = len(correct)
        near = [value for value in candidates if abs(len(value) - correct_len) <= 8]
        far = [value for value in candidates if value not in near]
        picked = (near + far)[:count]

        if len(picked) < count:  # 同词性词太少时，从全词库补
            for item in self.words:
                value = value_of(item)
                if value and value not in picked and value != correct:
                    picked.append(value)
                if len(picked) >= count:
                    break
        return picked

    # ---------------- 记录答题 ----------------
    def rate(self, word: str, rating: str, on_date: str | None = None) -> dict:
        """回忆自评。保留独立的选择题统计。"""
        return self._record(word, rating, on_date, "recall", "")

    def record(self, word: str, mode: str, correct: bool, chosen: str,
               on_date: str | None = None) -> dict:
        if mode not in MODE_STAGE:
            raise ValueError("未知的选择题模式")
        return self._record(word, "know" if correct else "forget", on_date, mode, chosen)

    def _record(self, word, rating, on_date, mode, chosen):
        with self.store.lock:
            item = self.item(word)
            if not item or rating not in ("know", "fuzzy", "forget"):
                raise ValueError("未知的单词或评定")
            word = item["word"]
            today = date.fromisoformat(on_date) if on_date else date.today()
            day = today.isoformat()
            # 旧存档的默认值含列表、字典，写入前必须隔离各词的历史。
            state = deepcopy(self.state(word))
            if state["reduced"]:
                raise ValueError("已斩的单词请先恢复学习")
            self._undo = _Undo(self.store.data, word, day)
            first = not state["seen"]
            first_today = state["last_seen"] != day
            schedule(state, rating, today)
            state["seen"] += 1
            state["last_seen"] = day
            state["last_rating"] = rating
            state["last_result"] = rating == "know"
            if mode != "recall":
                stats = state["mode_stats"].setdefault(mode, {"correct": 0, "wrong": 0})
                stats["correct" if rating == "know" else "wrong"] += 1
                if rating == "know":
                    state["stage"] = max(state["stage"], MODE_STAGE[mode])
                if mode == "context":
                    state["context_passed"] = rating == "know"
                    if rating == "forget":
                        state["stage"] = max(1, state["stage"] - 1)

            if rating == "know":
                state["correct"] += 1
            elif rating == "forget":
                state["wrong_count"] += 1
                state["last_wrong_answer"] = chosen
                state["last_wrong"] = day
                history = self.store.data["word_history"].setdefault(word, [])
                history.append({"date": day, "mode": mode, "chosen": chosen})
                self.store.data["word_history"][word] = history[-20:]

            self.store.set_word_state(word, state)
            activity = self.store.data["activity"].setdefault(
                day, dict(minutes=0, words=0, questions=0, new_words=0, reviews=0))
            activity["words"] = activity.get("words", 0) + 1
            if first_today:
                field = "new_words" if first else "reviews"
                activity[field] = activity.get(field, 0) + 1
            self.store.save()
            return state

    def set_reduced(self, word: str, reduced: bool = True) -> None:
        with self.store.lock:
            item = self.item(word)
            if not item:
                raise ValueError("未知的单词")
            word = item["word"]
            state = self.state(word)
            if state["reduced"] == reduced:
                return
            self._undo = _Undo(self.store.data, word, None)
            if reduced:
                state["status_before_reduce"] = state["status"]
                state["status"] = "已斩"
            elif state["status"] == "已斩":
                fallback = "待复习" if state["seen"] else "未学"
                state["status"] = state.pop("status_before_reduce", fallback)
            state["reduced"] = reduced
            self.store.set_word_state(word, state)
            self.store.save()

    @property
    def undo_token(self) -> str | None:
        if self._undo and self._undo.data is self.store.data:
            return self._undo.token
        return None

    def undo(self, token: str | None = None) -> None:
        with self.store.lock:
            if not self.undo_token or (token is not None and token != self.undo_token):
                raise ValueError("没有可撤销的操作，或已进行下一次评定")
            self._undo.restore()
            self._undo = None
            self.store.save()

    def toggle_star(self, word: str) -> bool:
        return self.store.toggle_star(word)

    # ---------------- 统计 ----------------
    def summary(self) -> dict:
        today = date.today().isoformat()
        activity = self.store.data["activity"].get(today, {})
        states = [self.state(item["word"]) for item in self.words]
        return {
            "total": len(self.words),
            "mastered": sum(1 for s in states if s.get("status") == "已掌握"),
            "learning": sum(1 for s in states if s.get("status") in ("学习中", "待巩固")),
            "due": len(self.due_words(today)),
            "wrong": sum(1 for s in states if s.get("needs_review") and not s["reduced"]),
            "new_today": activity.get("new_words", 0),
            "reviews_today": activity.get("reviews", 0),
        }


class ReviewSession:
    """本轮待学词。重复次数只影响当前一轮，不改动跨天复习记录。"""

    def __init__(self, service, items, rng):
        self.service = service
        self.pending = items
        self.rng = rng
        self.repeats: dict[str, int] = {}
        self._previous = None

    @property
    def current(self) -> dict | None:
        # 学习过程中也可以从词库列表斩词，跳过这些已排入本轮的词。
        while self.pending and self.service.state(self.pending[0]["word"])["reduced"]:
            self.pending.pop(0)
        return self.pending[0] if self.pending else None

    def _advance(self):
        self._previous = (self.service.undo_token, self.pending.copy(), self.repeats.copy())
        return self.pending.pop(0)

    def undo(self):
        if self._previous is None:
            raise ValueError("本轮没有可撤销的操作")
        token, pending, repeats = self._previous
        self.service.undo(token)
        self.pending, self.repeats = pending, repeats
        self._previous = None

    def reduce(self):
        if not self.current:
            raise ValueError("本轮已结束")
        self.service.set_reduced(self.current["word"])
        self._advance()

    def rate(self, rating: str) -> dict:
        if not self.current:
            raise ValueError("本轮已结束")
        word = self.current["word"]
        result = self.service.rate(word, rating)
        item = self._advance()
        count = self.repeats.get(word, 0)
        if rating != "know" and count < 3:
            gap = self.rng.randint(2, 3) if rating == "forget" else self.rng.randint(5, 8)
            self.pending.insert(gap, item)
            self.repeats[word] = count + 1
        return result
