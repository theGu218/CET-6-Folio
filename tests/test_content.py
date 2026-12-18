"""内容完整性：词库、真题、解析、作文/翻译题库。"""
import json
import re
import unittest
from pathlib import Path
from unittest.mock import patch

import content
from tools.fix_vocabulary import clean_word

ROOT = Path(__file__).resolve().parent.parent


class ContentTests(unittest.TestCase):
    def test_exam_word_forms_and_sentences(self):
        from tools.enrich_vocab_from_exams import form_index, sentences
        forms = form_index([dict(word=w, pos=p) for w, p in [
            ("hop", "v."), ("implement", "v."), ("policy", "n."), ("large", "adj."),
            ("admit", "v."), ("conclude", "v."), ("given", "adj."), ("give", "v.")]])
        for form, base in [("implementing", "implement"), ("policies", "policy"),
                           ("larger", "large"), ("admitted", "admit"), ("hopping", "hop"),
                           ("concluded", "conclude"), ("given", "given")]:
            self.assertEqual(forms[form], base)
        for token in ("implementation", "hoping", "policying", "reinvented"):
            self.assertNotIn(token, forms)
        first = "Dr. Jones works in the U.S. education system."
        self.assertEqual(list(sentences(first + " Why?")), [first, "Why?"])
        question = "When someone asks 'why?' we explain."
        self.assertEqual(list(sentences(question)), [question])

    def test_counts_use_restored_text_and_distinct_papers(self):
        from tools.enrich_vocab_from_exams import build_index
        words = [dict(word="implement", pos="v."), dict(word="tan", pos="v.")]
        cloze = dict(id="c", passage="They {26} it. Implementation takes time.",
                     wordbank=[dict(letter="B", word="implemented")],
                     blanks=[dict(num=26, answer="B", word="implemented")])
        matching = dict(id="2024-12-1-matching", paragraphs=[
            dict(text="Tan can implement it and implement it again.")])
        exam = dict(id="a", label="A", cloze=cloze, matching=matching, careful=[])
        index = build_index(words, [exam, dict(exam, id="b", label="B")])
        self.assertNotIn("tan", index)
        item = index["implement"]
        self.assertEqual((item["exam_freq"], item["exam_count"]), (6, 2))
        self.assertEqual(len(item["exam_examples"]), 2)
        self.assertIn("They implemented it.", [x["sentence"] for x in item["exam_examples"]])
        self.assertIn("{26}", cloze["passage"])

    def test_old_packages_without_index_can_load_vocabulary(self):
        raw = [{"word": "test", "example": "A test."}]
        with patch.object(content, "_load", side_effect=lambda name: raw if name == "vocabulary.json" else []):
            item, = content.vocabulary()
        self.assertEqual(item["exam_examples"], [])
        self.assertEqual(item["exam_freq"], 0)
        self.assertEqual(item["example"], "A test.")
        self.assertNotIn("exam_freq", raw[0])

    def test_exam_index_matches_source(self):
        from tools.enrich_vocab_from_exams import build_index, passages
        exams = content.reading()
        raw = json.loads((ROOT / "content/vocabulary.json").read_text(encoding="utf-8"))
        index = build_index(raw, exams)
        self.assertEqual(index, json.loads((ROOT / "content/vocab_exam_index.json").read_text(encoding="utf-8")))
        bodies = {(e["id"], pid): paragraphs for e in exams for pid, _, paragraphs in passages(e)}
        self.assertEqual(len(bodies), 72)
        self.assertGreater(len(index), 800)
        for word, data in index.items():
            self.assertGreaterEqual(data["exam_freq"], data["exam_count"])
            self.assertTrue(1 <= data["exam_count"] <= len(exams))
            examples = data["exam_examples"]
            self.assertTrue(1 <= len(examples) <= 3, word)
            self.assertEqual(len({x["sentence"] for x in examples}), len(examples))
            for x in examples:
                source = bodies[x["exam_id"], x["passage_id"]][x["paragraph"] - 1]
                self.assertIn(x["sentence"], source)
                self.assertNotRegex(x["sentence"], r"\{\d+\}")
                self.assertRegex(x["sentence"], r"(?<![A-Za-z])" + re.escape(x["matched_word"]) + r"(?![A-Za-z])")
        for original, item in zip(raw, content.vocabulary(), strict=True):
            self.assertEqual({k: item[k] for k in original}, original)
            data = index.get(item["word"], dict(exam_freq=0, exam_count=0, exam_notes=[], exam_examples=[]))
            self.assertEqual({k: item[k] for k in data}, data)

    def test_vocabulary_cleanup_is_stable(self):
        words = content.vocabulary()
        self.assertEqual(len(words), 2163)
        for number, item in enumerate(words, 1):
            self.assertEqual(item["id"], f"cet6-{number:04d}")
            self.assertNotRegex(item["short_meaning"], r"\s|\d")
            self.assertEqual(clean_word(item.copy()), item, item["word"])

    def test_cleanup_preserves_senses_and_idioms(self):
        cases = [
            ("abolish", "n. v.", "废除，消除 废除，取消", "废除，消除，取消"),
            ("abrupt", "adj.", "突然的，出其 不意的", "突然的，出其不意的"),
            ("abstract", "adj. n.", "抽象的 摘要，概括", "抽象的；摘要，概括"),
            ("species", "n.", "物种；种类", "物种；种类"),
        ]
        for word, pos, raw, expected in cases:
            entry = clean_word(dict(word=word, pos=pos, meaning=raw + " ｜ in brief简而言之",
                                    short_meaning=raw))
            self.assertEqual(entry["short_meaning"], expected)
            self.assertTrue(entry["meaning"].endswith(" ｜ in brief简而言之"))

    def test_vocabulary_layers_and_fields(self):
        words = content.vocabulary()
        self.assertGreaterEqual(len(words), 2000)
        self.assertEqual(len({word["word"].lower() for word in words}), len(words))
        tiers = {word.get("tier") for word in words}
        self.assertTrue({"高频核心", "基础回顾", "六级拓展"} <= tiers)
        for word in words[:200]:
            self.assertTrue(word["word"] and word["meaning"] and word["short_meaning"])

    def test_vocabulary_meanings_are_clean(self):
        """选项直接取自 short_meaning，不能带 & / 音标 / 习语分隔符 / 序号。"""
        bad = []
        for word in content.vocabulary():
            short = word["short_meaning"]
            if re.search(r"[&\[\]]|h·|\|\||\s\d+[\.、]", short):
                bad.append((word["word"], short))
            if re.search(r"[A-Za-z]", short):      # 释义里不该残留英文/语法标记
                bad.append((word["word"], "en:" + short))
            if not short.strip():
                bad.append((word["word"], "<empty>"))
            if re.search(r"[:']", word.get("phonetic", "")):
                bad.append((word["word"], "phonetic:" + word["phonetic"]))
        self.assertEqual(bad, [], f"词库仍有脏数据：{bad[:5]}")

    def test_reading_exams_integrity(self):
        exams = content.reading()
        self.assertGreaterEqual(len(exams), 18)
        for exam in exams:
            self.assertTrue(exam["id"])
            self.assertTrue(exam["label"])
            cloze = exam["cloze"]
            self.assertEqual(len(cloze["wordbank"]), 15)
            self.assertEqual(len({entry["letter"] for entry in cloze["wordbank"]}), 15)
            self.assertEqual(len(cloze["blanks"]), 10)
            for blank in cloze["blanks"]:
                self.assertIn(f"{{{blank['num']}}}", cloze["passage"])
                self.assertTrue(blank["answer"])
            matching = exam["matching"]
            labels = {paragraph["label"] for paragraph in matching["paragraphs"]}
            self.assertEqual(len(matching["statements"]), 10)
            if matching.get("complete", True):
                for statement in matching["statements"]:
                    self.assertIn(statement["answer"], labels)
            else:
                self.assertTrue(matching.get("issue"), "不完整的题组必须写明原因")
            self.assertEqual(len(exam["careful"]), 2)
            for passage in exam["careful"]:
                self.assertEqual(len(passage["questions"]), 5)
                for question in passage["questions"]:
                    self.assertEqual(len(question["options"]), 4)
                    self.assertIn(question["answer"], ("A", "B", "C", "D"))

    def test_scraped_exams_have_complete_sections(self):
        exams = {exam["id"]: exam for exam in content.reading()}
        for exam_id in ("2024-06-1", "2024-12-3", "2025-06-2", "2025-12-3"):
            self.assertIn(exam_id, exams)
            exam = exams[exam_id]
            self.assertEqual(len(exam["cloze"]["blanks"]), 10)
            self.assertTrue(all(blank["answer"] for blank in exam["cloze"]["blanks"]))
            self.assertEqual(len(exam["matching"]["statements"]), 10)
            labels = {paragraph["label"] for paragraph in exam["matching"]["paragraphs"]}
            for statement in exam["matching"]["statements"]:
                self.assertIn(statement["answer"], labels)
            self.assertEqual(len(exam["careful"]), 2)
            for passage in exam["careful"]:
                self.assertEqual(len(passage["questions"]), 5)
                self.assertGreaterEqual(len(passage["paragraphs"]), 4)

    def test_analyses_are_structurally_complete_and_quote_original(self):
        folder = ROOT / "content" / "analyses"
        files = sorted(folder.glob("*.json")) if folder.exists() else []
        self.assertTrue(files, "至少应有一套真题解析")
        exams = {exam["id"]: exam for exam in content.reading()}
        for path in files:
            payload = json.loads(path.read_text(encoding="utf-8"))
            exam = exams.get(payload["exam"])
            self.assertIsNotNone(exam, f"{path.name} 对应的真题不存在")
            self.assertEqual(len(payload["cloze"]["blanks"]), 10)
            self.assertEqual(len(payload["matching"]["statements"]), 10)
            total = sum(len(passage["questions"]) for passage in payload["careful"].values())
            self.assertEqual(total, 10)
            passage_text = exam["cloze"]["passage"]
            for blank in payload["cloze"]["blanks"].values():
                self.assertTrue(blank["explanation"])
                self.assertIn(blank["evidence"][:40], passage_text.replace("\n", " "))
            for passage in exam["careful"]:
                extra = payload["careful"][passage["id"]]
                body = " ".join(passage["paragraphs"])
                for question in extra["questions"].values():
                    self.assertTrue(question["explanation"])
                    quote = question["evidence_quote"].replace("\n", " ")
                    self.assertIn(quote[:40], body.replace("\n", " "), "原文定位必须是逐字片段")
                    self.assertTrue(question["distractors"])
            for statement in payload["matching"]["statements"].values():
                self.assertTrue(statement["explanation"])

    def test_answer_fixes_are_recorded(self):
        exams = content.reading()
        corrected = [question for exam in exams for passage in exam["careful"]
                     for question in passage["questions"] if question.get("original_answer")]
        self.assertTrue(corrected, "答案文件已知有误，应留下修正记录")
        for exam in exams:
            for passage in exam["careful"]:
                for question in passage["questions"]:
                    if question.get("original_answer"):
                        self.assertNotEqual(question["original_answer"], question["answer"])
                        self.assertIn(question["answer"], ("A", "B", "C", "D"))

    def test_writing_and_translation_tasks(self):
        writing = content.writing()
        translation = content.translation()
        self.assertGreaterEqual(len(writing), 20)
        self.assertGreaterEqual(len(translation), 50)
        for item in writing[:40]:
            self.assertTrue(item["id"] and item["label"])
            self.assertTrue(item["directions"])
            self.assertGreaterEqual(item["minutes"], 30)
        for item in translation[:40]:
            self.assertTrue(item["chinese"])
            self.assertGreaterEqual(len(item["chinese"]), 40)


if __name__ == "__main__":
    unittest.main()
