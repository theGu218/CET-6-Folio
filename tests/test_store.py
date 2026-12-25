"""学习记录持久化：schema 迁移、备份、重置。"""
import json
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import temp_dir
from unittest.mock import patch

from repositories.store import SCHEMA, ProgressStore


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = temp_dir()
        self.path = Path(self.tmp.name) / "progress.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_defaults_and_roundtrip(self):
        store = ProgressStore(self.path)
        self.assertEqual(store.data["schema"], SCHEMA)
        store.word_state("abandon")
        state = store.word_state("abandon")
        state["seen"] = 2
        store.set_word_state("abandon", state)
        store.save()
        again = ProgressStore(self.path)
        self.assertEqual(again.word_state("abandon")["seen"], 2)

    def test_legacy_v2_migration_keeps_data_and_backup(self):
        legacy = {
            "version": 2,
            "settings": {"daily_words": 30, "user_name": "小明"},
            "word_status": {"abandon": {"level": 3, "seen": 4, "correct": 3, "wrong_count": 1,
                                        "needs_review": True}},
            "starred_words": ["abandon"],
            "reading_error_tags": {"q1": "定位错误"},
            "writing": {"w1": {"text": "draft", "updated": "2026-11-01T10:00:00"}},
            "wrong_questions": {"q1": {"prompt": "x"}},
            "activity": {"2026-11-01": {"minutes": 20}},
        }
        self.path.write_text(json.dumps(legacy, ensure_ascii=False), encoding="utf-8")
        store = ProgressStore(self.path)
        self.assertEqual(store.migrated_from, 2)
        self.assertEqual(store.data["schema"], SCHEMA)
        self.assertEqual(store.settings["daily_words"], 30)
        self.assertEqual(store.settings["user_name"], "小明")
        state = store.word_state("abandon")
        self.assertEqual(state["seen"], 4)
        self.assertTrue(state["needs_review"])
        self.assertGreaterEqual(state["stage"], 3)
        self.assertIn("abandon", store.data["starred"])
        self.assertEqual(store.data["error_tags"]["q1"], "定位错误")
        self.assertEqual(store.data["writings"]["w1"]["text"], "draft")
        self.assertEqual(state["reps"], 0)
        self.assertEqual(state["lapses"], 1)
        backup = self.path.with_name("progress_v2_backup.json")
        self.assertTrue(backup.exists())

    def test_v4_upgrade_retains_history_and_existing_schedule(self):
        old = {
            "schema": 4, "settings": {"daily_words": 12, "daily_review_limit": 33},
            "words": {
                "alpha": {"status": "待复习", "seen": 7, "successful_reviews": 6,
                          "correct_days": ["2026-02-01", "2026-02-04"], "wrong_count": 1,
                          "next_review": "2026-02-10", "last_result": True},
                "beta": {"seen": 9, "status": "已掌握", "next_review": "2026-03-01"},
                "gamma": {"seen": 4, "status": "待巩固", "reduced": True, "needs_review": True},
                "delta": {"seen": 3, "interval": 11, "reps": 4, "lapses": 2,
                          "ease": 2.82, "last_rating": "fuzzy", "status": "学习中"},
            },
            "starred": ["alpha"], "reading": {"r": {"attempts": 1}},
            "word_history": {"alpha": [{"chosen": "x"}]}, "wrong_questions": {"q": {"answer": "B"}},
            "error_tags": {"q": "粗心"}, "sessions": [{"score": 2, "total": 3}],
            "activity": {"2026-02-01": {"words": 5}}, "imported_words": [{"word": "custom"}],
            "imported_exams": [{"id": "paper"}], "writings": {"w": {"text": "draft"}},
            "translations": {"t": {"text": "译文"}}, "accumulation": [{"id": "note"}],
            "extra": {"keep": True},
        }
        raw = json.dumps(old, ensure_ascii=False, indent=2).replace("\n", "\r\n").encode()
        self.path.write_bytes(raw)
        store = ProgressStore(self.path)
        self.assertEqual(store.data["schema"], 5)
        self.assertEqual(store.migrated_from, 4)
        self.assertEqual(self.path.with_name("progress_v4_backup.json").read_bytes(), raw)
        for key in old.keys() - {"words", "settings", "schema"}:
            self.assertEqual(store.data[key], old[key], key)
        self.assertEqual(store.settings["daily_review_limit"], 33)
        a = store.word_state("alpha")
        self.assertEqual((a["reps"], a["interval"], a["ease"], a["lapses"]), (2, 2, 2.5, 1))
        self.assertEqual((a["next_review"], a["last_rating"]), ("2026-02-10", "know"))
        self.assertEqual(store.word_state("beta")["status"], "已掌握")
        self.assertEqual(store.word_state("gamma")["status"], "已斩")
        for key, value in old["words"]["delta"].items():
            self.assertEqual(store.word_state("delta")[key], value)
        store.save()
        reopened = ProgressStore(self.path)
        self.assertEqual(reopened.migrated_from, 0)
        self.assertEqual(reopened.data, store.data)

    def test_import_and_startup_share_migration_even_for_empty_new_fields(self):
        data = {"schema": 3, "word_status": {"stale": {"level": 1}},
                "words": {"current": {"seen": 3, "needs_review": True, "last_result": True}},
                "starred": [], "starred_words": ["stale"], "reading_error_tags": {"q": "粗心"}}
        source = self.path.with_name("v3.json")
        source.write_text(json.dumps(data), encoding="utf-8")
        loaded = ProgressStore(source)
        restored = ProgressStore(self.path)
        restored.import_backup(source)
        for store in (loaded, restored):
            self.assertEqual(list(store.word_states()), ["current"])
            self.assertFalse(store.word_state("current")["needs_review"])
            self.assertEqual(store.data["starred"], [])
            self.assertEqual(store.error_tag("q"), "粗心")
            self.assertNotIn("word_status", store.data)

    def test_word_values_are_independent(self):
        store = ProgressStore(self.path)
        first = store.word_state("a")
        store.set_word_state("a", first)
        first["correct_days"].append("2026-10-10")
        self.assertEqual(store.word_state("a")["correct_days"], [])
        self.assertEqual(store.word_state("b")["correct_days"], [])

    def test_activity_streak_and_stats(self):
        store = ProgressStore(self.path)
        store.touch("words", 5)
        store.touch("minutes", 30)
        stats = store.stats()
        self.assertEqual(stats["words_today"], 5)
        self.assertEqual(stats["minutes_today"], 30)
        self.assertEqual(stats["streak"], 1)
        state = store.word_state("alpha")
        state.update({"seen": 2, "status": "已掌握"})
        store.set_word_state("alpha", state)
        self.assertEqual(store.stats()["mastered"], 1)

    def test_legacy_keys_do_not_override_new_data(self):
        """迁移过的文件里可能同时有 words 和旧键 word_status，旧键不能覆盖新数据。"""
        payload = {"schema": 3,
                   "words": {f"new{i}": {"seen": 1, "status": "待复习"} for i in range(5)},
                   "word_status": {"old": {"level": 1}}}
        self.path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        store = ProgressStore(self.path)
        self.assertEqual(len(store.data["words"]), 5)
        store.save()
        saved = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(len(saved["words"]), 5)
        self.assertNotIn("word_status", saved)

    def test_reset_keeps_imported_content(self):
        store = ProgressStore(self.path)
        store.data["imported_words"] = [{"word": "custom", "meaning": "自定义"}]
        store.data["imported_exams"] = [{"id": "imported-1"}]
        store.touch("words", 9)
        store.reset(keep_imported=True)
        self.assertEqual(store.activity_today()["words"], 0)
        self.assertEqual(len(store.data["imported_words"]), 1)
        self.assertEqual(len(store.data["imported_exams"]), 1)

    def test_broken_file_is_kept_aside(self):
        self.path.write_text("{not json", encoding="utf-8")
        store = ProgressStore(self.path)
        self.assertEqual(store.data["schema"], SCHEMA)
        broken = list(self.path.parent.glob("progress_broken_*.json"))
        self.assertTrue(broken)
        with self.assertRaises(ValueError):
            store.export_backup(self.path)
        valid = self.path.with_name("recovery.json")
        valid.write_bytes(b'{"schema":4,"words":{"a":{"seen":10}}}')
        store.import_backup(valid)
        self.assertEqual(broken[0].read_bytes(), b"{not json")
        self.assertEqual(ProgressStore(self.path).word_state("a")["seen"], 10)
        self.assertFalse(store.save_failed)

    def test_malformed_counts_do_not_replace_good_data(self):
        store = ProgressStore(self.path)
        bad = self.path.with_name("invalid.json")
        for invalid in ({"activity": {"2026-12-10": {"minutes": "many"}}},
                        {"settings": {"daily_words": "many"}},
                        {"sessions": [{"score": 5, "total": "10"}]},
                        {"words": {"a": {"next_review": []}}}):
            bad.write_text(json.dumps({"words": {}, **invalid}), encoding="utf8")
            with self.assertRaises(ValueError):
                store.import_backup(bad)

    def test_backup_export_and_import(self):
        store = ProgressStore(self.path)
        store.touch("questions", 3)
        target = Path(self.tmp.name) / "backup.json"
        store.export_backup(target)
        other_path = Path(self.tmp.name) / "other.json"
        other = ProgressStore(other_path)
        other.import_backup(target)
        self.assertEqual(other.activity_today()["questions"], 3)
        self.assertEqual(ProgressStore(other_path).activity_today()["questions"], 3)

    def test_restore_and_reset_each_preserve_previous_progress(self):
        store = ProgressStore(self.path)
        store.touch("words", 7)
        store.save()
        incoming = self.path.with_name("incoming.json")
        incoming.write_text(json.dumps({"schema": 4, "words": {"test": {"seen": 4}}}))
        store.import_backup(incoming)
        before, = self.path.parent.glob("progress_before_import*.json")
        self.assertEqual(ProgressStore(before).activity_today()["words"], 7)
        self.assertEqual(ProgressStore(self.path).word_state("test")["seen"], 4)
        store.reset()
        backup, = self.path.parent.glob("progress_before_reset*.json")
        self.assertEqual(ProgressStore(backup).word_state("test")["seen"], 4)
        self.assertEqual(ProgressStore(self.path).word_states(), {})

    def test_invalid_import_never_changes_progress(self):
        store = ProgressStore(self.path)
        store.touch("words", 7)
        store.save()
        original = self.path.read_bytes()
        incoming = self.path.with_name("invalid.json")
        for bad in ([], {}, {"words": [], "schema": 4}, {"words": {}, "schema": 6},
                    {"words": {"a": {"correct_days": "yesterday"}}},
                    {"words": {"a": {"ease": "x"}}}, {"words": {}, "activity": {"day": []}},
                    {"words": {}, "imported_words": [{}]}, {"words": {}, "settings": []}):
            with self.subTest(payload=bad):
                incoming.write_text(json.dumps(bad), encoding="utf8")
                with self.assertRaises(ValueError):
                    store.import_backup(incoming)
                self.assertEqual(store.activity_today()["words"], 7)
                self.assertEqual(self.path.read_bytes(), original)

    def test_existing_different_backup_is_not_replaced(self):
        backup = self.path.with_name("progress_v4_backup.json")
        backup.write_bytes(b"first")
        raw = b'{"schema":4, "words":{"a":{"seen":10}}}'
        self.path.write_bytes(raw)
        store = ProgressStore(self.path)
        store.save()
        self.assertEqual(backup.read_bytes(), b"first")
        self.assertIn(raw, [p.read_bytes() for p in backup.parent.glob("progress_v4_backup*.json")])

    def test_cannot_overwrite_unreadable_or_newer_data(self):
        for raw in (b'{"schema":99,"words":{}}', b'{"words":', b'{"words":[]}'):
            self.path.write_bytes(raw)
            store = ProgressStore(self.path)
            store.save()
            self.assertTrue(store.save_failed)
            self.assertEqual(self.path.read_bytes(), raw)
        with patch.object(Path, "read_bytes", side_effect=PermissionError):
            store = ProgressStore(self.path)
            store.save()
        self.assertEqual(self.path.read_bytes(), raw)

    def test_failed_backup_blocks_migration_and_reset(self):
        raw = b'{"schema":4,"words":{"a":{"seen":10}}}'
        self.path.write_bytes(raw)
        with patch("repositories.store._backup", side_effect=PermissionError):
            store = ProgressStore(self.path)
            self.assertTrue(store.backup_failed)
            store.save()
            self.assertTrue(store.save_failed)
            self.assertEqual(self.path.read_bytes(), raw)
        store = ProgressStore(self.path)
        with patch("repositories.store._backup", side_effect=PermissionError):
            with self.assertRaises(OSError):
                store.reset()
        self.assertEqual(store.word_state("a")["seen"], 10)
        self.assertEqual(self.path.read_bytes(), raw)

    def test_failed_replace_leaves_disk_and_memory_intact(self):
        store = ProgressStore(self.path)
        store.touch("words", 8)
        store.save()
        raw = self.path.read_bytes()
        with patch("repositories.store._candidates", return_value=[]), patch.object(
                Path, "replace", side_effect=PermissionError):
            with self.assertRaises(OSError):
                store.reset()
        self.assertEqual(self.path.read_bytes(), raw)
        self.assertEqual(store.activity_today()["words"], 8)
        self.assertFalse(list(self.path.parent.glob("*.tmp")))

    def test_stale_instance_cannot_replace_new_progress(self):
        first = ProgressStore(self.path)
        second = ProgressStore(self.path)
        first.toggle_star("first")
        second.toggle_star("second")
        self.assertTrue(second.save_failed)
        self.assertIn("已更新", second.save_error)
        self.assertEqual(ProgressStore(self.path).data["starred"], ["first"])
        with self.assertRaises(OSError):
            second.reset()
        backup = self.path.with_name("other-progress.json")
        second.export_backup(backup)
        self.assertEqual(ProgressStore(backup).data["starred"], ["second"])

    def test_portable_v3_can_move_without_legacy_file(self):
        from repositories import store
        appdata = self.path.parent / "appdata"
        portable = self.path.parent / "data"
        saved = portable / "v3" / "progress.json"
        saved.parent.mkdir(parents=True)
        saved.write_bytes(b'{"schema":5,"words":{}}')
        with patch.object(store, "_candidates", return_value=[appdata, portable, self.path.parent]), \
                patch.object(store, "_DATA_DIR", None):
            self.assertEqual(store.user_data_dir() / "v3" / "progress.json", saved)

    def test_portable_progress_takes_priority_and_does_not_modify_appdata(self):
        appdata = self.path.parent / "appdata"
        portable = self.path.parent / "data"
        fallback = self.path.parent / "fallback"
        appdata.mkdir()
        portable.mkdir()
        old = appdata / "progress.json"
        old.write_bytes(b'{"schema":4,"words":{"desktop":{"seen":5}}}')
        self.path = portable / "progress.json"
        self.path.write_bytes(b'{"schema":4,"words":{"portable":{"seen":3}}}')
        with patch("repositories.store._candidates", return_value=[appdata, portable, fallback]), \
                patch("repositories.store._DATA_DIR", None):
            store = ProgressStore()
            self.assertEqual(store.path, self.path)
            self.assertEqual(store.word_state("portable")["seen"], 3)
            store.save()
        self.assertEqual(json.loads(old.read_bytes())["schema"], 4)
        self.assertFalse((appdata / "progress_v4_backup.json").exists())

    def test_stats_after_upgrading_reduced_and_mastered_words(self):
        old = {"schema": 4, "words": {
            "hidden": {"seen": 5, "reduced": True, "needs_review": True},
            "recheck": {"seen": 8, "status": "已掌握", "next_review": "2020-01-01"},
        }}
        self.path.write_text(json.dumps(old), encoding="utf-8")
        store = ProgressStore(self.path)
        self.assertEqual(store.stats()["wrong_words"], 0)
        self.assertEqual(store.stats()["due"], 1)
        store.set_word_state("recheck", {"seen": 8, "status": "已掌握", "next_review": "2099-01-01"})
        self.assertEqual(store.stats()["due"], 0)

    def test_cross_process_lock_released_after_exit(self):
        from repositories.store import _file_lock
        script = """
from repositories.store import ProgressStore
from pathlib import Path
import sys
store = ProgressStore(Path(sys.argv[1]))
store.toggle_star("child")
print(int(store.save_failed))
"""
        def run_child():
            return subprocess.check_output(
                [sys.executable, "-B", "-c", script, str(self.path.resolve())],
                cwd=Path(__file__).resolve().parents[1], timeout=10,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).strip()
        with _file_lock(self.path):
            self.assertEqual(run_child(), b"1")
            self.assertFalse(self.path.exists())
        self.assertEqual(run_child(), b"0")
        self.assertTrue(ProgressStore(self.path).is_starred("child"))

    def test_parallel_answers_and_activity_are_not_lost(self):
        from services.vocabulary_service import VocabularyService
        store = ProgressStore(self.path)
        vocab = VocabularyService([{"word": "word"}], store)

        def study(i):
            if i % 2:
                vocab.rate("word", "forget")
            else:
                store.record_answer("q", "prompt", "A", "B", False, "阅读")

        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(study, range(40)))
        self.assertFalse(store.save_failed)
        again = ProgressStore(self.path)
        self.assertEqual(again.activity_today()["questions"], 20)
        self.assertEqual(again.activity_today()["new_words"], 1)
        self.assertEqual(again.word_state("word")["wrong_count"], 20)
        self.assertEqual(again.data["wrong_questions"]["q"]["wrong_count"], 20)
        self.assertEqual(again.data, store.data)


    def test_legacy_cet6coach_v3_migrates_into_cet6folio_without_removing_old(self):
        from repositories import store
        old_v3 = self.path.parent / store.LEGACY_APP_NAME / "v3" / "progress.json"
        old_v3.parent.mkdir(parents=True)
        payload = b'{"schema":5,"words":{"abandon":{"seen":2}},"starred":["abandon"]}'
        old_v3.write_bytes(payload)
        new_dir = self.path.parent / store.APP_NAME
        portable = self.path.parent / "data"
        with patch.object(store, "_candidates", return_value=[new_dir, portable, self.path.parent]), \
                patch.object(store, "_DATA_DIR", None):
            chosen = store.user_data_dir()
        self.assertEqual(chosen, new_dir)
        self.assertEqual((new_dir / "v3" / "progress.json").read_bytes(), payload)
        self.assertTrue(old_v3.is_file())

    def test_existing_cet6folio_progress_is_not_overwritten_by_legacy_dir(self):
        from repositories import store
        old_v3 = self.path.parent / store.LEGACY_APP_NAME / "v3" / "progress.json"
        old_v3.parent.mkdir(parents=True)
        old_v3.write_bytes(b'{"schema":5,"words":{"old":{"seen":1}}}')
        new_dir = self.path.parent / store.APP_NAME
        new_v3 = new_dir / "v3" / "progress.json"
        new_v3.parent.mkdir(parents=True)
        new_payload = b'{"schema":5,"words":{"new":{"seen":4}}}'
        new_v3.write_bytes(new_payload)
        portable = self.path.parent / "data"
        with patch.object(store, "_candidates", return_value=[new_dir, portable, self.path.parent]), \
                patch.object(store, "_DATA_DIR", None):
            store.user_data_dir()
        self.assertEqual(new_v3.read_bytes(), new_payload)


if __name__ == "__main__":
    unittest.main()
