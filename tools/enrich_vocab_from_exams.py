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

TOKEN = re.compile(r"(?<![A-Za-z0-9])(?:air-condition[a-z]*|[a-z]+)(?![A-Za-z0-9])", re.I | re.ASCII)
# 仅排除已逐句核实的人名、缩写，保留同篇中小写的普通词义。
EXCLUDE = {
    "2023-12-1-careful-2": "WEIRD",
    "2024-06-1-matching": "Ward",
    "2024-06-3-matching": "Cliff",
    "2024-12-1-matching": "Tan",
    "2025-12-3-matching": "Peak",
}
END = re.compile(r"""[.!?]+["'”’)]*(?=\s|$)(?!\s+[a-z])""")
ABBREVIATION = re.compile(r"(?:\b(?:Dr|Mr|Mrs|Ms|Prof|Jr|St|vs|e\.g|i\.e)|\b[A-Z])\.$")
DOUBLE = set("""admit blur bug commit compel confer dim drag dub embed equip expel
flap flip format grin grip handicap hop hug hum incur jog kidnap occur omit overlap
patrol propel rap rebel recur repel rip rot scan shrug sip skip slap slot span stab
stun submit swap tan transmit tug""".split())
IRREGULAR = {
    "bleed": "bled", "breed": "bred", "cast": "cast", "cling": "clung",
    "dwell": "dwelt", "fling": "flung", "give": "gave given", "overhear": "overheard",
    "overthrow": "overthrew overthrown", "repay": "repaid", "shrink": "shrank shrunk",
    "spoil": "spoilt", "string": "strung", "undergo": "underwent undergone",
    "uphold": "upheld", "withdraw": "withdrew withdrawn", "withhold": "withheld",
    "analysis": "analyses", "basis": "bases", "criterion": "criteria", "crisis": "crises",
    "phenomenon": "phenomena", "stimulus": "stimuli", "appendix": "appendices",
}


def inflections(word, pos):
    """从词库正向生成常见词形，避免把 hoping 之类的词错误还原成 hop。"""
    yield from IRREGULAR.get(word, "").split()
    verb = "v." in pos or "vt." in pos
    consonant_y = bool(re.search("[^aeiou]y$", word))
    stem = word + word[-1] if word in DOUBLE else word
    if "n." in pos or verb:
        if consonant_y:
            yield word[:-1] + "ies"
        elif word.endswith(("s", "sh", "ch", "x", "z")) or word in {"veto", "echo"}:
            yield word + "es"
        else:
            yield word + "s"
    if verb:
        if word == "panic":
            stem = "panick"
        if consonant_y:
            yield word[:-1] + "ied"
        else:
            yield stem + ("d" if word.endswith("e") else "ed")
        if word.endswith("ie"):
            yield word[:-2] + "ying"
        elif word.endswith("e") and not word.endswith(("ee", "ye")):
            yield word[:-1] + "ing"
        else:
            yield stem + "ing"
    if "adj." in pos and (len(word) <= 6 or consonant_y):
        base = word[:-1] + "i" if consonant_y else stem.removesuffix("e")
        yield base + "er"
        yield base + "est"


def form_index(words):
    direct = {w["word"].lower(): w["word"] for w in words}
    candidates = defaultdict(set)
    for item in words:
        for form in inflections(item["word"].lower(), item["pos"].split()):
            candidates[form].add(item["word"])
    derived = {form: next(iter(options)) for form, options in candidates.items() if len(options) == 1}
    return derived | direct


def passages(exam):
    cloze = exam["cloze"]
    bank = {entry["letter"]: entry["word"] for entry in cloze["wordbank"]}
    text = cloze["passage"]
    for blank in cloze["blanks"]:
        answer = bank[blank["answer"]]
        marker = "{" + str(blank["num"]) + "}"
        if text.count(marker) != 1 or answer != blank["word"]:
            raise ValueError(f"{cloze['id']} 第 {blank['num']} 空与词库不一致")
        text = text.replace(marker, answer)
    yield cloze["id"], "选词填空", text.splitlines()
    matching = exam["matching"]
    yield matching["id"], "段落匹配", [p["text"] for p in matching["paragraphs"]]
    for passage in exam["careful"]:
        yield passage["id"], "仔细阅读 · " + passage["title"], passage["paragraphs"]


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
