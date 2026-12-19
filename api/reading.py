"""新版阅读练习。学习、计时测试、错题重练分别记录，写入由预览入口统一提交。"""
from time import time

from fastapi import HTTPException

from services.reading_service import ERROR_REASONS, KIND_NAMES, ReadingService


def completed_papers(reading):
    """兼容桌面版按题型保存的记录及新版按篇保存的记录。"""
    saved = reading.store.data.get("study_v3", {})
    choices = saved.get("choices", {})
    reports = saved.get("exams", {})
    completed = 0
    for eid, exam in reading.by_id.items():
        if len(reading.status(eid)["done"]) == len(KIND_NAMES):
            completed += 1
            continue
        if not all(exam.get(key) for key in KIND_NAMES):
            continue
        parts = [(exam["cloze"], "blanks"), (exam["matching"], "statements")]
        parts.extend((part, "questions") for part in exam["careful"])
        if all(part.get("id") in reports or (part.get(key) and len(choices.get(part.get("id"), {})) == len(part[key]))
               for part, key in parts):
            completed += 1
    return completed


class ReadingPractice:
    def __init__(self, exams, store, saved):
        self.store = store
        self.service = ReadingService(exams, store)
        self.units = {}
        self.by_key = {}
        self.papers = []
        for exam in exams:
            sections = []
            for kind, part in [("cloze", exam["cloze"]), ("matching", exam["matching"]),
                               *(("careful", p) for p in exam["careful"])]:
                pid = part["id"]
                self.units[pid] = (exam, kind, part)
                rows = self.grade(pid, {})
                for row in rows:
                    self.by_key[row["key"]] = (pid, row["qid"])
                title = part["title"] if kind == "careful" else KIND_NAMES[kind]
                sections.append(dict(id=pid, title=title, kind=kind, total=len(rows)))
            self.papers.append(dict(id=exam["id"], year=exam["year"], label=exam["label"],
                                    sections=sections, passages=sections[2:]))
        self.selected = saved.get("selected") or self.papers[0]["passages"][0]["id"]
        self.choices = saved.get("choices", {})
        self.exams = saved.get("exams", {})
        self.draft = saved.get("draft")
        self.review = saved.get("review", False)
        self.retry = ""
        self.retry_answer = ""
        if not self.valid():
            store.load_error = "阅读进度格式有误，原存档已保留。"

    def checkpoint(self):
        return dict(selected=self.selected, choices=self.choices, exams=self.exams,
                    draft=self.draft, review=self.review)

    def valid(self):
        try:
            if self.selected not in self.units or not isinstance(self.exams, dict):
                return False
            for pid, picks in self.choices.items():
                if not self.valid_picks(pid, picks):
                    return False
            for pid, report in self.exams.items():
                if not self.valid_picks(pid, report["picks"]) or not isinstance(report["seconds"], int):
                    return False
            if self.draft is not None:
                return (self.valid_picks(self.selected, self.draft["picks"])
                        and type(self.draft["deadline"]) is int and type(self.draft["start"]) is int)
            return not self.review or self.selected in self.exams
        except (ValueError, TypeError, KeyError):
            return False

    def valid_picks(self, pid, picks):
        if not isinstance(picks, dict):
            return False
        numbers = {row["qid"] for row in self.grade(pid, {})}
        allowed = self.letters(pid)
        return all(k in numbers and v in allowed for k, v in picks.items())

    def grade(self, pid, picks):
        exam, kind, _ = self.units[pid]
        if kind == "cloze":
            return self.service.grade_cloze(exam["id"], picks)
        if kind == "matching":
            return self.service.grade_matching(exam["id"], picks)
        return self.service.grade_careful(exam["id"], pid, picks)

    def letters(self, pid):
        _, kind, part = self.units[pid]
        if kind == "cloze":
            return {entry["letter"] for entry in part["wordbank"]}
        if kind == "matching":
            return {p["label"] for p in part["paragraphs"]}
        return set("ABCD")

    def article(self):
        _, kind, part = self.units[self.selected]
        data = dict(id=self.selected, kind=kind, title=part["title"])
        if kind == "cloze":
            data.update(wordbank=part["wordbank"], paragraphs=[p for p in part["passage"].splitlines() if p.strip()],
                        questions=[dict(num=b["num"], stem=f"第 {b['num']} 空") for b in part["blanks"]])
        elif kind == "matching":
            data.update(paragraphs=[p["text"] for p in part["paragraphs"]],
                        labels=[p["label"] for p in part["paragraphs"]],
                        questions=[dict(num=s["num"], stem=s["statement"]) for s in part["statements"]])
        else:
            data.update(paragraphs=part["paragraphs"],
                        questions=[{k: q[k] for k in ("num", "stem", "options")} for q in part["questions"]])
        if self.retry:
            data["questions"] = [q for q in data["questions"] if str(q["num"]) == self.retry]
            if kind == "cloze":
                for blank in part["blanks"]:
                    if str(blank["num"]) != self.retry:
                        marker = "{" + str(blank["num"]) + "}"
                        data["paragraphs"] = [p.replace(marker, blank["word"]) for p in data["paragraphs"]]
        if not self.draft:
            data["passage_zh"] = part.get("passage_zh") or part.get("article_zh", "")
            if kind == "careful":
                data.update(vocabulary=part.get("vocabulary", []), long_sentence=part.get("long_sentence"))
        return data

    def overview(self):
        papers = []
        for paper in self.papers:
            sections = []
            for section in paper["sections"]:
                pid = section["id"]
                report = self.exams.get(pid)
                picks = report["picks"] if report else self.choices.get(pid, {})
                done = section["total"] if report else len(picks)
                correct = sum(r["correct"] for r in self.grade(pid, picks)) if done else 0
                sections.append(dict(section, done=done, correct=correct, tested=bool(report)))
            papers.append(dict(paper, sections=sections, done=sum(s["done"] for s in sections),
                               correct=sum(s["correct"] for s in sections)))
        return papers

    def snapshot(self):
        pid = self.selected
        exam, _, _ = self.units[pid]
        report = self.exams.get(pid) if self.review else None
        picks = report["picks"] if report else self.choices.get(pid, {})
        if self.retry:
            picks = {self.retry: self.retry_answer} if self.retry_answer else {}
        grades = [] if self.draft else self.grade(pid, picks)
        mistakes = []
        if not self.draft:
            for item in self.service.wrong_bank():
                if item["question_id"] not in self.by_key:
                    continue
                unit, number = self.by_key[item["question_id"]]
                paper, _, _ = self.units[unit]
                mistakes.append(dict(key=item["question_id"], label=paper["label"], num=number,
                                     kind=item["category"], prompt=item["prompt"], reason=item["reason"],
                                     count=item["wrong_count"]))
        return dict(
            papers=self.overview(), label=exam["label"], passage=self.article(),
            answers={r["qid"]: r for r in grades if report or r["qid"] in picks},
            deadline=self.draft["deadline"] if self.draft else None,
            picks=self.draft["picks"].copy() if self.draft else {},
            report=dict(correct=sum(r["correct"] for r in grades), total=len(grades),
                        seconds=report["seconds"]) if report else None,
            mistakes=mistakes, retry=self.retry, reasons=ERROR_REASONS,
        )

    def open(self, pid, *, retry="", review=False):
        self.selected = pid
        self.retry = retry
        self.retry_answer = ""
        self.review = review

    def record(self, result):
        exam, kind, _ = self.units[self.selected]
        self.store.record_answer(result["key"], result["prompt"], result["answer"], result["chosen"],
                                 result["correct"], KIND_NAMES[kind], exam_id=exam["id"], qid=result["qid"])

    def answer(self, number, choice):
        result = next(r for r in self.grade(self.selected, {number: choice}) if r["qid"] == number)
        self.record(result)
        if self.retry:
            self.retry_answer = choice
        else:
            self.choices.setdefault(self.selected, {})[number] = choice

    def begin(self, minutes):
        start = int(time())
        self.open(self.selected)
        self.draft = dict(start=start, deadline=start + minutes * 60, picks={})

    def expired(self):
        return self.draft and time() >= self.draft["deadline"]

    def submit(self):
        end = min(int(time()), self.draft["deadline"])
        picks = self.draft["picks"]
        for result in self.grade(self.selected, picks):
            self.record(result)
        self.exams[self.selected] = dict(picks=picks, seconds=max(0, end - self.draft["start"]))
        self.draft = None
        self.review = True

    def prepare(self, action, value):
        if self.draft and action not in ("pick", "submit"):
            raise HTTPException(409, "请先交卷，再切换练习。")
        if action == "open" and value in self.units:
            return lambda: self.open(value)
        if action == "retry" and value in self.store.data["wrong_questions"] and value in self.by_key:
            pid, num = self.by_key[value]
            return lambda: self.open(pid, retry=num)
        if action == "reason":
            key, _, reason = value.partition("|")
            if key in self.store.data["wrong_questions"] and reason in ERROR_REASONS:
                return lambda: self.service.add_error_tag(key, reason)
        if action == "exam" and value in ("5", "10", "15", "20"):
            return lambda: self.begin(int(value))
        if action == "learn":
            return lambda: self.open(self.selected)
        if action == "report" and value in self.exams:
            return lambda: self.open(value, review=True)
        if action == "submit":
            if not self.draft:
                raise HTTPException(409, "这篇练习已交卷。")
            return self.submit
        if action in ("answer", "pick"):
            number, choice = value[:-1], value[-1:]
            if not any(str(q["num"]) == number for q in self.article()["questions"]):
                raise HTTPException(400, "题号无效。")
            if action == "pick" and self.draft and choice == "-":
                return lambda: self.draft["picks"].pop(number, None)
            if choice not in self.letters(self.selected):
                raise HTTPException(400, "选项无效。")
            if action == "pick" and self.draft:
                picks = self.draft["picks"]
                if self.units[self.selected][1] == "cloze" and any(
                        v == choice and k != number for k, v in picks.items()):
                    raise HTTPException(409, "该词已填入其他空位。")
                return lambda: picks.update({number: choice})
            if action == "answer":
                done = self.retry_answer if self.retry else number in self.choices.get(self.selected, {})
                if done or self.review:
                    raise HTTPException(409, "此题已作答，请刷新查看解析。")
                return lambda: self.answer(number, choice)
        raise HTTPException(400, "当前不能进行这项阅读操作。")
