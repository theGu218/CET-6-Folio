"""规范化 FastAPI REST API 完整集成测试（全本地隔离存档）。"""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.app import create_app
from repositories.store import ProgressStore, SCHEMA


class RestApiTests(unittest.TestCase):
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

    # ---------------- 系统与安全边界 ----------------

    def test_health_and_missing_frontend(self):
        with patch("repositories.store.user_data_dir", side_effect=AssertionError):
            client = self.client()
            health = client.get("/api/health").json()
            self.assertEqual(health["status"], "ok")
            self.assertEqual(health["schema"], SCHEMA)
            self.assertFalse(health["frontend_ready"])
            self.assertEqual(client.get("/").status_code, 503)
            self.assertIn("npm run build", client.get("/").text)
            self.assertEqual(client.get("/api/unknown").status_code, 404)
        self.assertFalse(self.store.path.exists())

    def test_dashboard_read_only_and_host_guard(self):
        self.store.data["writings"]["draft"] = {"text": "私密草稿"}
        self.store.data["imported_words"] = [{"word": "custom-test-word", "meaning": "自定义", "tier": "六级拓展"}]
        self.store.data["imported_exams"] = [{"id": "bonus", "year": 2026, "month": 6, "set": 1}]
        self.store.set_word_state("abandon", {"seen": 2, "next_review": "2020-01-01"})
        self.store.save()
        original = copy.deepcopy(self.store.data)
        raw = self.store.path.read_bytes()

        client = self.client()
        resp = client.get("/api/dashboard")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["vocab"]["total"], 2164)
        self.assertEqual(body["vocab"]["due"], 1)
        self.assertEqual(body["reading"]["total"], 19)
        self.assertEqual(len(body["weekly"]), 7)
        self.assertNotIn("私密草稿", resp.text)
        self.assertEqual(resp.headers["cache-control"], "no-store")
        self.assertEqual(self.store.data, original)
        self.assertEqual(self.store.path.read_bytes(), raw)

        # Host 防护
        self.assertEqual(client.get("/api/dashboard", headers={"Host": "outside.example"}).status_code, 400)

    def test_unreadable_progress_returns_503_without_leaking_detail(self):
        self.store.load_error = "敏感路径错误信息"
        resp = self.client().get("/api/dashboard")
        self.assertEqual(resp.status_code, 503)
        self.assertNotIn("敏感路径", resp.text)

    def test_only_built_page_and_assets_served(self):
        assets = self.dist / "assets"
        assets.mkdir(parents=True)
        (self.dist / "index.html").write_text("<main>CET6</main>", encoding="utf-8")
        (assets / "app.js").write_text("export default 1", encoding="utf-8")
        (self.dist / "progress.json").write_text("private", encoding="utf-8")
        client = self.client()
        self.assertTrue(client.get("/api/health").json()["frontend_ready"])
        self.assertIn("CET6", client.get("/").text)
        self.assertEqual(client.get("/assets/app.js").text, "export default 1")
        for path in ("/progress.json", "/docs", "/openapi.json", "/content/reading.json"):
            self.assertEqual(client.get(path).status_code, 404, path)

    def test_activity_tick_records_minutes(self):
        client = self.client()
        r1 = client.post("/api/activity/tick")
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.json()["minutes_today"], 1)
        self.assertEqual(r1.json()["streak"], 1)

    # ---------------- 核心背词 REST 接口 ----------------

    def test_vocab_session_rate_undo_reduce_star_and_lookup(self):
        client = self.client()
        session = client.get("/api/vocab/session").json()
        self.assertEqual(session["mode"], "daily")
        self.assertGreater(session["total"], 0)
        first = session["current_word"]
        self.assertIsNotNone(first)
        word = first["word"]

        # 收藏生词
        star_res = client.post(f"/api/vocab/words/{word}/star").json()
        self.assertTrue(star_res["starred"])

        # 评定为忘记 -> 应被重插回队列且可撤销
        rate_res = client.post("/api/vocab/session/rate", json={"word": word, "rating": "forget"})
        self.assertEqual(rate_res.status_code, 200)
        rated = rate_res.json()["rated"]
        self.assertTrue(rated["requeued"])
        self.assertTrue(rate_res.json()["session"]["can_undo"])

        # 单步撤销 -> 回到同一个词
        undo_res = client.post("/api/vocab/session/undo")
        self.assertEqual(undo_res.status_code, 200)
        self.assertEqual(undo_res.json()["current_word"]["word"], word)
        self.assertFalse(undo_res.json()["can_undo"])

        # 评定为认识 -> 推进进度
        know_res = client.post("/api/vocab/session/rate", json={"word": word, "rating": "know"})
        self.assertEqual(know_res.status_code, 200)
        self.assertFalse(know_res.json()["rated"]["requeued"])
        self.assertEqual(know_res.json()["session"]["done"], 1)

        # 背词中直接斩词
        second = know_res.json()["session"]["current_word"]["word"]
        red_res = client.post("/api/vocab/session/reduce", json={"word": second})
        self.assertEqual(red_res.status_code, 200)
        self.assertEqual(self.store.word_state(second)["status"], "已斩")

        # 词表筛选已斩词并恢复
        reduced_list = client.get("/api/vocab/words", params={"tab": "reduced"}).json()
        self.assertEqual([w["word"] for w in reduced_list["items"]], [second])
        restore_res = client.post(f"/api/vocab/words/{second}/reduce", json={"reduced": False}).json()
        self.assertFalse(restore_res["reduced"])

        # 词形还原查词
        lookup = client.get("/api/vocab/lookup", params={"q": "implementing"}).json()
        self.assertTrue(lookup["found"])
        self.assertEqual(lookup["word"]["word"], "implement")

        # 核心词形列表
        forms = client.get("/api/vocab/core-forms").json()
        self.assertGreater(forms["count"], 1000)

    # ---------------- 真题阅读 REST 接口 ----------------

    def test_reading_learning_reset_full_distractors_and_retry(self):
        client = self.client()
        papers = client.get("/api/reading/papers").json()["papers"]
        self.assertEqual(len(papers), 18)
        careful_sec = next(s for s in papers[0]["sections"] if s["kind"] == "careful")
        pid = careful_sec["id"]

        # 获取篇目
        passage = client.get(f"/api/reading/passages/{pid}").json()
        self.assertEqual(len(passage["questions"]), 5)
        first_q = passage["questions"][0]

        # 学习模式提交一题 -> 应返回完整干扰项分析
        ans = client.post(f"/api/reading/passages/{pid}/answer", json={"qid": first_q["qid"], "choice": "A"})
        self.assertEqual(ans.status_code, 200)
        result = ans.json()["result"]
        self.assertTrue(result["explanation"])
        self.assertTrue(result["distractors"], "应完整返回所有干扰项分析")

        # 重复作答返回 409
        dup = client.post(f"/api/reading/passages/{pid}/answer", json={"qid": first_q["qid"], "choice": "B"})
        self.assertEqual(dup.status_code, 409)

        # 重做本篇后可再次作答
        reset = client.post(f"/api/reading/passages/{pid}/reset")
        self.assertEqual(reset.status_code, 200)
        after_reset = client.get(f"/api/reading/passages/{pid}").json()
        self.assertEqual(after_reset["answers"], {})

        # 故意答错一题进入错题本，测试标注错因 + 带原文重练
        wrong_choice = "B" if result["answer"] == "A" else "A"
        wrong_res = client.post(f"/api/reading/passages/{pid}/answer",
                                json={"qid": first_q["qid"], "choice": wrong_choice}).json()["result"]
        self.assertFalse(wrong_res["correct"])
        qkey = wrong_res["key"]

        mistakes = client.get("/api/reading/mistakes").json()
        self.assertEqual(mistakes["total"], 1)

        tag = client.put(f"/api/reading/mistakes/{qkey}/reason", json={"reason": "定位错误"})
        self.assertEqual(tag.status_code, 200)

        ctx = client.get(f"/api/reading/mistakes/{qkey}/context").json()
        self.assertGreater(len(ctx["paragraphs"]), 2)
        self.assertEqual(ctx["reason"], "定位错误")

        retry = client.post(f"/api/reading/mistakes/{qkey}/retry", json={"choice": result["answer"]}).json()
        self.assertTrue(retry["result"]["correct"])
        self.assertEqual(client.get("/api/reading/mistakes").json()["total"], 0)

    def test_reading_exam_mode_hides_answers_until_submit(self):
        client = self.client()
        papers = client.get("/api/reading/papers").json()["papers"]
        cloze_pid = next(s["id"] for s in papers[0]["sections"] if s["kind"] == "cloze")

        start = client.post(f"/api/reading/passages/{cloze_pid}/exam/start", json={"minutes": 10})
        self.assertEqual(start.status_code, 200)

        during = client.get(f"/api/reading/passages/{cloze_pid}").json()
        self.assertTrue(during["exam_mode"])
        self.assertNotIn("passage_zh", during)
        self.assertEqual(during["answers"], {})

        # 暂存选词，同词不可填两空
        q1, q2 = during["questions"][0]["qid"], during["questions"][1]["qid"]
        self.assertEqual(client.post(f"/api/reading/passages/{cloze_pid}/exam/pick",
                                     json={"qid": q1, "choice": "A"}).status_code, 200)
        self.assertEqual(client.post(f"/api/reading/passages/{cloze_pid}/exam/pick",
                                     json={"qid": q2, "choice": "A"}).status_code, 409)

        # 交卷结算
        report = client.post(f"/api/reading/passages/{cloze_pid}/exam/submit")
        self.assertEqual(report.status_code, 200)
        self.assertEqual(report.json()["total"], 10)
        self.assertEqual(len(report.json()["results"]), 10)

    # ---------------- 统计、设置与数据导入导出 ----------------

    def test_stats_settings_and_data_management(self):
        client = self.client()
        upd = client.put("/api/settings", json={
            "exam_date": "2027-06-12",
            "daily_words": 25,
            "daily_review_limit": 80,
            "new_word_order": "exam_freq",
            "auto_pronounce": False,
        })
        self.assertEqual(upd.status_code, 200)
        self.assertTrue(upd.json()["queue_rebuilt"])

        got = client.get("/api/settings").json()
        self.assertEqual(got["exam_date"], "2027-06-12")
        self.assertEqual(got["new_word_order"], "exam_freq")
        self.assertFalse(got["auto_pronounce"])

        # 导入自定义单词 CSV
        csv_data = "word,phonetic,pos,meaning\nzephyr,ˈzefə,n.,微风，和风\n"
        imp = client.post("/api/data/import-words", json={"csv_text": csv_data})
        self.assertEqual(imp.status_code, 200)
        self.assertEqual(imp.json()["imported"], 1)
        self.assertTrue(client.get("/api/vocab/lookup", params={"q": "zephyr"}).json()["found"])

        # 导出与恢复备份
        exported = client.get("/api/data/export").text
        parsed = json.loads(exported)
        self.assertIn("words", parsed)

        reset = client.post("/api/data/reset", json={"confirm": "RESET"})
        self.assertEqual(reset.status_code, 200)
        # 重置保留自定义词
        self.assertTrue(client.get("/api/vocab/lookup", params={"q": "zephyr"}).json()["found"])

        restore = client.post("/api/data/import", json={"payload": exported})
        self.assertEqual(restore.status_code, 200)

        # 统计概览
        stats = client.get("/api/stats/overview").json()
        self.assertIn("vocab_distribution", stats)
        self.assertIn("by_kind", stats)


if __name__ == "__main__":
    unittest.main()
