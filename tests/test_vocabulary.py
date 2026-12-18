"""词汇复习规则：队列优先级、阶段解锁、间隔复习、掌握判定。"""
import json
import random
import sys
import unittest
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import temp_dir

from repositories.store import ProgressStore
from services.vocabulary_service import INTERVALS, VocabularyService

WORDS = [
    {"word": "abandon", "phonetic": "əˈbændən", "pos": "v.", "meaning": "放弃", "short_meaning": "放弃",
     "tier": "高频核心", "example": "They had to abandon the project.", "example_zh": "他们不得不放弃这个项目。"},
    {"word": "abolish", "pos": "v.", "meaning": "废除", "short_meaning": "废除", "tier": "高频核心",
     "example": "The law was abolished.", "example_zh": "那条法律被废除了。"},
    {"word": "abstract", "pos": "adj.", "meaning": "抽象的", "short_meaning": "抽象的", "tier": "六级拓展"},
    {"word": "absurd", "pos": "adj.", "meaning": "荒谬的", "short_meaning": "荒谬的", "tier": "六级拓展"},
    {"word": "abundant", "pos": "adj.", "meaning": "丰富的", "short_meaning": "丰富的", "tier": "基础回顾"},
    {"word": "abuse", "pos": "v.", "meaning": "滥用", "short_meaning": "滥用", "tier": "高频核心"},
]


class VocabularyServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = temp_dir()
        self.store = ProgressStore(Path(self.tmp.name) / "progress.json")
        self.service = VocabularyService(WORDS, self.store)

    def tearDown(self):
        self.tmp.cleanup()

    def test_queue_order_wrong_then_due_then_new(self):
        wrong = self.store.word_state("abandon")
        wrong.update({"seen": 2, "needs_review": True, "next_review": date.today().isoformat()})
        self.store.set_word_state("abandon", wrong)
        due = self.store.word_state("abuse")
        due.update({"seen": 1, "next_review": date.today().isoformat()})
        self.store.set_word_state("abuse", due)
        queue = self.service.daily_queue()
        words = [item["word"] for item in queue]
        self.assertEqual(words[0], "abandon")
        self.assertEqual(words[1], "abuse")
        self.assertTrue(set(words[2:]))

    def test_stage_unlocks_question_modes(self):
        self.assertEqual(self.service.next_mode("absurd"), "en_zh")
        state = self.store.word_state("absurd")
        state["stage"] = 1
        self.store.set_word_state("absurd", state)
        self.assertEqual(self.service.next_mode("absurd"), "zh_en")
        state = self.store.word_state("abandon")
        state["stage"] = 2  # abandon 有例句 → 进入语境
        self.store.set_word_state("abandon", state)
        self.assertEqual(self.service.next_mode("abandon"), "context")

    def test_question_has_four_unique_options_and_matching_answer(self):
        question = self.service.make_question(WORDS[0], "en_zh")
        self.assertEqual(len(question["options"]), 4)
        self.assertEqual(len(set(question["options"])), 4)
        self.assertEqual(question["options"][question["answer"]], question["correct"])
        zh_en = self.service.make_question(WORDS[0], "zh_en")
        self.assertIn("abandon", zh_en["options"])
        self.assertEqual(zh_en["options"][zh_en["answer"]], "abandon")

    def test_context_question_blanks_the_word(self):
        question = self.service.make_question(WORDS[0], "context")
        self.assertNotIn("abandon", question["prompt"].lower())
        self.assertIn("______", question["prompt"])

    def test_interval_grows_on_correct_answers(self):
        for day_index in range(3):
            day = (date.today() + timedelta(days=day_index)).isoformat()
            self.service.record("abuse", "en_zh", True, "滥用", on_date=day)
        state = self.store.word_state("abuse")
        self.assertGreaterEqual(state["successful_reviews"], 3)
        # 第 3 次答对用第 3 档间隔（4 天），最后一次作答在 2 天后
        expected = (date.today() + timedelta(days=2 + INTERVALS[2])).isoformat()
        self.assertEqual(state["next_review"], expected)
        self.assertEqual(state["status"], "待复习")

    def test_mastery_is_independent_of_examples(self):
        for word in ("abuse", "abandon"):
            day = "2026-12-01"
            for count, interval in enumerate((1, 2, 4, 11, 31, 60, 60), 1):
                state = self.service.record(word, "en_zh", True, "", on_date=day)
                self.assertEqual(state["status"], "已掌握" if count >= 5 else "待复习")
                self.assertEqual((state["interval"], state["reps"]), (interval, count))
                day = (date.fromisoformat(day) + timedelta(days=interval)).isoformat()
                self.assertEqual(state["next_review"], day)
            self.assertEqual(state["ease"], 3.0)

    def test_same_day_cannot_accelerate_mastery(self):
        # 同一天连续答对：不能掌握
        for _ in range(5):
            self.service.record("abuse", "en_zh", True, "滥用")
        self.assertNotEqual(self.store.word_state("abuse")["status"], "已掌握")
        self.assertFalse(self.store.word_state("abuse")["context_passed"])
        self.assertEqual(self.store.word_state("abuse")["successful_reviews"], 1)
        self.assertEqual(self.store.activity_today()["new_words"], 1)
        self.assertEqual(self.store.activity_today()["reviews"], 0)

    def test_rating_and_choices_share_one_schedule(self):
        today = date.today()
        tomorrow = (today + timedelta(days=1)).isoformat()
        self.service.rate("abuse", "know")
        result = self.service.record("abuse", "zh_en", True, "abuse")
        self.assertEqual((result["reps"], result["next_review"]), (1, tomorrow))
        result = self.service.rate("abuse", "forget")
        self.assertEqual((result["reps"], result["lapses"], result["needs_review"]), (0, 1, True))
        self.assertEqual(result["next_review"], today.isoformat())
        result = self.service.rate("abuse", "know")
        self.assertFalse(result["needs_review"])
        self.assertEqual((result["interval"], result["reps"], result["next_review"]), (1, 0, tomorrow))
        self.assertEqual(result["wrong_count"], 1)
        self.assertEqual(self.store.word_state("abandon")["correct_days"], [])
        self.assertEqual(self.store.word_state("abandon")["mode_stats"], {})

    def test_fuzzy_brings_review_forward_without_erasing_history(self):
        self.store.set_word_state("abuse", dict(seen=9, interval=30, reps=5, ease=2.6,
                                               status="已掌握", correct_days=["2026-10-05"]))
        result = self.service.rate("abuse", "fuzzy", on_date="2026-12-31")
        self.assertEqual((result["interval"], result["next_review"]), (18, "2027-01-01"))
        self.assertEqual(result["status"], "学习中")
        self.assertEqual(result["correct_days"], ["2026-10-05"])
        self.assertAlmostEqual(result["ease"], 2.45)
        self.assertEqual(self.service.rate("abuse", "know", on_date="2026-12-31")["interval"], 18)
        for _ in range(8):
            result = self.service.rate("abuse", "forget", on_date="2027-01-01")
        self.assertEqual(result["ease"], 1.3)

    def test_invalid_rating_is_not_recorded(self):
        before = json.dumps(self.store.data)
        with self.assertRaises(ValueError):
            self.service.rate("abuse", "maybe")
        with self.assertRaises(ValueError):
            self.service.rate("not-in-dictionary", "know")
        self.assertEqual(json.dumps(self.store.data), before)

    def test_wrong_answer_enters_review_same_day_and_keeps_history(self):
        self.service.record("abstract", "zh_en", False, "abstract")
        state = self.store.word_state("abstract")
        self.assertTrue(state["needs_review"])
        self.assertEqual(state["next_review"], date.today().isoformat())
        self.assertEqual(state["wrong_count"], 1)
        self.assertIn("abstract", self.service.wrong_words()[0]["word"])
        self.assertIn("abstract", self.store.data["word_history"])

    def test_reduced_word_leaves_new_queue_but_stays_searchable(self):
        self.service.set_reduced("abundant", True)
        new_words = [item["word"] for item in self.service.new_words(10)]
        self.assertNotIn("abundant", new_words)
        found = [item for item in self.service.words if item["word"] == "abundant"]
        self.assertTrue(found)

    def test_reduced_word_leaves_all_queues_and_restores_progress(self):
        self.service.toggle_star("abuse")
        self.service.rate("abuse", "forget")
        before = self.service.state("abuse")
        self.service.set_reduced("abuse")
        self.assertEqual(self.service.state("abuse")["status"], "已斩")
        self.assertEqual(self.service.summary()["wrong"], 0)
        self.assertTrue(self.store.is_starred("abuse"))
        for mode in ("daily", "wrong", "star", "new", "review"):
            self.assertNotIn(WORDS[-1], self.service.queue(mode))
        other = VocabularyService(WORDS, ProgressStore(self.store.path))
        other.set_reduced("abuse", False)
        self.assertEqual(other.state("abuse"), before)
        self.assertEqual(other.queue("wrong"), [WORDS[-1]])

    def test_undo_new_word_restores_queue_and_preserves_other_activity(self):
        session = self.service.start_session()
        queue = list(session.pending)
        word = session.current["word"]
        session.rate("forget")
        self.service.toggle_star(word)
        self.store.touch("questions", 3)
        session.undo()
        self.assertEqual(session.pending, queue)
        self.assertEqual(session.repeats, {})
        saved = ProgressStore(self.store.path)
        self.assertNotIn(word, saved.word_states())
        self.assertNotIn(word, saved.data["word_history"])
        self.assertTrue(saved.is_starred(word))
        self.assertEqual(saved.activity_today()["questions"], 3)
        self.assertEqual(saved.activity_today()["new_words"], 0)
        self.assertEqual(saved.activity_today()["words"], 0)
        with self.assertRaises(ValueError):
            session.undo()

    def test_undo_keeps_only_one_step_and_restores_full_error_history(self):
        self.service.rate("abandon", "know")
        old_token = self.service.undo_token
        self.store.data["word_history"]["abandon"] = [{"date": str(i)} for i in range(20)]
        before = deepcopy(self.store.data)
        self.service.record("abandon", "zh_en", False, "abuse")
        with self.assertRaises(ValueError):
            self.service.undo(old_token)
        self.service.undo()
        self.assertEqual(self.store.data, before)
        self.assertIsNone(self.service.undo_token)

    def test_undo_reduce_at_end_of_round_and_reject_stale_undo(self):
        self.store.settings["daily_words"] = 1
        session = self.service.start_session()
        word = session.current["word"]
        session.reduce()
        self.assertIsNone(session.current)
        session.undo()
        self.assertEqual(session.current["word"], word)
        self.assertNotIn(word, self.store.word_states())
        session.rate("know")
        self.service.rate("abuse", "fuzzy")
        with self.assertRaises(ValueError):
            session.undo()
        self.assertIsNone(session.current)

    def test_active_session_skips_a_word_reduced_in_the_dictionary(self):
        session = self.service.start_session()
        word = session.current["word"]
        following = session.pending[1]
        self.service.set_reduced(word)
        self.assertEqual(session.current, following)

    def test_no_undo_after_replacing_progress(self):
        self.service.rate("abuse", "forget")
        self.store.data = deepcopy(self.store.data)
        with self.assertRaises(ValueError):
            self.service.undo()

    def test_new_words_follow_tier_order(self):
        words = [item["word"] for item in self.service.new_words(5)]
        tiers = [self.service.item(word)["tier"] for word in words]
        order = {"高频核心": 0, "基础回顾": 1, "六级拓展": 2}
        self.assertEqual(tiers, sorted(tiers, key=lambda t: order[t]))

    def test_intervals_are_configured_as_designed(self):
        self.assertEqual(INTERVALS[0], 1)
        self.assertIn(7, INTERVALS)
        self.assertIn(15, INTERVALS)

    def test_correct_answer_clears_wrong_marker(self):
        self.service.record("abandon", "en_zh", False, "放弃")
        self.assertTrue(self.store.word_state("abandon")["needs_review"])
        self.service.record("abandon", "en_zh", True, "放弃")
        state = self.store.word_state("abandon")
        self.assertFalse(state["needs_review"])       # 答对即退出错词队列
        self.assertEqual(state["wrong_count"], 1)      # 但历史错误次数保留
        self.assertNotIn("abandon", [item["word"] for item in self.service.wrong_words()])

    def test_wrong_words_sorted_by_latest_mistake(self):
        self.service.record("abuse", "en_zh", False, "x", on_date="2026-11-01")
        self.service.record("abandon", "en_zh", False, "x", on_date="2026-11-05")
        words = [item["word"] for item in self.service.wrong_words()]
        self.assertEqual(words[0], "abandon")          # 最近错的排最前
        self.assertEqual(words[1], "abuse")

    def test_daily_queue_caps_review_volume(self):
        words = [{"word": f"w{i}", "pos": "v.", "meaning": f"m{i}", "short_meaning": f"m{i}",
                  "tier": "高频核心"} for i in range(80)]
        store = ProgressStore(Path(self.tmp.name) / "cap.json")
        service = VocabularyService(words, store)
        for item in words:
            state = store.word_state(item["word"])
            state.update({"seen": 1, "next_review": "2026-01-01"})
            store.set_word_state(item["word"], state)
        store.settings["daily_review_limit"] = 60
        queue = service.daily_queue()
        self.assertEqual(len(queue), 60)               # 复习部分封顶，不再无上限叠加

    def test_new_words_are_shuffled_within_tier(self):
        first_words = set()
        for seed in range(20):
            picked = self.service.new_words(1, rng=random.Random(seed))
            first_words.add(picked[0]["word"])
        self.assertGreater(len(first_words), 1)        # 不再固定按字母序出第一个

    def test_daily_limits_survive_restarts_and_repeat_answers(self):
        self.store.settings.update(daily_review_limit=1, daily_words=1)
        for word in ("abandon", "abstract"):
            self.store.set_word_state(word, {"seen": 1, "next_review": "2020-01-01"})
        due, new = self.service.daily_queue()
        self.service.rate(due["word"], "know")
        self.service.rate(due["word"], "know")
        self.service.rate(new["word"], "know")
        other = VocabularyService(WORDS, ProgressStore(self.store.path))
        self.assertEqual(other.daily_queue(), [])
        self.assertEqual(other.queue("new"), [])
        self.assertEqual(other.queue("review"), [])
        self.assertEqual(other.summary()["reviews_today"], 1)

    def test_queue_modes_and_frequency_order(self):
        words = [dict(item, exam_freq=i) for i, item in enumerate(WORDS)]
        service = VocabularyService(words, self.store)
        self.store.settings.update(new_word_order="exam_freq", daily_words=1)
        self.assertEqual(service.queue("new"), [words[-1]])
        service.rate("abandon", "forget")
        service.toggle_star("abstract")
        self.assertEqual(service.queue("wrong"), [words[0]])
        self.assertEqual(service.queue("star"), [words[2]])
        self.assertEqual(service.queue("daily"), [words[0]])
        with self.assertRaises(ValueError):
            service.queue("typo")

    def test_duplicate_import_cannot_consume_two_slots(self):
        service = VocabularyService(WORDS + [dict(WORDS[0], word="Abandon")], self.store)
        self.assertEqual(len(service.daily_queue()), len(WORDS))
        service.rate("ABANDON", "forget")
        self.assertEqual(service.queue("review"), [WORDS[0]])

    def test_session_spaces_out_missed_words(self):
        words = [dict(word=f"test{i}", tier="高频核心") for i in range(12)]
        for rating, low, high in (("forget", 2, 3), ("fuzzy", 5, 8)):
            store = ProgressStore(Path(self.tmp.name) / f"{rating}.json")
            session = VocabularyService(words, store).start_session("new", random.Random(7))
            target = session.current
            session.rate(rating)
            gap = 0
            while session.current != target:
                session.rate("know")
                gap += 1
            self.assertTrue(low <= gap <= high)
            session.rate("know")
            self.assertFalse(store.word_state(target["word"])["needs_review"])

    def test_last_word_cannot_loop_forever(self):
        self.store.settings["daily_words"] = 1
        session = self.service.start_session()
        target = session.current
        for _ in range(4):
            self.assertEqual(session.current, target)
            session.rate("forget")
        self.assertIsNone(session.current)
        self.assertEqual(self.service.queue("wrong"), [target])
        self.assertEqual(self.store.activity_today()["new_words"], 1)
        with self.assertRaises(ValueError):
            session.rate("know")

    def test_zh_en_falls_back_when_prompt_leaks_answer(self):
        words = [{"word": "apparatus", "pos": "n.", "meaning": "器械，设备",
                  "short_meaning": "apparatus", "tier": "高频核心"}]
        service = VocabularyService(words, self.store)
        question = service.make_question(words[0], "zh_en")
        self.assertEqual(question["mode"], "en_zh")   # 题干混入答案时降级，避免直接送答案

    def test_migration_clears_stale_wrong_marker(self):
        path = Path(self.tmp.name) / "progress.json"
        path.write_text(json.dumps({
            "schema": 3,
            "settings": {"daily_words": 20},
            "words": {"abandon": {"seen": 3, "needs_review": True, "last_result": True,
                                  "wrong_count": 1, "next_review": "2026-11-20"}},
        }), encoding="utf-8")
        store = ProgressStore(path)
        self.assertFalse(store.word_state("abandon")["needs_review"])
        self.assertTrue((Path(self.tmp.name) / "progress_v3_backup.json").exists())


if __name__ == "__main__":
    unittest.main()
