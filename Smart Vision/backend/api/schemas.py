"""Pydantic models that validate API input."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


class AssistRequest(BaseModel):
    """Form fields sent with POST /api/assist (the image travels as a file part)."""

    task: Optional[Literal["describe", "read", "hazards", "ask"]] = None
    query: str = Field(default="", max_length=300)
    lang: Literal["en", "te"] = "en"  # answer / speech language

    @field_validator("query")
    @classmethod
    def clean_query(cls, v: str) -> str:
        # keep printable characters only; collapse whitespace
        v = "".join(ch for ch in v if ch.isprintable())
        return " ".join(v.split())

    @field_validator("lang", mode="before")
    @classmethod
    def empty_lang_is_english(cls, v):
        return v or "en"

    @field_validator("task", mode="before")
    @classmethod
    def empty_task_is_none(cls, v):
        return v or None
