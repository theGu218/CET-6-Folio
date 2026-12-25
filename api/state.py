"""应用运行时状态：统一管理词库、真题、背词会话与阅读进度。"""
from __future__ import annotations

import random
from datetime import date, timedelta
from pathlib import Path
from time import time

from fastapi import HTTPException

import content
from content.word_forms import EXCLUDE, form_index, passages as extract_passages
from repositories.store import APP_NAME, LEGACY_APP_NAME, ProgressStore, today_str
from services.reading_service import ERROR_REASONS, KIND_NAMES, ReadingService
from services.vocabulary_service import ReviewSession, VocabularyService

VOCAB_MODES = ("daily", "review", "new", "wrong", "star")

ERROR_ADVICE = {
    "词汇不懂": "在阅读中点击生词加入生词本，结合真题原句按间隔巩固。",
    "句子不懂": "重点精读解析里的长难句拆解：先找主干、划从句，再回原文核对。",
    "定位错误": "先圈题干关键词快速扫读定位段落，再逐句比对，避免凭印象选。",
    "逻辑误判": "复盘时区分“原文直接陈述”与“过度推断”，重点关注转折与让步词。",
    "粗心": "交卷前留 1–2 分钟核对题干对象及否定词（NOT / EXCEPT）。",
}


class AppState:
    """线程安全的业务状态容器，所有读写必须在 store.lock 下执行。"""

    def __init__(self, store: ProgressStore):
        self.store = store
        self.builtin_words = content.vocabulary()
        self.builtin_exams = content.reading()
        self.vocab: VocabularyService
        self.reading: ReadingService
        self.forms: dict[str, str] = {}
        self.originals: dict[str, dict] = {}
        self.units: dict[str, tuple[dict, str, dict]] = {}
        self.by_question_key: dict[str, tuple[str, str]] = {}
        self.papers_meta: list[dict] = []

        # 背词会话状态（持久化到 store.data["study_v3"] 保持向后兼容）
        self.day: str = ""
        self.vocab_mode: str = "daily"
        self.session: ReviewSession | None = None
        self.session_total: int = 0
        self.can_undo: bool = False

        # 阅读状态（学习作答、计时草稿、考试成绩）
        self.reading_choices: dict[str, dict[str, str]] = {}
        self.reading_exams: dict[str, dict] = {}
        self.reading_draft: dict | None = None
        self.last_passage_id: str = ""

        self.reload()

    # ---------------- 加载与同步 ----------------

    def reload(self) -> None:
        """重新合并内置与用户导入内容，重建服务与索引。"""
        imported_words = [
            {
                "id": w.get("id", ""),
                "word": w["word"],
                "phonetic": w.get("phonetic", ""),
                "pos": w.get("pos", ""),
                "meaning": w.get("meaning", ""),
                "short_meaning": w.get("short_meaning", w.get("meaning", "")),
                "tier": w.get("tier", "六级拓展"),
                "example": w.get("example", ""),
                "example_zh": w.get("example_zh", ""),
                "exam_freq": w.get("exam_freq", 0),
                "exam_count": w.get("exam_count", 0),
                "exam_examples": w.get("exam_examples", []),
                "exam_notes": w.get("exam_notes", []),
            }
            for w in self.store.data.get("imported_words", [])
            if isinstance(w, dict) and w.get("word")
        ]
        all_words = list(self.builtin_words) + imported_words
        self.vocab = VocabularyService(all_words, self.store)
        self.forms = form_index(self.vocab.words)

        imported_exams = [
            e for e in self.store.data.get("imported_exams", [])
            if isinstance(e, dict) and e.get("id")
        ]
        all_exams = list(self.builtin_exams) + imported_exams
        self.reading = ReadingService(all_exams, self.store)

        self.originals = {}
        self.units = {}
        self.by_question_key = {}
        self.papers_meta = []

        for exam in sorted(self.reading.exams, key=lambda e: (e.get("year", 0), e.get("month", 0), e.get("set", 0)), reverse=True):
            if not all(k in exam for k in ("cloze", "matching", "careful")):
                continue
            for pid, section_name, paragraphs in extract_passages(exam):
                self.originals[pid] = {
                    "exam_id": exam["id"],
                    "label": exam["label"],
                    "section": section_name,
                    "paragraphs": paragraphs,
                }
            sections = []
            parts = [
                ("cloze", exam["cloze"]),
                ("matching", exam["matching"]),
                *(("careful", p) for p in exam["careful"]),
            ]
            for kind, part in parts:
                pid = part["id"]
                self.units[pid] = (exam, kind, part)
                rows = self.grade_passage(pid, {})
                for row in rows:
                    self.by_question_key[row["key"]] = (pid, row["qid"])
                title = part["title"] if kind == "careful" else KIND_NAMES[kind]
                sections.append({"id": pid, "title": title, "kind": kind, "total": len(rows)})
            self.papers_meta.append({
                "id": exam["id"],
                "year": exam["year"],
                "month": exam.get("month", 0),
                "set": exam.get("set", 0),
                "label": exam["label"],
                "sections": sections,
            })

        # 恢复已有阅读进度（兼容 study_v3 存储键）
        saved = self.store.data.get("study_v3")
        if not isinstance(saved, dict):
            saved = {}
        self.reading_choices = dict(saved.get("choices") or {}) if isinstance(saved.get("choices"), dict) else {}
        self.reading_exams = dict(saved.get("exams") or {}) if isinstance(saved.get("exams"), dict) else {}
        draft = saved.get("draft")
        if isinstance(draft, dict) and draft.get("passage_id") in self.units:
            self.reading_draft = draft
        elif isinstance(draft, dict) and saved.get("selected") in self.units:
            # 兼容旧版 study_v3.draft 没有显式 passage_id 字段的情况
            self.reading_draft = dict(draft, passage_id=saved["selected"])
        else:
            self.reading_draft = None
        selected = saved.get("selected", "")
        if selected in self.units:
            self.last_passage_id = selected
        elif self.papers_meta:
            # 默认指向最近一套的 Passage One，方便快速开始
            first_sections = self.papers_meta[0]["sections"]
            careful = next((s["id"] for s in first_sections if s["kind"] == "careful"), first_sections[0]["id"])
            self.last_passage_id = careful

        # 恢复当日背词会话断点
        self.day = ""
        self.ensure_today()

    def ensure_available(self) -> None:
        if self.store.load_error:
            raise HTTPException(503, "学习记录无法读取，原文件已保留。")
        if self.store.save_failed:
            raise HTTPException(503, "学习记录无法保存，请检查磁盘权限与其他学习窗口。")

    def ensure_today(self) -> None:
        """跨天自动刷新背词队列，并结算已超时的计时考试。"""
        today = today_str()
        if self.day != today:
            self.day = today
            saved = self.store.data.get("study_v3") if isinstance(self.store.data.get("study_v3"), dict) else {}
            if saved.get("day") == today and isinstance(saved.get("pending"), list):
                pending = [self.vocab.item(w) for w in saved["pending"]]
                pending = [w for w in pending if w and not self.vocab.state(w["word"])["reduced"]]
                self.session = ReviewSession(self.vocab, pending, random)
                repeats = saved.get("repeats")
                if isinstance(repeats, dict):
                    self.session.repeats = {k: int(v) for k, v in repeats.items() if isinstance(v, int)}
                self.vocab_mode = saved.get("mode") if saved.get("mode") in VOCAB_MODES else "daily"
                self.session_total = max(int(saved.get("total") or len(pending)), len(pending))
                self.can_undo = False
            else:
                self.start_vocab_session("daily", new_day=True)

        # 检查进行中的计时考试是否已超时
        if self.reading_draft and time() >= self.reading_draft.get("deadline", 0):
            with self.store.batch():
                self.submit_reading_exam(self.reading_draft["passage_id"])
                self.save_checkpoint()

    def save_checkpoint(self) -> None:
        """把当前会话断点与阅读状态写入 study_v3（在 store.batch 或 store.save 中落盘）。"""
        pending_words = [w["word"] for w in self.session.pending] if self.session else []
        repeats = self.session.repeats.copy() if self.session else {}
        self.store.data["study_v3"] = {
            "day": self.day,
            "mode": self.vocab_mode,
            "total": self.session_total,
            "pending": pending_words,
            "repeats": repeats,
            "detail": "",
            "selected": self.last_passage_id,
            "choices": self.reading_choices,
            "exams": self.reading_exams,
            "draft": self.reading_draft,
            "review": False,
        }

    # ---------------- 背词辅助 ----------------

    def start_vocab_session(self, mode: str = "daily", *, new_day: bool = False) -> None:
        if mode not in VOCAB_MODES:
            raise HTTPException(400, f"不支持的学习模式：{mode}")
        old_repeats = {} if (new_day or self.session is None) else self.session.repeats.copy()
        self.session = self.vocab.start_session(mode)
        self.session.repeats = old_repeats
        if mode == "daily":
            queued = {item["word"] for item in self.session.pending}
            for word in old_repeats:
                state = self.vocab.state(word)
                item = self.vocab.item(word)
                if item and word not in queued and not state["reduced"] and state.get("last_rating") == "fuzzy":
                    self.session.pending.append(item)
        self.vocab_mode = mode
        self.session_total = len(self.session.pending)
        self.can_undo = False

    def serialize_word(self, item: dict | None) -> dict | None:
        if not item:
            return None
        word = item["word"]
        state = self.vocab.state(word)
        return {
            "id": item.get("id", ""),
            "word": word,
            "phonetic": item.get("phonetic", ""),
            "pos": item.get("pos", ""),
            "meaning": item.get("meaning", ""),
            "short_meaning": item.get("short_meaning", ""),
            "tier": item.get("tier", ""),
            "example": item.get("example", ""),
            "example_zh": item.get("example_zh", ""),
            "exam_freq": item.get("exam_freq", 0),
            "exam_count": item.get("exam_count", 0),
            "exam_examples": item.get("exam_examples", []),
            "exam_notes": item.get("exam_notes", []),
            "starred": self.store.is_starred(word),
            "state": {
                "status": state.get("status", "未学"),
                "seen": state.get("seen", 0),
                "reps": state.get("reps", 0),
                "interval": state.get("interval", 0),
                "wrong_count": state.get("wrong_count", 0),
                "next_review": state.get("next_review", ""),
                "last_rating": state.get("last_rating"),
                "needs_review": state.get("needs_review", False),
                "reduced": state.get("reduced", False),
            },
        }

    def vocab_session_snapshot(self) -> dict:
        assert self.session is not None
        current = self.session.current
        done = max(0, self.session_total - len(self.session.pending))
        return {
            "mode": self.vocab_mode,
            "done": done,
            "total": self.session_total,
            "remaining": len(self.session.pending),
            "can_undo": self.can_undo,
            "current_word": self.serialize_word(current),
        }

    def lookup_word(self, query: str, passage_id: str = "") -> dict:
        token = query.strip()
        if not token:
            return {"found": False, "query": query}
        if passage_id and EXCLUDE.get(passage_id) == token:
            return {"found": False, "query": token}
        lower = token.lower()
        canonical = self.forms.get(lower)
        if not canonical and self.vocab.item(lower):
            canonical = self.vocab.item(lower)["word"]
        if not canonical:
            return {"found": False, "query": token}
        item = self.vocab.item(canonical)
        if not item:
            return {"found": False, "query": token}
        return {
            "found": True,
            "query": token,
            "word": self.serialize_word(item),
        }

    # ---------------- 阅读辅助 ----------------

    def grade_passage(self, passage_id: str, picks: dict[str, str]) -> list[dict]:
        exam, kind, _ = self.units[passage_id]
        if kind == "cloze":
            return self.reading.grade_cloze(exam["id"], picks)
        if kind == "matching":
            return self.reading.grade_matching(exam["id"], picks)
        return self.reading.grade_careful(exam["id"], passage_id, picks)

    def allowed_choices(self, passage_id: str) -> set[str]:
        _, kind, part = self.units[passage_id]
        if kind == "cloze":
            return {entry["letter"] for entry in part["wordbank"]}
        if kind == "matching":
            return {p["label"] for p in part["paragraphs"]}
        return {"A", "B", "C", "D"}

    def is_exam_active(self, passage_id: str | None = None) -> bool:
        if not self.reading_draft:
            return False
        if passage_id is None:
            return True
        return self.reading_draft.get("passage_id") == passage_id

    def submit_reading_exam(self, passage_id: str) -> dict:
        if not self.reading_draft or self.reading_draft.get("passage_id") != passage_id:
            raise HTTPException(409, "当前篇目没有进行中的计时考试。")
        end = min(int(time()), int(self.reading_draft["deadline"]))
        seconds = max(0, end - int(self.reading_draft["start"]))
        picks = dict(self.reading_draft.get("picks") or {})
        exam, kind, _ = self.units[passage_id]
        results = self.grade_passage(passage_id, picks)
        for result in results:
            self.store.record_answer(
                result["key"], result["prompt"], result["answer"], result["chosen"],
                result["correct"], KIND_NAMES[kind], exam_id=exam["id"], qid=result["qid"],
            )
        score = sum(1 for r in results if r["correct"])
        total = len(results)
        title = f"{exam['label']} {KIND_NAMES[kind]}"
        if kind == "careful":
            title += f" {self.units[passage_id][2]['title']}"
        self.store.add_session(KIND_NAMES[kind], score, total, seconds, title, exam_id=exam["id"], kind=kind)
        self.reading_exams[passage_id] = {
            "picks": picks,
            "seconds": seconds,
            "score": score,
            "total": total,
        }
        self.reading_draft = None
        return {
            "passage_id": passage_id,
            "correct": score,
            "total": total,
            "seconds": seconds,
            "results": {r["qid"]: self._attach_mistake_meta(r) for r in results},
        }

    def _attach_mistake_meta(self, result: dict) -> dict:
        key = result["key"]
        wrong_entry = self.store.data["wrong_questions"].get(key)
        return {
            **result,
            "in_mistakes": bool(wrong_entry),
            "error_reason": self.store.error_tag(key),
        }

    def papers_overview(self) -> list[dict]:
        papers = []
        for meta in self.papers_meta:
            sections = []
            for sec in meta["sections"]:
                pid = sec["id"]
                report = self.reading_exams.get(pid)
                picks = report["picks"] if report else self.reading_choices.get(pid, {})
                done = sec["total"] if report else len(picks)
                correct = sum(1 for r in self.grade_passage(pid, picks) if r["correct"]) if done else 0
                sections.append({
                    **sec,
                    "done": done,
                    "correct": correct,
                    "tested": bool(report),
                    "active_exam": self.is_exam_active(pid),
                })
            total_q = sum(s["total"] for s in sections)
            done_q = sum(s["done"] for s in sections)
            correct_q = sum(s["correct"] for s in sections)
            papers.append({
                **meta,
                "sections": sections,
                "total": total_q,
                "done": done_q,
                "correct": correct_q,
                "completed": total_q > 0 and done_q == total_q,
            })
        return papers

    def completed_papers_count(self) -> int:
        return sum(1 for p in self.papers_overview() if p["completed"])

    # ---------------- 统计与考期辅助 ----------------

    def streak(self) -> int:
        active = {
            day_key for day_key, row in self.store.data["activity"].items()
            if any(row.get(k) for k in ("words", "questions", "minutes"))
        }
        day = date.today()
        if day.isoformat() not in active:
            day -= timedelta(days=1)
        count = 0
        while day.isoformat() in active:
            count += 1
            day -= timedelta(days=1)
            if count > 3650:
                break
        return count

    def core_words_left(self) -> int:
        return sum(
            1 for w in self.vocab.words
            if w.get("tier") == "高频核心"
            and not self.vocab.state(w["word"]).get("seen")
            and not self.vocab.state(w["word"]).get("reduced")
        )

    def days_until_exam(self) -> int | None:
        exam_date = (self.store.settings.get("exam_date") or "").strip()
        if not exam_date:
            return None
        try:
            target = date.fromisoformat(exam_date)
        except ValueError:
            return None
        return (target - date.today()).days

    def legacy_progress_path(self) -> Path | None:
        """若当前使用 v3 独立存档且几乎为空，检查同父目录或旧品牌目录下是否有 2.x 旧版 progress.json 可一键迁入。"""
        if self.store.path.parent.name != "v3":
            return None
        base_dir = self.store.path.parent.parent
        candidates = [base_dir / "progress.json"]
        if base_dir.name == APP_NAME:
            candidates.append(base_dir.with_name(LEGACY_APP_NAME) / "progress.json")
        for legacy in candidates:
            if legacy.is_file() and legacy.resolve() != self.store.path.resolve():
                return legacy
        return None
