"""真题阅读、计时考试与带原文错题重练 REST API 路由。"""
from __future__ import annotations

from time import time

from fastapi import APIRouter, HTTPException, Query, Response

from api.schemas import (
    ErrorReasonRequest,
    ReadingAnswerRequest,
    ReadingExamPickRequest,
    ReadingExamStartRequest,
    ReadingRetryRequest,
)
from api.state import AppState
from services.reading_service import ERROR_REASONS, KIND_NAMES


def build_reading_router(state: AppState) -> APIRouter:
    router = APIRouter(prefix="/api/reading", tags=["reading"])

    @router.get("/papers")
    def list_papers(response: Response) -> dict:
        response.headers["Cache-Control"] = "no-store"
        with state.store.lock:
            state.ensure_available()
            state.ensure_today()
            return {
                "papers": state.papers_overview(),
                "active_exam": state.reading_draft,
                "last_passage_id": state.last_passage_id,
                "mistakes_count": len(state.reading.wrong_bank()),
            }

    @router.get("/passages/{passage_id}")
    def get_passage(
        passage_id: str,
        response: Response,
        view: str = Query(default="learn"),
    ) -> dict:
        response.headers["Cache-Control"] = "no-store"
        with state.store.lock:
            state.ensure_available()
            state.ensure_today()
            if passage_id not in state.units:
                raise HTTPException(404, f"未找到阅读篇目：{passage_id}")

            exam, kind, part = state.units[passage_id]
            active_here = state.is_exam_active(passage_id)
            if not state.is_exam_active():
                if state.last_passage_id != passage_id:
                    state.last_passage_id = passage_id
                    state.save_checkpoint()
                    state.store.save()

            # 组装正文与题目（绝不直接泄漏未作答的标准答案）
            if kind == "cloze":
                paragraphs = [p for p in part["passage"].splitlines() if p.strip()]
                questions = [{"num": b["num"], "qid": str(b["num"]), "stem": f"第 {b['num']} 空"} for b in part["blanks"]]
                extra_fields = {"wordbank": part["wordbank"], "labels": None}
            elif kind == "matching":
                paragraphs = [p["text"] for p in part["paragraphs"]]
                questions = [
                    {"num": s["num"], "qid": str(s["num"]), "stem": s["statement"]}
                    for s in part["statements"]
                ]
                extra_fields = {"wordbank": None, "labels": [p["label"] for p in part["paragraphs"]]}
            else:
                paragraphs = list(part["paragraphs"])
                questions = [
                    {"num": q["num"], "qid": str(q["num"]), "stem": q["stem"], "options": q["options"]}
                    for q in part["questions"]
                ]
                extra_fields = {"wordbank": None, "labels": None}

            # 所属套卷的所有小节，方便顶部直接切换
            paper_meta = next(p for p in state.papers_meta if p["id"] == exam["id"])
            last_exam_raw = state.reading_exams.get(passage_id)

            payload: dict = {
                "passage_id": passage_id,
                "exam_id": exam["id"],
                "exam_label": exam["label"],
                "kind": kind,
                "kind_name": KIND_NAMES[kind],
                "title": part["title"] if kind == "careful" else KIND_NAMES[kind],
                "sections": paper_meta["sections"],
                "paragraphs": paragraphs,
                "questions": questions,
                **extra_fields,
                "reasons": list(ERROR_REASONS),
                "active_exam": state.reading_draft,
                "exam_mode": active_here,
                "has_exam_report": bool(last_exam_raw),
                "view_mode": "exam_report" if (view == "exam" and last_exam_raw and not active_here) else ("exam" if active_here else "learn"),
            }

            if active_here:
                payload["exam_draft"] = {
                    "start": state.reading_draft["start"],
                    "deadline": state.reading_draft["deadline"],
                    "picks": dict(state.reading_draft.get("picks") or {}),
                }
                payload["answers"] = {}
                return payload

            # 非考试进行中：返回解析辅助材料与已作答结果（含全部 distractors！）
            payload["passage_zh"] = part.get("passage_zh") or part.get("article_zh", "")
            if kind == "careful":
                payload["vocabulary"] = part.get("vocabulary", [])
                payload["long_sentence"] = part.get("long_sentence")

            if view == "exam" and last_exam_raw:
                picks = last_exam_raw.get("picks") or {}
                grades = state.grade_passage(passage_id, picks)
                payload["answers"] = {r["qid"]: state._attach_mistake_meta(r) for r in grades}
                payload["exam_report"] = {
                    "correct": sum(1 for r in grades if r["correct"]),
                    "total": len(grades),
                    "seconds": int(last_exam_raw.get("seconds", 0)),
                }
            else:
                picks = state.reading_choices.get(passage_id, {})
                grades = state.grade_passage(passage_id, picks) if picks else []
                payload["answers"] = {
                    r["qid"]: state._attach_mistake_meta(r)
                    for r in grades if r["qid"] in picks
                }
                if last_exam_raw:
                    payload["exam_report_summary"] = {
                        "correct": last_exam_raw.get("score") if "score" in last_exam_raw else sum(
                            1 for r in state.grade_passage(passage_id, last_exam_raw.get("picks") or {}) if r["correct"]
                        ),
                        "total": len(questions),
                        "seconds": int(last_exam_raw.get("seconds", 0)),
                    }
            return payload

    @router.post("/passages/{passage_id}/answer")
    def submit_learning_answer(passage_id: str, body: ReadingAnswerRequest) -> dict:
        with state.store.lock:
            state.ensure_available()
            state.ensure_today()
            if state.is_exam_active():
                raise HTTPException(409, "当前有正在进行中的计时考试，请先交卷。")
            if passage_id not in state.units:
                raise HTTPException(404, f"未找到阅读篇目：{passage_id}")

            choice = body.choice.strip().upper()
            if choice not in state.allowed_choices(passage_id):
                raise HTTPException(400, f"无效的选项：{choice}")

            grades = state.grade_passage(passage_id, {body.qid: choice})
            target = next((r for r in grades if r["qid"] == body.qid), None)
            if target is None:
                raise HTTPException(400, f"无效的题号：{body.qid}")

            existing = state.reading_choices.get(passage_id, {})
            if body.qid in existing:
                raise HTTPException(409, "此题已作答，如需重做请点击「重做本篇」。")

            exam, kind, _ = state.units[passage_id]
            with state.store.batch():
                state.reading_choices.setdefault(passage_id, {})[body.qid] = choice
                state.store.record_answer(
                    target["key"], target["prompt"], target["answer"], target["chosen"],
                    target["correct"], KIND_NAMES[kind], exam_id=exam["id"], qid=target["qid"],
                )
                state.last_passage_id = passage_id
                state.save_checkpoint()
            state.ensure_available()
            return {"result": state._attach_mistake_meta(target)}

    @router.post("/passages/{passage_id}/reset")
    def reset_learning_passage(passage_id: str) -> dict:
        """清空本篇学习模式作答，允许重新练习。"""
        with state.store.lock:
            state.ensure_available()
            state.ensure_today()
            if state.is_exam_active():
                raise HTTPException(409, "考试计时进行中，请先交卷。")
            if passage_id not in state.units:
                raise HTTPException(404, f"未找到阅读篇目：{passage_id}")
            with state.store.batch():
                state.reading_choices.pop(passage_id, None)
                state.save_checkpoint()
            state.ensure_available()
            return {"passage_id": passage_id, "reset": True}

    @router.post("/passages/{passage_id}/exam/start")
    def start_exam(passage_id: str, body: ReadingExamStartRequest) -> dict:
        with state.store.lock:
            state.ensure_available()
            state.ensure_today()
            if state.is_exam_active():
                raise HTTPException(409, "已有正在进行的计时考试，请先交卷或取消后再开启新考试。")
            if passage_id not in state.units:
                raise HTTPException(404, f"未找到阅读篇目：{passage_id}")
            now = int(time())
            with state.store.batch():
                state.last_passage_id = passage_id
                state.reading_draft = {
                    "passage_id": passage_id,
                    "start": now,
                    "deadline": now + body.minutes * 60,
                    "picks": {},
                }
                state.save_checkpoint()
            state.ensure_available()
            return {"exam_draft": state.reading_draft}

    @router.post("/passages/{passage_id}/exam/pick")
    def exam_pick(passage_id: str, body: ReadingExamPickRequest) -> dict:
        with state.store.lock:
            state.ensure_available()
            state.ensure_today()
            if not state.is_exam_active(passage_id):
                raise HTTPException(409, "当前篇目没有进行中的计时考试。")
            grades = state.grade_passage(passage_id, {})
            valid_qids = {r["qid"] for r in grades}
            if body.qid not in valid_qids:
                raise HTTPException(400, f"无效的题号：{body.qid}")

            choice = body.choice.strip().upper()
            picks = state.reading_draft["picks"]
            if not choice:
                with state.store.batch():
                    picks.pop(body.qid, None)
                    state.save_checkpoint()
                state.ensure_available()
                return {"picks": dict(picks)}

            if choice not in state.allowed_choices(passage_id):
                raise HTTPException(400, f"无效的选项：{choice}")
            if state.units[passage_id][1] == "cloze":
                if any(v == choice and k != body.qid for k, v in picks.items()):
                    raise HTTPException(409, "该词已填入其他空位，请先取消原空位。")

            with state.store.batch():
                picks[body.qid] = choice
                state.save_checkpoint()
            state.ensure_available()
            return {"picks": dict(picks)}

    @router.post("/passages/{passage_id}/exam/submit")
    def submit_exam(passage_id: str) -> dict:
        with state.store.lock:
            state.ensure_available()
            state.ensure_today()
            if not state.is_exam_active(passage_id):
                # 若刚刚超时自动结算，返回最近报告
                if passage_id in state.reading_exams:
                    report = state.reading_exams[passage_id]
                    grades = state.grade_passage(passage_id, report.get("picks") or {})
                    return {
                        "passage_id": passage_id,
                        "correct": sum(1 for r in grades if r["correct"]),
                        "total": len(grades),
                        "seconds": int(report.get("seconds", 0)),
                        "results": {r["qid"]: state._attach_mistake_meta(r) for r in grades},
                    }
                raise HTTPException(409, "当前篇目没有进行中的计时考试。")
            with state.store.batch():
                report = state.submit_reading_exam(passage_id)
                state.save_checkpoint()
            state.ensure_available()
            return report

    @router.post("/passages/{passage_id}/exam/cancel")
    def cancel_exam(passage_id: str) -> dict:
        with state.store.lock:
            state.ensure_available()
            if not state.is_exam_active(passage_id):
                raise HTTPException(409, "当前篇目没有进行中的计时考试。")
            with state.store.batch():
                state.reading_draft = None
                state.save_checkpoint()
            state.ensure_available()
            return {"canceled": True}

    @router.get("/mistakes")
    def list_mistakes(kind: str = Query(default="")) -> dict:
        with state.store.lock:
            state.ensure_available()
            items = []
            for entry in state.reading.wrong_bank():
                key = entry["question_id"]
                if key not in state.by_question_key:
                    continue
                if kind and entry.get("category") != kind:
                    continue
                pid, qid = state.by_question_key[key]
                exam, raw_kind, part = state.units[pid]
                items.append({
                    "key": key,
                    "passage_id": pid,
                    "exam_id": exam["id"],
                    "exam_label": exam["label"],
                    "kind": raw_kind,
                    "kind_name": entry["category"],
                    "section_title": part["title"] if raw_kind == "careful" else KIND_NAMES[raw_kind],
                    "qid": qid,
                    "prompt": entry["prompt"],
                    "chosen": entry.get("chosen", ""),
                    "wrong_count": entry.get("wrong_count", 1),
                    "reason": entry.get("reason", ""),
                    "updated": entry.get("updated", ""),
                })
            return {"total": len(items), "reasons": list(ERROR_REASONS), "items": items}

    @router.get("/mistakes/{question_key}/context")
    def mistake_context(question_key: str) -> dict:
        """获取带完整原文的错题重练上下文。"""
        with state.store.lock:
            state.ensure_available()
            if question_key not in state.by_question_key:
                raise HTTPException(404, "未找到该错题对应的真题内容。")
            pid, qid = state.by_question_key[question_key]
            exam, kind, part = state.units[pid]
            if kind == "cloze":
                paragraphs = [p for p in part["passage"].splitlines() if p.strip()]
                for blank in part["blanks"]:
                    if str(blank["num"]) != qid:
                        marker = "{" + str(blank["num"]) + "}"
                        paragraphs = [p.replace(marker, blank["word"]) for p in paragraphs]
                question = {"num": int(qid), "qid": qid, "stem": f"第 {qid} 空"}
                extra = {"wordbank": part["wordbank"], "labels": None}
            elif kind == "matching":
                paragraphs = [p["text"] for p in part["paragraphs"]]
                stmt = next(s for s in part["statements"] if str(s["num"]) == qid)
                question = {"num": stmt["num"], "qid": qid, "stem": stmt["statement"]}
                extra = {"wordbank": None, "labels": [p["label"] for p in part["paragraphs"]]}
            else:
                paragraphs = list(part["paragraphs"])
                q_obj = next(q for q in part["questions"] if str(q["num"]) == qid)
                question = {"num": q_obj["num"], "qid": qid, "stem": q_obj["stem"], "options": q_obj["options"]}
                extra = {"wordbank": None, "labels": None}

            return {
                "key": question_key,
                "passage_id": pid,
                "exam_label": exam["label"],
                "kind": kind,
                "kind_name": KIND_NAMES[kind],
                "title": part["title"] if kind == "careful" else KIND_NAMES[kind],
                "paragraphs": paragraphs,
                "question": question,
                **extra,
                "reason": state.store.error_tag(question_key),
                "reasons": list(ERROR_REASONS),
                "passage_zh": part.get("passage_zh") or part.get("article_zh", ""),
            }

    @router.post("/mistakes/{question_key}/retry")
    def submit_mistake_retry(question_key: str, body: ReadingRetryRequest) -> dict:
        with state.store.lock:
            state.ensure_available()
            if question_key not in state.by_question_key:
                raise HTTPException(404, "未找到该错题。")
            pid, qid = state.by_question_key[question_key]
            choice = body.choice.strip().upper()
            if choice not in state.allowed_choices(pid):
                raise HTTPException(400, f"无效的选项：{choice}")
            grades = state.grade_passage(pid, {qid: choice})
            target = next((r for r in grades if r["qid"] == qid), None)
            if target is None:
                raise HTTPException(404, "未找到该题。")
            exam, kind, _ = state.units[pid]
            state.store.record_answer(
                target["key"], target["prompt"], target["answer"], target["chosen"],
                target["correct"], KIND_NAMES[kind], exam_id=exam["id"], qid=target["qid"],
            )
            state.ensure_available()
            return {"result": state._attach_mistake_meta(target)}

    @router.put("/mistakes/{question_key}/reason")
    def set_error_reason(question_key: str, body: ErrorReasonRequest) -> dict:
        with state.store.lock:
            state.ensure_available()
            if body.reason not in ERROR_REASONS:
                raise HTTPException(400, f"不支持的错因类型：{body.reason}")
            if question_key not in state.store.data["wrong_questions"]:
                raise HTTPException(404, "该题不在错题本中。")
            state.reading.add_error_tag(question_key, body.reason)
            state.ensure_available()
            return {"key": question_key, "reason": body.reason}

    @router.get("/original/{passage_id}")
    def get_original(passage_id: str) -> dict:
        with state.store.lock:
            state.ensure_available()
            if passage_id not in state.originals:
                raise HTTPException(404, "没有找到对应的真题原文。")
            return state.originals[passage_id]

    return router
