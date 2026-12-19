"""从已核对的阅读正文离线建立词汇索引。运行 python tools/enrich_vocab_from_exams.py。

exam_freq 计正文中整词出现的次数，exam_count 计不同套数。解析只提供搭配，
不计入词频。选词填空在内存中还原，其他原文（包括行内注释）保持原样。
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

import content
from content.word_forms import EXCLUDE, TOKEN, form_index, passages

END = re.compile(r"""[.!?]+["'”’)]*(?=\s|$)(?!\s+[a-z])""")
ABBREVIATION = re.compile(r"(?:\b(?:Dr|Mr|Mrs|Ms|Prof|Jr|St|vs|e\.g|i\.e)|\b[A-Z])\.$")


def sentences(paragraph):
    start = 0
    for end in END.finditer(paragraph):
        part = paragraph[start:end.end()].strip()
        if ABBREVIATION.search(part) or part.endswith(("a.m.", "p.m.")):
            continue
        yield part
        start = end.end()
    if tail := paragraph[start:].strip():
        yield tail


def pick_examples(examples):
    # 优先选无中文提示、句长适中、语句完整的原句，同一句只保存一次。
    def rank(x):
        s = x["sentence"]
        return (bool(re.search("[一-龥]", s)), not END.search(s),
                not 60 <= len(s) <= 180, abs(len(s) - 110))

    return sorted(examples.values(), key=rank)[:3]


def build_index(words, exams):
    forms = form_index(words)
    freq = defaultdict(int)
    papers = defaultdict(set)
    examples = defaultdict(dict)
    notes = defaultdict(list)
    for exam in exams:
        for pid, section, paragraphs in passages(exam):
            for number, paragraph in enumerate(paragraphs, 1):
                for sentence in sentences(paragraph):
                    for token in TOKEN.findall(sentence):
                        word = forms.get(token.lower())
                        if not word or token == EXCLUDE.get(pid):
                            continue
                        freq[word] += 1
                        papers[word].add(exam["id"])
                        examples[word].setdefault(sentence, dict(
                            sentence=sentence, matched_word=token, exam_id=exam["id"],
                            exam_label=exam["label"], section=section, passage_id=pid,
                            paragraph=number))
        for passage in exam["careful"]:
            for entry in passage["vocabulary"]:
                # 仅按解析的词头关联，不给笔记里偶然提到的单词附加该笔记。
                head = entry["word"].lower().split()[0]
                word = forms.get(head)
                note = entry.get("note", "").strip()
                if word and note and note not in notes[word]:
                    notes[word].append(note)
    return {word: dict(exam_freq=freq[word], exam_count=len(papers[word]),
                       exam_examples=pick_examples(examples[word]), exam_notes=notes[word])
            for word in sorted(freq)}


def main():
    words = json.loads((ROOT / "content/vocabulary.json").read_text(encoding="utf-8"))
    exams = content.reading()
    index = build_index(words, exams)
    path = ROOT / "content/vocab_exam_index.json"
    path.write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(exams)} 套，命中 {len(index)}/{len(words)} 词，"
          f"原句 {sum(len(x['exam_examples']) for x in index.values())} 条，"
          f"搭配笔记 {sum(len(x['exam_notes']) for x in index.values())} 条")


if __name__ == "__main__":
    main()
