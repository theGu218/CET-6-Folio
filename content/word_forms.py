"""词库检索、真题定位和离线索引共用同一套词形及还原规则。"""
import re
from collections import defaultdict

TOKEN = re.compile(r"(?<![A-Za-z0-9])(?:air-condition[a-z]*|[a-z]+)(?![A-Za-z0-9])", re.I | re.ASCII)
# 仅排除已逐句核实的人名、缩写，保留同篇中小写的普通词义。
EXCLUDE = {
    "2023-12-1-careful-2": "WEIRD",
    "2024-06-1-matching": "Ward",
    "2024-06-3-matching": "Cliff",
    "2024-12-1-matching": "Tan",
    "2025-12-3-matching": "Peak",
}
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
