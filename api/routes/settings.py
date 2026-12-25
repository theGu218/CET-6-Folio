"""复盘统计、学习计划设置与本地数据管理 REST API 路由。"""
from __future__ import annotations

import csv
import io
import json
from datetime import date

from fastapi import APIRouter, HTTPException, Response

from api.schemas import (
    ImportBackupRequest,
    ImportWordsRequest,
    ResetDataRequest,
    SettingsUpdateRequest,
)
from api.state import AppState, ERROR_ADVICE
from services.reading_service import ERROR_REASONS, KIND_NAMES


def build_settings_router(state: AppState) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["settings"])

    # ---------------- 复盘统计 ----------------

    @router.get("/stats/overview")
    def stats_overview(response: Response) -> dict:
        response.headers["Cache-Control"] = "no-store"
        with state.store.lock:
            state.ensure_available()
            state.ensure_today()

            # 词汇 5 态精确分布
            dist = {"未学": 0, "学习中": 0, "待复习": 0, "已掌握": 0, "已斩": 0}
            for item in state.vocab.words:
                s = state.vocab.state(item["word"])
                st = "已斩" if s.get("reduced") else s.get("status", "未学")
                dist[st if st in dist else "学习中"] += 1

            # 阅读按题型正确率（汇总每篇最近考试成绩或学习作答，同时兼容旧版 sessions）
            by_kind = {name: {"correct": 0, "total": 0, "accuracy": 0} for name in KIND_NAMES.values()}
            for paper in state.papers_overview():
                for sec in paper["sections"]:
                    name = KIND_NAMES[sec["kind"]]
                    by_kind[name]["correct"] += sec["correct"]
                    by_kind[name]["total"] += sec["done"]
            total_done = sum(v["total"] for v in by_kind.values())
            total_correct = sum(v["correct"] for v in by_kind.values())
            for item in by_kind.values():
                item["accuracy"] = round(100 * item["correct"] / item["total"]) if item["total"] else 0

            # 错因分布与建议
            wrong_items = state.reading.wrong_bank()
            reason_counts: dict[str, int] = {r: 0 for r in ERROR_REASONS}
            untagged = 0
            for entry in wrong_items:
                reason = entry.get("reason") or ""
                if reason in reason_counts:
                    reason_counts[reason] += 1
                else:
                    untagged += 1
            tagged_total = sum(reason_counts.values())
            weak_points = []
            for reason, count in sorted(reason_counts.items(), key=lambda pair: -pair[1]):
                if not count:
                    continue
                weak_points.append({
                    "reason": reason,
                    "count": count,
                    "share": round(100 * count / tagged_total) if tagged_total else 0,
                    "advice": ERROR_ADVICE.get(reason, "针对该类错题结合原文复盘。"),
                })

            return {
                "vocab_distribution": dist,
                "vocab_summary": {
                    **state.vocab.summary(),
                    "starred": len(state.store.data.get("starred", [])),
                    "reduced": dist["已斩"],
                },
                "reading_summary": {
                    "total_papers": len(state.papers_meta),
                    "completed_papers": state.completed_papers_count(),
                    "answered": total_done,
                    "correct": total_correct,
                    "accuracy": round(100 * total_correct / total_done) if total_done else 0,
                    "mistakes": len(wrong_items),
                    "untagged_mistakes": untagged,
                },
                "by_kind": by_kind,
                "weak_points": weak_points,
                "weekly": state.store.activity_series(7),
                "streak": state.streak(),
                "total_minutes": state.store.total_minutes(),
                "recent_sessions": state.store.sessions(20),
            }

    # ---------------- 学习设置 ----------------

    @router.get("/settings")
    def get_settings(response: Response) -> dict:
        response.headers["Cache-Control"] = "no-store"
        with state.store.lock:
            state.ensure_available()
            settings = state.store.settings
            legacy = state.legacy_progress_path()
            return {
                "exam_date": settings.get("exam_date", ""),
                "daily_words": int(settings.get("daily_words", 20)),
                "daily_review_limit": int(settings.get("daily_review_limit", 60)),
                "new_word_order": settings.get("new_word_order", "random"),
                "auto_pronounce": bool(settings.get("auto_pronounce", True)),
                "data_path": str(state.store.path),
                "legacy_path": str(legacy) if legacy else "",
                "imported_words_count": len(state.store.data.get("imported_words", [])),
                "imported_exams_count": len(state.store.data.get("imported_exams", [])),
            }

    @router.put("/settings")
    def update_settings(body: SettingsUpdateRequest) -> dict:
        exam_date = body.exam_date.strip()
        if exam_date:
            try:
                if date.fromisoformat(exam_date).isoformat() != exam_date:
                    raise ValueError
            except ValueError:
                raise HTTPException(400, "考试日期格式应为 YYYY-MM-DD。") from None

        with state.store.lock:
            state.ensure_available()
            state.ensure_today()
            old = state.store.settings
            queue_changed = (
                body.daily_words != int(old.get("daily_words", 20))
                or body.daily_review_limit != int(old.get("daily_review_limit", 60))
                or body.new_word_order != old.get("new_word_order", "random")
            )
            with state.store.batch():
                state.store.data["settings"].update({
                    "exam_date": exam_date,
                    "daily_words": body.daily_words,
                    "daily_review_limit": body.daily_review_limit,
                    "new_word_order": body.new_word_order,
                    "auto_pronounce": body.auto_pronounce,
                })
                if queue_changed:
                    state.start_vocab_session("daily")
                state.save_checkpoint()
            state.ensure_available()
            return {
                "saved": True,
                "queue_rebuilt": queue_changed,
                "settings": {
                    "exam_date": exam_date,
                    "daily_words": body.daily_words,
                    "daily_review_limit": body.daily_review_limit,
                    "new_word_order": body.new_word_order,
                    "auto_pronounce": body.auto_pronounce,
                },
            }

    # ---------------- 数据导出、恢复、导入与重置 ----------------

    @router.get("/data/export")
    def export_data() -> Response:
        with state.store.lock:
            state.ensure_available()
            payload = json.dumps(state.store.data, ensure_ascii=False, indent=1)
            return Response(
                content=payload,
                media_type="application/json",
                headers={
                    "Cache-Control": "no-store",
                    "Content-Disposition": f'attachment; filename="CET6Folio-{date.today().isoformat()}.json"',
                },
            )

    @router.post("/data/import")
    def import_backup(body: ImportBackupRequest) -> dict:
        with state.store.lock:
            state.ensure_available()
            if state.is_exam_active():
                raise HTTPException(409, "请先交卷或取消当前计时考试，再恢复备份。")
            try:
                state.store.restore_payload(body.payload)
                state.reload()
            except (TypeError, ValueError, KeyError, AttributeError, RecursionError, OverflowError) as exc:
                raise HTTPException(400, f"无法读取这份备份：{exc}") from None
            except OSError as exc:
                raise HTTPException(503, f"写入备份失败：{exc}") from None
            return {"restored": True, "words_total": len(state.vocab.words)}

    @router.post("/data/import-legacy")
    def import_legacy() -> dict:
        """一键迁入同目录上一层的旧版 progress.json。"""
        with state.store.lock:
            state.ensure_available()
            if state.is_exam_active():
                raise HTTPException(409, "请先交卷或取消当前计时考试，再迁入旧存档。")
            legacy = state.legacy_progress_path()
            if not legacy:
                raise HTTPException(404, "未检测到旧版 progress.json 存档。")
            try:
                state.store.restore_payload(legacy.read_bytes())
                state.reload()
            except (TypeError, ValueError, KeyError, OSError) as exc:
                raise HTTPException(400, f"迁入旧版存档失败：{exc}") from None
            return {"restored": True, "source": str(legacy)}

    @router.post("/data/import-words")
    def import_words(body: ImportWordsRequest) -> dict:
        """导入用户自定义 CSV 词表（word, meaning 必填，其余选填）。"""
        with state.store.lock:
            state.ensure_available()
            text = body.csv_text.lstrip("\ufeff")
            reader = csv.DictReader(io.StringIO(text))
            known = {w["word"].lower() for w in state.vocab.words}
            added = []
            for idx, row in enumerate(reader, 1):
                word = (row.get("word") or "").strip()
                meaning = (row.get("meaning") or "").strip()
                if not word or not meaning or word.lower() in known:
                    continue
                known.add(word.lower())
                short = meaning.split("；")[0].split(";")[0][:32].strip()
                added.append({
                    "id": f"custom-{len(state.vocab.words) + idx}",
                    "word": word,
                    "phonetic": (row.get("phonetic") or "").strip(),
                    "pos": (row.get("pos") or "").strip(),
                    "meaning": meaning,
                    "short_meaning": short or meaning[:32],
                    "tier": "六级拓展",
                    "example": (row.get("example") or "").strip(),
                    "example_zh": (row.get("example_zh") or "").strip(),
                })
            if not added:
                raise HTTPException(400, "未导入任何新词：请检查 CSV 是否包含 word、meaning 列，或单词已全部存在。")
            state.store.data.setdefault("imported_words", []).extend(added)
            state.store.save()
            state.ensure_available()
            state.reload()
            return {"imported": len(added), "total_words": len(state.vocab.words)}

    @router.post("/data/reset")
    def reset_data(body: ResetDataRequest) -> dict:
        with state.store.lock:
            state.ensure_available()
            if state.is_exam_active():
                raise HTTPException(409, "请先交卷或取消当前计时考试，再重置记录。")
            try:
                state.store.reset(keep_imported=True)
                state.reload()
            except OSError as exc:
                raise HTTPException(503, f"重置失败：{exc}") from None
            return {"reset": True}

    return router
