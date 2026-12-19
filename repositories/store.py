"""学习记录的持久化层。

设计要点（对应重构设计方案 §10）：
- 保持用户数据目录 %APPDATA%\\CET6Coach 不变；
- 新增 schema 版本，升级前自动备份旧文件；
- 先继续使用 JSON（原子写入），需要时再迁移 SQLite。

数据分三块：
- 词汇：每个词的复习状态（阶段、间隔、错词历史、下次复习日期）
- 阅读：每套真题的作答记录、错题与错误原因标签
- 其他：作文 / 翻译草稿、积累本、学习活动、设置
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
from contextlib import contextmanager
from copy import copy, deepcopy
from datetime import date, datetime, timedelta
from functools import wraps
from pathlib import Path

APP_NAME = "CET6Coach"
SCHEMA = 5
LEGACY_KEYS = {
    "word_status": "words", "starred_words": "starred", "reading_error_tags": "error_tags",
    "reading_completed": "reading", "writing": "writings", "translation": "translations",
}
LEGACY_INTERVALS = (0, 1, 2, 4, 7, 15, 30)


class UnsupportedSchema(ValueError):
    """拒绝用本版本覆盖未识别的数据格式。"""


def resource_path(name: str) -> Path:
    """打包成 EXE 后，资源在 _MEIPASS 下。"""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / name


def _candidates() -> list[Path]:
    """数据目录候选：优先 %APPDATA%，不可写时退回程序目录（便携/受限环境）。

    有些环境（受控文件夹、受限权限、从沙箱界面启动）会拒绝写 %APPDATA%，
    这时直接崩在启动阶段是最糟的结果——宁可换个目录，也要让软件能用。
    """
    roots = []
    appdata = os.environ.get("APPDATA")
    if appdata:
        roots.append(Path(appdata) / APP_NAME)
    base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
    roots.append(base / "data")
    roots.append(Path.home() / "CET6Coach")
    return roots


_DATA_DIR: Path | None = None


def dir_writable(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=path):
            pass
        return True
    except OSError:
        return False


def user_data_dir() -> Path:
    global _DATA_DIR
    if _DATA_DIR is not None:
        return _DATA_DIR
    # 便携模式：程序目录下已经有 data\progress.json 时优先用它，
    # 这样换机器/换版本时不会突然"看不到"之前的学习记录。
    portable = _candidates()[-2]
    if (portable / "progress.json").exists() and dir_writable(portable):
        _DATA_DIR = portable
        return portable
    for candidate in _candidates():
        if dir_writable(candidate):
            _DATA_DIR = candidate
            return candidate
    _DATA_DIR = _candidates()[0]
    return _DATA_DIR


def today_str() -> str:
    return date.today().isoformat()


def now_str() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _encode(data: dict) -> bytes:
    return json.dumps(data, ensure_ascii=False, indent=1, allow_nan=False).encode("utf-8")


@contextmanager
def _file_lock(path: Path):
    """锁定独立文件，原子替换存档时锁仍然有效。句柄关闭后系统自动释放。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_name(path.name + ".lock").open("a+b") as handle:
        try:
            if os.name == "nt":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise OSError("另一个窗口正在保存记录，请稍后重试。") from exc
        yield


def _locked(method):
    @wraps(method)
    def call(self, *args, **kwargs):
        with self.lock:
            return method(self, *args, **kwargs)
    return call


