"""在临时目录验证新版独立进度，不接触桌面版存档。"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import content
from api.app import create_app
from api.preview import mount_preview
from repositories.store import ProgressStore


class PreviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = ProgressStore(Path(tmp.name) / "progress.json")
        self.store.update_settings(daily_words=2)
        app = create_app(self.store)
        self.client = TestClient(app, base_url="http://127.0.0.1:8765")
        self.addCleanup(self.client.close)
        self.assertEqual(self.client.get("/api/preview").status_code, 404)
        mount_preview(app, self.store)
        self.state = self.client.get("/api/preview").json()

    def act(self, action, value="", status=200):
        r = self.client.post("/api/preview", headers={"X-Coach": "study"},
                             json=dict(action=action, value=value, revision=self.state["revision"]))
        self.assertEqual(r.status_code, status, r.text[:200])
        if status == 200:
            self.state = r.json()
        return self.state

    def test_backup_reset_and_restore_rebuild_session(self):
        self.act("star")
        self.act("answer", "46A")
        before = self.state
        response = self.client.post("/api/preview", headers={"X-Coach": "study"},
                                    json=dict(revision=before["revision"], action="backup"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertFalse(self.act("reset", "RESET")["starred"])
        self.assertTrue(self.store.path.with_name("progress_before_reset.json").exists())
        self.act("restoreBackup", response.text)
        self.assertTrue(self.state["starred"])
        self.assertEqual(self.state["answers"], before["answers"])
        self.assertTrue(self.store.path.with_name("progress_before_import.json").exists())
        self.assertNotEqual(self.state["revision"], before["revision"])
        self.act("restoreBackup", json.dumps({"version": 2, "word_status": {}, "writing": {"1": {"text": "旧稿"}}}))
        self.assertEqual(self.store.data["writings"]["1"]["text"], "旧稿")

    def test_invalid_backup_and_running_exam_cannot_overwrite_records(self):
        original = self.store.path.read_bytes()
        for invalid in ("bad", "{}", '{"words":{},"study_v3":{"day":"bad"}}', '{"words":{},"schema":99}'):
            self.act("restoreBackup", invalid, 400)
        self.act("reset", "", 400)
        self.assertEqual(original, self.store.path.read_bytes())
        self.act("exam", "5")
        self.act("reset", "RESET", 409)
        self.act("restoreBackup", original.decode(), 409)

    def test_word_session_survives_refresh_and_undo(self):
        self.assertEqual(self.state["streak"], 0)
        first = self.state["word"]["word"]
        self.assertNotIn("meaning", self.state["word"])
        self.assertTrue(self.act("star")["starred"])
        result = self.act("forget")
        self.assertTrue(result["word"]["meaning"])
        self.assertEqual(result["streak"], 1)
        self.assertEqual(self.client.get("/api/preview").json(), result)
        self.assertNotEqual(self.act("next")["word"]["word"], first)
        self.assertEqual(self.act("undo")["word"]["word"], first)
        self.assertEqual(self.state["streak"], 0)
        self.assertTrue(self.state["starred"])
        self.act("reduce")
        self.assertTrue(self.store.word_state(first)["reduced"])
        self.act("undo")
        self.act("know")
        self.act("next")
        self.act("know")
        self.assertIsNone(self.act("next")["word"])
        self.assertEqual(self.client.get("/api/dashboard").json()["vocab"]["new_today"], 2)

    def test_reading_grades_only_once_and_resumes(self):
        self.assertEqual(len(self.state["papers"]), 18)
        p = self.state["papers"][0]["passages"][1]["id"]
        passage = self.act("open", p)["passage"]
        self.assertNotIn("answer", passage["questions"][0])
        self.assertEqual(passage["questions"][0]["num"], 51)
        result = self.act("answer", "51A")["answers"]["51"]
        self.assertTrue(result["correct"])
        self.assertIn(result["evidence"], passage["paragraphs"][0])
        self.act("answer", "51B", 409)
        self.act("open", self.state["papers"][0]["passages"][0]["id"])
        self.assertEqual(self.state["answers"], {})
        self.assertEqual(self.act("open", p)["answers"]["51"], result)
        self.assertEqual(self.client.get("/api/dashboard").json()["today"]["questions"], 1)

    def test_invalid_stale_and_untrusted_actions(self):
        self.assertEqual(self.client.post("/api/preview", json={"action": "know"}).status_code, 403)
        self.act("next", status=400)
        self.act("open", "unknown", 400)
        self.act("answer", "46Z", 400)
        old = self.state
        self.act("know")
        self.state = old
        self.act("forget", status=409)
        self.assertEqual(self.store.activity_today()["words"], 1)

    def test_minutes_count_without_advancing_the_card(self):
        before = self.state
        after = self.act("minute")
        self.assertEqual(after["word"], before["word"])
        self.assertEqual(after["revision"], before["revision"])
        self.assertEqual(after["streak"], 1)
        self.assertEqual(self.client.get("/api/dashboard").json()["weekly"][-1]["minutes"], 1)

    def test_sections_restore_and_retry_cloze_without_leaking_blank(self):
        first = self.state["papers"][0]
        self.assertEqual(len(first["sections"]), 4)
        cloze, matching = first["sections"][:2]
        self.assertEqual(self.act("open", cloze["id"])["passage"]["kind"], "cloze")
        self.act("answer", "26Z", 400)
        wrong = self.act("answer", "26A")["answers"]["26"]
        self.assertEqual(wrong["answer"], "N")
        self.act("reason", wrong["key"] + "|词汇不懂")
        self.assertEqual(self.state["mistakes"][0]["reason"], "词汇不懂")
        self.act("open", matching["id"])
        self.assertTrue(self.act("answer", "36C")["answers"]["36"]["correct"])
        self.restart()
        self.assertEqual(self.state["passage"]["kind"], "matching")
        self.assertIn("36", self.state["answers"])
        retry = self.act("retry", wrong["key"])
        self.assertEqual(retry["answers"], {})
        self.assertEqual(retry["retry"], "26")
        self.assertIn("{26}", " ".join(retry["passage"]["paragraphs"]))
        self.act("answer", "27B", 400)
        self.act("answer", "26N")
        self.assertFalse(self.state["mistakes"])
        self.assertTrue(self.state["answers"]["26"]["correct"])
        self.assertFalse(self.act("open", cloze["id"])["answers"]["26"]["correct"])

    def test_exam_picks_survive_restart_and_submission_counts_only_once(self):
        self.act("exam", "0", 400)
        self.act("exam", "10")
        self.act("answer", "46D", 409)
        self.act("pick", "46A")
        self.act("pick", "46D")
        self.restart()
        self.assertEqual(self.state["picks"], {"46": "D"})
        self.assertEqual(self.state["answers"], {})
        self.assertNotIn("passage_zh", self.state["passage"])
        self.assertEqual(self.store.activity_today()["questions"], 0)
        self.act("submit")
        self.assertEqual(self.state["report"]["correct"], 1)
        self.assertEqual(len(self.state["answers"]), 5)
        self.assertEqual(len(self.state["mistakes"]), 4)
        self.act("submit", status=409)
        self.assertEqual(self.store.activity_today()["questions"], 5)
        self.restart()
        self.assertEqual(self.state["report"]["total"], 5)

    def test_expiry_locks_picks_and_restores_completed_report(self):
        self.act("open", self.state["papers"][0]["sections"][0]["id"])
        self.act("exam", "5")
        self.act("pick", "26N")
        self.act("pick", "27N", 409)
        self.act("pick", "26-")
        self.assertFalse(self.state["picks"])
        self.act("pick", "26N")
        with patch("api.reading.time", return_value=self.state["deadline"] + 2):
            self.act("pick", "26A", 409)
            self.restart()
        self.assertEqual(self.state["answers"]["26"]["chosen"], "N")
        self.assertEqual(self.state["report"]["seconds"], 300)
        self.assertEqual(self.store.activity_today()["questions"], 10)

    def test_matching_can_reuse_paragraph_and_learning_is_separate(self):
        self.act("open", self.state["papers"][0]["sections"][1]["id"])
        self.act("answer", "36C")
        self.act("exam", "10")
        self.act("pick", "36C")
        self.act("pick", "37C")
        self.act("submit")
        self.assertEqual(self.state["report"]["total"], 10)
        self.act("learn")
        self.assertEqual(list(self.state["answers"]), ["36"])
        self.assertEqual(self.state["papers"][0]["done"], 10)

    def test_entire_reading_bank_and_completed_dashboard(self):
        from api.reading import ReadingPractice
        history = ReadingPractice(content.reading(), self.store, {})
        count = 0
        for pid in history.units:
            history.open(pid)
            article = history.article()
            self.assertTrue(all(p.strip() for p in article["paragraphs"]), pid)
            rows = history.grade(pid, {})
            self.assertEqual([q["num"] for q in article["questions"]], [r["num"] for r in rows])
            picks = {r["qid"]: r["answer"] for r in rows}
            self.assertTrue(history.valid_picks(pid, picks), pid)
            for grade in history.grade(pid, picks):
                self.assertTrue(grade["correct"])
                self.assertTrue(grade["evidence"])
                self.assertTrue(any(grade["evidence"] in p for p in article["paragraphs"]), grade["key"])
                count += 1
            history.choices[pid] = picks
        self.assertEqual(count, 540)
        self.assertTrue(all(p["correct"] == p["done"] == 30 for p in history.overview()))
        self.store.data["study_v3"] = history.checkpoint()
        self.assertEqual(self.client.get("/api/dashboard").json()["reading"]["completed"], 18)

    def restart(self):
        self.store = ProgressStore(self.store.path)
        app = create_app(self.store)
        mount_preview(app, self.store)
        self.client = TestClient(app, base_url="http://127.0.0.1:8765")
        self.addCleanup(self.client.close)
        result = self.client.get("/api/preview")
        self.assertEqual(result.status_code, 200)
        self.state = result.json()

    def test_restart_restores_queue_reading_plan_and_minutes(self):
        self.act("plan", "2030-06-15|8|35")
        self.assertEqual(self.state["total"], 8)
        self.act("answer", "46A")
        self.act("star")
        before = self.act("fuzzy")
        self.act("minute")
        self.restart()
        self.assertEqual(self.state["word"], before["word"])
        self.assertTrue(self.state["starred"])
        self.assertFalse(self.state["canUndo"])
        self.assertEqual(self.state["answers"]["46"]["chosen"], "A")
        self.assertEqual(self.state["examDate"], "2030-06-15")
        self.assertEqual(self.store.minutes_today(), 1)
        self.act("next")
        self.assertNotEqual(self.state["word"], before["word"])

    def test_lookup_original_and_special_queues(self):
        library = self.client.get("/api/preview/library").json()
        self.assertEqual(len(library["words"]), 2163)
        self.assertEqual(library["forms"]["implemented"], "implement")
        self.assertEqual(library["forms"]["easter"], "Easter")
        for example in library["words"]["implement"]["exam_examples"]:
            article = self.client.get("/api/preview/original",
                                      params={"passage": example["passage_id"]}).json()
            self.assertIn(example["sentence"], article["paragraphs"][example["paragraph"]-1])
        self.act("bookmark", "implement")
        self.assertEqual(self.act("mode", "star")["word"]["word"], "implement")
        self.act("forget")
        self.assertTrue(self.state["states"]["implement"]["needs_review"])
        self.assertEqual(self.act("mode", "wrong")["word"]["word"], "implement")
        self.act("know")
        self.assertFalse(self.state["states"]["implement"]["needs_review"])
        self.act("markReduced", "implement")
        self.assertIsNone(self.act("mode", "star")["word"])
        self.act("restore", "implement")
        self.restart()
        self.assertFalse(self.state["states"]["implement"]["reduced"])
        self.assertEqual(self.act("mode", "star")["word"]["word"], "implement")

    def test_invalid_plan_and_word_leave_progress_and_undo_untouched(self):
        first = self.state["word"]["word"]
        self.act("know")
        saved = self.store.path.read_bytes()
        self.act("plan", "2030-02-30|8|20", 400)
        self.act("plan", "|0|-1", 400)
        self.act("bookmark", "not-in-library", 400)
        self.act("mode", "typo", 400)
        self.assertEqual(self.store.path.read_bytes(), saved)
        self.assertEqual(self.act("undo")["word"]["word"], first)

    def test_disk_conflict_never_claims_a_save(self):
        self.act("star")
        other = ProgressStore(self.store.path)
        other.update_settings(daily_words=17)
        self.act("know", status=503)
        self.assertEqual(self.client.get("/api/preview").status_code, 503)
        self.assertEqual(ProgressStore(self.store.path).settings["daily_words"], 17)

    def test_switching_modes_keeps_the_fuzzy_repeat_for_today(self):
        word = self.state["word"]["word"]
        self.act("fuzzy")
        self.act("mode", "wrong")
        self.restart()
        self.act("mode", "daily")
        pending = self.store.data["study_v3"]["pending"]
        self.assertIn(word, pending)
        self.assertEqual(len(pending), len(set(pending)))
        self.assertEqual(self.store.data["study_v3"]["repeats"][word], 1)

    def test_corrupt_session_is_never_overwritten(self):
        self.store.data["study_v3"] = {"day": "invalid", "choices": []}
        self.store.save()
        before = self.store.path.read_bytes()
        store = ProgressStore(self.store.path)
        app = create_app(store)
        mount_preview(app, store)
        with TestClient(app, base_url="http://127.0.0.1:8765") as client:
            self.assertEqual(client.get("/api/preview").status_code, 503)
        self.assertEqual(self.store.path.read_bytes(), before)
