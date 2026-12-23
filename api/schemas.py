"""FastAPI 请求与响应数据模型（Pydantic 强类型校验）。"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


# ---------------- 词汇模块 ----------------

class SessionStartRequest(BaseModel):
    mode: Literal["daily", "review", "new", "wrong", "star"] = "daily"
    reset: bool = False


class VocabRateRequest(BaseModel):
    word: str = Field(min_length=1, max_length=64)
    rating: Literal["know", "fuzzy", "forget"]


class VocabReduceSessionRequest(BaseModel):
    word: str = Field(min_length=1, max_length=64)


class WordReduceRequest(BaseModel):
    reduced: bool


# ---------------- 阅读模块 ----------------

class ReadingAnswerRequest(BaseModel):
    qid: str = Field(min_length=1, max_length=16)
    choice: str = Field(min_length=1, max_length=4)


class ReadingExamStartRequest(BaseModel):
    minutes: int = Field(ge=1, le=60)


class ReadingExamPickRequest(BaseModel):
    qid: str = Field(min_length=1, max_length=16)
    choice: str = Field(default="", max_length=4)


class ReadingRetryRequest(BaseModel):
    choice: str = Field(min_length=1, max_length=4)


class ErrorReasonRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=32)


# ---------------- 设置与数据 ----------------

class SettingsUpdateRequest(BaseModel):
    exam_date: str = ""
    daily_words: int = Field(ge=1, le=200)
    daily_review_limit: int = Field(ge=10, le=500)
    new_word_order: Literal["random", "exam_freq"] = "random"
    auto_pronounce: bool = True


class ImportBackupRequest(BaseModel):
    payload: str = Field(min_length=2)


class ImportWordsRequest(BaseModel):
    csv_text: str = Field(min_length=1)


class ResetDataRequest(BaseModel):
    confirm: Literal["RESET"]