def _write_atomic(path: Path, payload: bytes) -> None:
    """只在完整写入、刷盘后替换目标，失败时清理本次创建的临时文件。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name + ".", suffix=".tmp",
                                        delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def _backup(path: Path, payload: bytes) -> Path:
    """相同内容复用已有备份，重名且内容不同则另存，不覆盖历史文件。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    target = path
    while True:
        try:
            with target.open("xb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
        except FileExistsError:
            if target.read_bytes() != payload:
                target = path.with_name(f"{path.stem}_{datetime.now():%Y%m%d_%H%M%S_%f}.json")
                continue
        if target.read_bytes() != payload:
            raise OSError("无法核实备份内容，已停止覆盖原记录。")
        return target


EMPTY_WORD_STATE = {
    "status": "未学",          # 未学 / 学习中 / 待复习 / 已掌握 / 已斩
    "stage": 0,                # 0 未学 1 认识词义 2 主动回忆 3 语境运用 4 已掌握
    "seen": 0,
    "correct": 0,
    "wrong_count": 0,
    "correct_days": [],
    "successful_reviews": 0,
    "mode_stats": {},
    "next_review": "",
    "last_seen": "",
    "last_result": None,
    "last_wrong_answer": "",
    "context_passed": False,
    "needs_review": False,
    "reduced": False,
}


def _normalize_word(state: dict | None) -> dict:
    """补齐旧进度，不覆盖已采用新算法的词条。"""
    merged = dict(EMPTY_WORD_STATE, correct_days=[], mode_stats={})
    merged.update({k: deepcopy(v) for k, v in (state or {}).items() if v is not None})
    if "level" in (state or {}):
        level = int(state.get("level") or 0)
        merged["stage"] = {0: 0, 1: 1, 2: 2}.get(level, 3 if level < 5 else 4)
        merged["status"] = merged.get("status") if merged.get("status") not in (None, "", "未学") else (
            "已掌握" if level >= 5 else ("待复习" if level >= 3 else ("学习中" if level else "未学")))
        merged["successful_reviews"] = max(int(merged.get("successful_reviews") or 0), level)
        if level and not merged["seen"]:
            merged["seen"] = level
        del merged["level"]
    if merged["needs_review"] and merged["status"] == "未学":
        merged["status"] = "学习中"
    if merged["status"] == "待巩固":
        merged["status"] = "学习中"
    if merged["reduced"] and merged["status"] != "已斩":
        merged["status_before_reduce"] = merged["status"]
        merged["status"] = "已斩"
    # 同一天多次答对不能推高间隔。旧版已掌握的词保持长间隔复习。
    previous = min(merged["successful_reviews"], len(set(merged["correct_days"])))
    if merged["needs_review"] or merged["last_result"] is False:
        previous = 0
    elif merged.get("status_before_reduce", merged["status"]) == "已掌握":
        previous = max(5, previous)
    merged.setdefault("reps", previous)
    merged.setdefault("interval", LEGACY_INTERVALS[min(previous, len(LEGACY_INTERVALS) - 1)])
    merged.setdefault("lapses", merged["wrong_count"])
    merged.setdefault("ease", 2.5)
    merged.setdefault("last_rating", {True: "know", False: "forget"}.get(merged["last_result"]))
    return merged


class ProgressStore:
    def __init__(self, path: Path | None = None):
        self.lock = threading.RLock()
        self._batching = False
        self._disk_bytes = None
        self.path = Path(path) if path else user_data_dir() / "progress.json"
        self.migrated_from = 0
        self.backup_failed = False
        self.save_failed = False
        self.load_error = ""
        self.save_error = ""
        self.broken_copy = None
        self.read_path = self.path
        # 目标目录可能是“退而求其次”的可写目录；旧记录仍读 %APPDATA% 里的那份
        appdata = os.environ.get("APPDATA")
        if path is None and appdata:
            legacy = Path(appdata) / APP_NAME / "progress.json"
            if legacy != self.path and legacy.exists() and not self.path.exists():
                self.read_path = legacy
        self.data = self._load()

    # ---------------- 载入 / 保存 ----------------
    def _defaults(self) -> dict:
        return {
            "schema": SCHEMA,
            "settings": {
                "user_name": "同学",
                "daily_words": 20,
                "daily_review_limit": 60,
                "new_word_order": "random",
                "study_minutes": 75,
                "reading_minutes": 35,
                "new_word_mode": "三阶段",
            },
            "words": {},
            "starred": [],
            "wrong_questions": {},
            "word_history": {},
            "sessions": [],
            "writings": {},
            "translations": {},
            "activity": {},
            "accumulation": [],
            "reading": {},
            "error_tags": {},
            "imported_words": [],
            "imported_exams": [],
            "meta": {"created": now_str()},
        }

    def _load(self) -> dict:
        try:
            raw = self.read_path.read_bytes()
        except FileNotFoundError:
            return self._defaults()
        except OSError as exc:
            self.load_error = f"无法读取学习记录，已禁止覆盖原文件。{exc}"
            self.save_failed = True
            return self._defaults()
        if self.read_path == self.path:
            self._disk_bytes = raw
        try:
            saved = json.loads(raw)
            data = self._load_from_payload(saved)
        except (ValueError, TypeError, OverflowError, RecursionError) as exc:
            self.load_error = f"无法载入学习记录，原文件已保留。{exc}"
            self.save_failed = True
            if not isinstance(exc, UnsupportedSchema):
                try:
                    path = self.path.with_name(f"progress_broken_{datetime.now():%Y%m%d_%H%M%S}.json")
                    self.broken_copy = _backup(path, raw)
                except OSError:
                    self.backup_failed = True
            return self._defaults()

        version = int(saved.get("schema", saved.get("version", 1)))
        if version < SCHEMA:
            self.migrated_from = version
            try:
                backup = _backup(self.path.with_name(f"progress_v{version}_backup.json"), raw)
                data["meta"]["migration_backup"] = backup.name
            except OSError as exc:
                self.backup_failed = self.save_failed = True
                self.save_error = f"无法创建升级备份，已禁止覆盖旧记录。{exc}"
        return data

    def _load_from_payload(self, saved: dict) -> dict:
        """启动、导入共用迁移规则。新字段即使为空也以新字段为准。"""
        if not isinstance(saved, dict) or not ("words" in saved or "word_status" in saved):
            raise ValueError("这不是 CET6Coach 的学习记录备份文件。")
        version = saved.get("schema", saved.get("version", 1))
        if not str(version).isdigit() or not 1 <= int(version) <= SCHEMA:
            raise UnsupportedSchema(f"不支持存档版本 v{version}，请检查软件版本。")
        version = int(version)
        data = self._defaults()
        saved = dict(saved)
        for old, new in LEGACY_KEYS.items():
            if old in saved:
                saved.setdefault(new, saved.pop(old))
        for key, value in saved.items():
            if key in ("version", "schema"):
                continue
            if key in data and not isinstance(value, type(data[key])):
                raise ValueError(f"学习记录中的 {key} 格式错误。")
            if key == "settings":
                data["settings"].update(value)
            else:
                data[key] = value
        for name in ("activity", "reading", "wrong_questions", "writings", "translations"):
            if any(not isinstance(x, dict) for x in data[name].values()):
                raise ValueError(f"学习记录中的 {name} 条目格式错误。")
        for name in ("imported_words", "imported_exams", "sessions", "accumulation"):
            if any(not isinstance(x, dict) for x in data[name]):
                raise ValueError(f"学习记录中的 {name} 条目格式错误。")
        if any(not isinstance(x.get("word"), str) or not x["word"].strip() for x in data["imported_words"]):
            raise ValueError("导入词表中缺少单词。")
        if any(not isinstance(x, list) for x in data["word_history"].values()):
            raise ValueError("单词历史格式错误。")
        for key in ("daily_words", "daily_review_limit", "study_minutes", "reading_minutes"):
            if not str(data["settings"][key]).isdecimal():
                raise ValueError(f"学习目标 {key} 格式错误。")
            data["settings"][key] = int(data["settings"][key])
        for records, keys in (
            (data["activity"].values(), ("minutes", "words", "questions", "reviews", "new_words")),
            (data["sessions"], ("score", "total", "seconds")),
        ):
            for record in records:
                if any(type(record[k]) not in (float, int) or record[k] < 0 for k in keys if k in record):
                    raise ValueError("学习统计中的计数格式错误。")
        data["words"] = {}
        for word, raw in saved["words"].items():
            if not isinstance(raw, dict) or not isinstance(raw.get("correct_days", []), list):
                raise ValueError(f"单词 {word} 的复习记录格式错误。")
            if (not all(isinstance(x, str) for x in raw.get("correct_days", []))
                    or not isinstance(raw.get("mode_stats", {}), dict)
                    or not isinstance(raw.get("next_review", ""), str)
                    or any(type(raw[k]) is not int or raw[k] < 0 for k in (
                        "seen", "stage", "correct", "wrong_count", "successful_reviews",
                        "interval", "reps", "lapses") if k in raw)
                    or type(raw.get("ease", 2.5)) not in (float, int)
                    or not 1.3 <= raw.get("ease", 2.5) <= 3.0):
                raise ValueError(f"单词 {word} 的复习参数错误。")
            state = dict(raw)
            if version < 4 and state.get("last_result") is True:
                state["needs_review"] = False
            data["words"][word] = _normalize_word(state)
        data["meta"].setdefault("created", now_str())
        if version < SCHEMA:
            data["meta"].update(migrated_from=version, migrated_at=now_str())
        return data

    def _write(self, data: dict, *, restoring: bool = False) -> None:
        if self.backup_failed or (self.load_error and not (restoring and self.broken_copy)):
            raise OSError(self.load_error or self.save_error)
        payload = _encode(data)
        with _file_lock(self.path):
            try:
                current = self.path.read_bytes()
            except FileNotFoundError:
                current = None
            if current != self._disk_bytes:
                raise OSError("磁盘上的学习记录已更新，已停止覆盖。请先另存备份，再重新打开软件。")
            _write_atomic(self.path, payload)
            self._disk_bytes = payload
        self.save_failed = False
        self.save_error = ""

    @contextmanager
    def batch(self):
        """同一次交卷的多道题一起落盘，中途异常时撤回整次修改。"""
        with self.lock:
            if self._batching:
                raise RuntimeError("不能重复开启批量保存")
            original = deepcopy(self.data)
            self._batching = True
            try:
                yield
            except Exception:
                self.data = original
                raise
            finally:
                self._batching = False
            self.save()

    @_locked
    def save(self) -> None:
        """写入失败保留内存进度，避免把记录写入另一个已有存档的目录。"""
        if self._batching:
            return
        try:
            self._write(self.data)
        except OSError as exc:
            self.save_failed = True
            self.save_error = str(exc)

    # ---------------- 设置与活动 ----------------
    @property
    def settings(self) -> dict:
        return self.data["settings"]

    @_locked
    def update_settings(self, **kwargs) -> None:
        self.data["settings"].update(kwargs)
        self.save()

    @_locked
    def activity_today(self) -> dict:
        return self.data["activity"].setdefault(
            today_str(), {"minutes": 0, "words": 0, "questions": 0, "new_words": 0, "reviews": 0})

    @_locked
    def touch(self, field: str, amount: int = 1) -> None:
        bucket = self.activity_today()
        bucket[field] = bucket.get(field, 0) + amount

    def activity_series(self, days: int = 7) -> list[dict]:
        out = []
        for i in range(days - 1, -1, -1):
            day = date.today() - timedelta(days=i)
            bucket = self.data["activity"].get(day.isoformat(), {})
            out.append({
                "date": day.isoformat(),
                "label": "一二三四五六日"[day.weekday()],
                "minutes": bucket.get("minutes", 0),
                "words": bucket.get("words", 0),
                "questions": bucket.get("questions", 0),
                "value": bucket.get("minutes", 0) + bucket.get("words", 0) + bucket.get("questions", 0),
            })
        return out

    def streak(self) -> int:
        streak = 0
        day = date.today()
        while True:
            if day.isoformat() in self.data["activity"]:
                streak += 1
            elif day == date.today():
                pass
            else:
                break
            day -= timedelta(days=1)
            if streak > 3650:
                break
        return streak

    def minutes_today(self) -> int:
        return self.activity_today().get("minutes", 0)

    def total_minutes(self) -> int:
        return sum(item.get("minutes", 0) for item in self.data["activity"].values())

    # ---------------- 词汇 ----------------
    def word_state(self, word: str) -> dict:
        return dict(_normalize_word(self.data["words"].get(word)))

    @_locked
    def set_word_state(self, word: str, state: dict) -> None:
        self.data["words"][word] = _normalize_word(state)

    def word_states(self) -> dict:
        return self.data["words"]

    @_locked
    def toggle_star(self, word: str) -> bool:
        starred = self.data.setdefault("starred", [])
        if word in starred:
            starred.remove(word)
            self.save()
            return False
        starred.append(word)
        self.save()
        return True

    def is_starred(self, word: str) -> bool:
        return word in self.data.get("starred", [])

    # ---------------- 阅读 ----------------
    @_locked
    def reading_record(self, exam_id: str) -> dict:
        return self.data["reading"].setdefault(
            exam_id, {"attempts": 0, "last": "", "cloze": {}, "matching": {}, "careful": {}, "best": {}})

    @_locked
    def save_reading_record(self, exam_id: str, record: dict) -> None:
        self.data["reading"][exam_id] = record
        self.save()

    @_locked
    def record_answer(self, question_key: str, prompt: str, answer: str, chosen: str,
                      correct: bool, category: str, *, exam_id: str = "", qid: str = "") -> None:
        wrong = self.data["wrong_questions"]
        if correct:
            wrong.pop(question_key, None)
        else:
            old = wrong.get(question_key, {})
            wrong[question_key] = {
                "question_id": question_key, "exam_id": exam_id, "qid": qid,
                "prompt": prompt, "answer": answer, "chosen": chosen, "category": category,
                "wrong_count": old.get("wrong_count", 0) + 1, "updated": now_str(),
            }
        self.touch("questions")
        self.save()

    @_locked
    def set_error_tag(self, question_key: str, tag: str) -> None:
        self.data["error_tags"][question_key] = tag
        self.save()

    def error_tag(self, question_key: str) -> str:
        return self.data["error_tags"].get(question_key, "")

    @_locked
    def add_session(self, category: str, score: int, total: int, seconds: int, title: str,
                    exam_id: str = "", kind: str = "") -> None:
        self.data["sessions"].append({
            "category": category, "score": score, "total": total, "seconds": seconds,
            "title": title, "date": now_str(), "exam_id": exam_id, "kind": kind,
        })
        self.data["sessions"] = self.data["sessions"][-800:]
        self.touch("minutes", max(1, round(seconds / 60)))
        self.save()

    def sessions(self, limit: int = 0) -> list[dict]:
        items = list(reversed(self.data["sessions"]))
        return items[:limit] if limit else items

    # ---------------- 作文 / 翻译 / 积累本 ----------------
    def composition(self, kind: str, item_id: str) -> dict:
        bucket = self.data["writings"] if kind == "writing" else self.data["translations"]
        return bucket.get(item_id, {})

    @_locked
    def save_composition(self, kind: str, item_id: str, text: str) -> None:
        bucket = self.data["writings"] if kind == "writing" else self.data["translations"]
        bucket[item_id] = {"text": text, "updated": now_str(), "words": len(text.split())}
        self.touch("minutes", 5)
        self.save()

    def accumulation(self) -> list[dict]:
        return self.data["accumulation"]

    @_locked
    def add_accumulation(self, item: dict) -> str:
        item = dict(item)
        item.setdefault("id", f"note-{datetime.now():%Y%m%d%H%M%S%f}")
        item.setdefault("created", today_str())
        item.setdefault("category", "我的笔记")
        item.setdefault("starred", False)
        item.setdefault("source", "手动添加")
        self.data["accumulation"].append(item)
        self.save()
        return item["id"]

    @_locked
    def update_accumulation(self, item_id: str, **fields) -> None:
        for item in self.data["accumulation"]:
            if item.get("id") == item_id:
                item.update(fields)
                break
        self.save()

    @_locked
    def remove_accumulation(self, item_id: str) -> None:
        self.data["accumulation"] = [x for x in self.data["accumulation"] if x.get("id") != item_id]
        self.save()

    # ---------------- 统计 ----------------
    @_locked
    def stats(self) -> dict:
        words = self.data["words"]
        mastered = sum(1 for state in words.values() if state.get("status") == "已掌握")
        learning = sum(1 for state in words.values() if state.get("status") in ("学习中", "待复习"))
        today = today_str()
        due = sum(1 for state in words.values() if state["seen"] and not state["reduced"]
                  and state["next_review"] <= today)
        wrong_words = sum(1 for state in words.values() if state["needs_review"] and not state["reduced"])
        sessions = self.data["sessions"]
        scored = [s for s in sessions if s.get("total")]
        average = round(sum(s["score"] / s["total"] for s in scored) / len(scored) * 100) if scored else 0
        return {
            "mastered": mastered,
            "learning": learning,
            "due": due,
            "wrong_words": wrong_words,
            "wrong": len(self.data["wrong_questions"]),
            "sessions": len(sessions),
            "average": average,
            "streak": self.streak(),
            "minutes_today": self.minutes_today(),
            "total_minutes": self.total_minutes(),
            "words_today": self.activity_today().get("words", 0),
        }

    # ---------------- 备份 / 重置 ----------------
    @_locked
    def export_backup(self, path: str | Path) -> None:
        target = Path(path)
        if target.resolve() in (self.path.resolve(), self.read_path.resolve()):
            raise ValueError("请另选备份文件，不能覆盖正在使用的学习记录。")
        _write_atomic(target, _encode(self.data))

    def _replace_progress(self, data: dict, action: str) -> None:
        if self.backup_failed or (self.load_error and not (action == "import" and self.broken_copy)):
            raise OSError(self.load_error or self.save_error)
        target = self.path.with_name(f"progress_before_{action}.json")
        _backup(target, _encode(self.data))
        self._write(data, restoring=action == "import")
        self.data = data
        self.load_error = ""
        self.broken_copy = None

    @_locked
    def import_backup(self, path: str | Path) -> None:
        self.restore_payload(Path(path).read_bytes())

    @_locked
    def restore_payload(self, payload: str | bytes, validate=None) -> None:
        """恢复前可在隔离的内存副本上试读业务数据。"""
        data = self._load_from_payload(json.loads(payload))
        if validate:
            candidate = copy(self)
            candidate.data = data
            validate(candidate)
        self._replace_progress(data, "import")

    @_locked
    def reset(self, keep_imported: bool = True) -> None:
        imported_words = self.data.get("imported_words", []) if keep_imported else []
        imported_exams = self.data.get("imported_exams", []) if keep_imported else []
        settings = dict(self.data.get("settings", {}))
        data = self._defaults()
        data["settings"].update(settings)
        data["imported_words"] = imported_words
        data["imported_exams"] = imported_exams
        self._replace_progress(data, "reset")
