"""本地接口使用隔离存档和临时构建目录，不读取默认进度。"""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.app import create_app
from repositories.store import ProgressStore, SCHEMA


class LocalApiTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.dist = self.root / "dist"
        self.store = ProgressStore(self.root / "progress.json")

    def client(self):
        app = create_app(self.store, frontend_dir=self.dist)
        client = TestClient(app, base_url="http://127.0.0.1:8765")
        self.addCleanup(client.close)
        return client

    def test_api_works_without_a_build_and_explains_missing_assets(self):
        with patch("repositories.store.user_data_dir", side_effect=AssertionError):
            client = self.client()
            self.assertEqual(client.get("/api/health").json(),
                             {"status": "ok", "schema": SCHEMA, "frontend_ready": False})
            self.assertEqual(client.get("/").status_code, 503)
            self.assertIn("npm run build", client.get("/").text)
            self.assertEqual(client.get("/api/unknown").status_code, 404)
        self.assertFalse(self.store.path.exists())

    def test_dashboard_is_live_read_only_and_excludes_private_data(self):
        self.store.data["writings"]["draft"] = {"text": "私密草稿"}
        self.store.data["imported_words"] = [{"word": "custom-test-word", "tier": "六级拓展"}]
        self.store.data["imported_exams"] = [{"id": "bonus", "year": 2026, "month": 6, "set": 1}]
        self.store.set_word_state("abandon", {"seen": 2, "next_review": "2020-01-01"})
        self.store.save()
        original = copy.deepcopy(self.store.data)
        raw = self.store.path.read_bytes()
        client = self.client()
        response = client.get("/api/dashboard")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["vocab"]["total"], 2164)
        self.assertEqual(body["vocab"]["due"], 1)
        self.assertEqual(body["reading"]["total"], 19)
        self.assertEqual(len(body["weekly"]), 7)
        self.assertEqual(body["today"]["new_words_target"], 20)
        self.assertNotIn("私密草稿", response.text)
        self.assertNotIn("custom-test-word", response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(self.store.data, original)
        self.assertEqual(self.store.path.read_bytes(), raw)
        self.store.touch("new_words", 4)
        self.assertEqual(client.get("/api/dashboard").json()["vocab"]["new_today"], 4)

    def test_only_built_page_and_assets_are_served(self):
        assets = self.dist / "assets"
        assets.mkdir(parents=True)
        (self.dist / "index.html").write_text("<main>CET6</main>", encoding="utf8")
        (assets / "test.js").write_text("export default 1", encoding="utf8")
        (self.dist / "progress.json").write_text("private", encoding="utf8")
        client = self.client()
        self.assertTrue(client.get("/api/health").json()["frontend_ready"])
        self.assertIn("CET6", client.get("/").text)
        self.assertEqual(client.get("/assets/test.js").text, "export default 1")
        for path in ("/progress.json", "/docs", "/openapi.json", "/api/missing", "/content/reading.json"):
            self.assertEqual(client.get(path).status_code, 404, path)
        self.assertEqual(client.get("/api/dashboard", headers={"Host": "outside.example"}).status_code, 400)
        self.assertEqual(client.post("/api/dashboard").status_code, 405)

    def test_unreadable_progress_does_not_appear_as_an_empty_account(self):
        self.store.load_error = "测试存档无法读取"
        response = self.client().get("/api/dashboard")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("测试存档", response.text)
