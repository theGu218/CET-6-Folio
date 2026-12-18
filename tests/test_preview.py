"""预览窗口与正式存档、通用应用隔离。"""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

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
