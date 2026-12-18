"""词库清洗：修正断字、分隔词义、清理短释义，保持原有词条编号与顺序。

背景：第一版词库由早期脚本从大纲词表拼出来，short_meaning 里混进了多词性标记 `&`、
残破的 `h·`、以及 `[ˈædvəkɪt]` 这类行内音标；有的词 short_meaning 干脆就是 `&`，
选择题干扰项取到这些词时就会露出垃圾。

用法：
    python tools/fix_vocabulary.py          # 清洗并写回 content/vocabulary.json
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "content" / "vocabulary.json"
SHORT_LIMIT = 18

# 源词表本身的缺字/错标，逐条修正（只收录能确定原文的）
KNOWN_FIXES = {
    "articulate": {"short_meaning": "清楚明白地表达",
                   "meaning": "1. 清楚明白地表达 2. 用关节连接"},
}

# 已核对的断字、括号及丢失标点。先修这些，再区分不同词性的释义。
FRAGMENTS = {
    "出其 不意": "出其不意", "难 处理": "难处理", "罗马 或古希腊": "罗马或古希腊",
    "弹 性": "弹性", "有 害": "有害", "交 流": "交流", "电 影": "电影",
    "地 位": "地位", "基 本要领": "基本要领", "设 备": "设备", "反 驳": "反驳",
    "苏 醒": "苏醒", "外 缘": "外缘", "绊倒 对手": "绊倒对手", "分配 (": "分配(",
    "… (做某事)": "…(做某事)", "(暗中) 摸索": "(暗中)摸索", "(使) 翘起": "(使)翘起",
    ") …": ")…", "人 (或事)": "人(或事)", "冷淡 怀疑": "冷淡、怀疑",
    "物品 位置": "物品、位置", "追逐追赶": "追逐，追赶", "残疾 . 1.": "残疾 1.",
    "保险赔偿费 .有益于": "保险赔偿费；有益于", "海底电报 .拍": "海底电报；拍",
}


def separate_senses(text: str, pos: str) -> str:
    for fragment, fixed in FRAGMENTS.items():
        text = text.replace(fragment, fixed)
    text = re.sub(r"， (?=\D)", "，", text)
    text = re.sub(r"^1[\s.]*(?=[一-龥])", "1. ", text)
    text = re.sub(r"，? 2 (?=[一-龥])", " 2. ", text)
    text = text.replace("， 2. ", " 2. ")
    if " " in pos:
        # 不拆英文语法注记、编号和习语。
        text = re.sub(r"(?<=[一-龥]) (?=[一-龥(])", "；", text)
        text = re.sub(r"(?<=[一-龥]\)) (?=[一-龥])", "；", text)
    return text


def unique_senses(text: str) -> str:
    seen = set()
    groups = []
    for group in text.split("；"):
        terms = []
        for term in group.split("，"):
            if term and term not in seen:
                terms.append(term)
                seen.add(term)
        if terms:
            groups.append("，".join(terms))
    return "；".join(groups)


def normalize_phonetic(text: str) -> str:
    """把音标里的 ASCII 写法换成 IPA 记号。"""
    text = (text or "").strip()
    text = text.replace("‚", "ˌ").replace("'", "ˈ").replace(":", "ː")
    return text


def clean_text(text: str) -> str:
    """去掉音标、&、h·、中点，压缩空白。"""
    text = text or ""
    text = re.sub(r"\[[^\]]*\]", " ", text)        # 行内音标
    text = text.replace("&", " ")
    text = text.replace("h·", "").replace("·", " ")  # 残破词性标记
    text = re.sub(r"\s+", " ", text)
    return text.strip(" ,，;；。:：")


def clean_full_meaning(text: str) -> str:
    """完整释义：保留习语，但把 `||` 换成全角竖线。"""
    text = clean_text(text)
    text = re.sub(r"\s*\|{2,}\s*", " ｜ ", text)
    text = re.sub(r"\s*(\d+)[\.、]\s*", r" \1. ", text)
    return re.sub(r"\s+", " ", text).strip()


def first_sense(text: str, limit: int = SHORT_LIMIT) -> str:
    """取第一个义项，截到适合做选项的长度。"""
    text = clean_text(text)
    if not text:
        return ""
    # 只留第一个义项：先按习语/分号切，再按 "1. 2." 编号切
    first = re.split(r"\s*(?:\|\||；|;)\s*", text)[0]
    first = re.split(r"\s+(?=\d+[\.、]\s*)", first)[0]
    first = re.sub(r"^\s*\d+[\.、]\s*", "", first).strip()
    if len(first) > limit:
        head = first[:limit]
        cut = max(head.rfind("，"), head.rfind(","), head.rfind("、"))
        first = head[:cut] if cut >= 4 else head
    return first.strip(" ,，;；。、")


def clean_word(word: dict) -> dict:
    pos = word.get("pos", "")
    body, sep, idioms = clean_full_meaning(word.get("meaning", "")).partition(" ｜ ")
    body = separate_senses(body, pos)
    body = body.replace("废除，消除；废除，取消", "废除，消除，取消")
    body = body.replace("追逐，追赶，追击；追逐，追赶，追击", "追逐，追赶，追击")
    full = body + sep + idioms
    short = separate_senses(clean_text(word.get("short_meaning", "")), pos)
    short = re.sub(r"\s*\d+\. *", "；", short)
    short = unique_senses(short) if short else first_sense(body)
    short = short.replace("废除，消除；取消", "废除，消除，取消")
    if word["word"] == "bully":
        short = body  # 源短释义截断在名词中间
    if word["word"] == "transient":
        short = "短暂的，转瞬即逝的；短期停留者"
    word["meaning"] = full
    word["short_meaning"] = short
    word["phonetic"] = normalize_phonetic(word.get("phonetic", ""))
    fix = KNOWN_FIXES.get(word.get("word", ""))
    if fix:
        word.update(fix)
    return word


def main() -> None:
    before = PATH.read_text(encoding="utf-8")
    words = json.loads(before)
    keys = {word["word"].strip().lower() for word in words}
    if "" in keys or len(keys) != len(words):
        raise ValueError("有空白或重复的单词，请先核对编号，未写入词库")
    result = [clean_word(word) for word in words]
    after = json.dumps(result, ensure_ascii=False, indent=1)
    if after != before:
        PATH.write_text(after, encoding="utf-8")

    dirty = [w for w in result if re.search(r"[&\[\]]|h·|\|\|", w["short_meaning"])]
    too_long = [w for w in result if len(w["short_meaning"]) > SHORT_LIMIT + 6]
    too_short = [w for w in result if len(w["short_meaning"]) < 2]
    print(f"词条 {len(result)}")
    print(f"short_meaning 残留脏字符：{len(dirty)}")
    print(f"short_meaning 超长：{len(too_long)}，过短：{len(too_short)}")
    changed = before != after
    print("内容有变化" if changed else "内容无变化")
    for word in ("articulate", "whereas", "advocate", "intuition", "design", "glitter"):
        found = next((w for w in result if w["word"] == word), None)
        if found:
            print(f"  {word:12} → {found['short_meaning']}　（完整：{found['meaning'][:50]}）")


if __name__ == "__main__":
    main()
