"""Shared Pydantic data models for AI Daily Radar."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


ItemType = Literal["Model", "Repo", "Paper"]
FetcherState = Literal["ok", "error", "skipped"]
OverallState = Literal["ok", "partial", "error"]


class RawItem(BaseModel):
    """Normalized raw candidate returned by any Fetcher plugin."""

    id: str = Field(..., min_length=1, description="Unique stable identifier")
    source: str = Field(..., min_length=1, description="Fetcher plugin name")
    title: str = Field(..., min_length=1)
    url: str = Field(..., min_length=1)
    description: str = Field(default="")
    item_type: ItemType = Field(default="Repo")
    stars_or_likes: int = Field(default=0, ge=0)
    license: str = Field(default="Không rõ")
    published_at: datetime | None = Field(default=None)
    tags: list[str] = Field(default_factory=list)
    extra: dict[str, Any] = Field(default_factory=dict)


class DigestItem(BaseModel):
    """Final summarized item rendered as a card in the PWA."""

    id: str = Field(..., min_length=1)
    source: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    url: str = Field(..., min_length=1)
    stars_or_likes: int = Field(default=0, ge=0)
    item_type: ItemType = Field(default="Repo")
    hardware_note: str = Field(default="Không rõ")
    license: str = Field(default="Không rõ")
    summary_vi: list[str] = Field(..., min_length=1)
    why_it_matters: str = Field(..., min_length=1)
    tags: list[str] = Field(default_factory=list)
    published_at: str | None = Field(default=None)


class DailyDigest(BaseModel):
    """Daily digest JSON payload written to docs/data/latest.json and archive/."""

    schema_version: Literal["1.0"] = "1.0"
    date: str = Field(..., description="YYYY-MM-DD in configured timezone")
    generated_at: str = Field(..., description="ISO-8601 timestamp")
    summarizer_used: str = Field(..., description="gemini | keyword_fallback | none")
    total_candidates: int = Field(default=0, ge=0)
    items: list[DigestItem] = Field(default_factory=list)


class FetcherStatus(BaseModel):
    """Execution status of an individual fetcher plugin."""

    name: str
    enabled: bool
    status: FetcherState
    items_fetched: int = Field(default=0, ge=0)
    error_message: str | None = Field(default=None)


class SystemStatus(BaseModel):
    """System health metadata written to docs/data/status.json for the PWA header."""

    schema_version: Literal["1.0"] = "1.0"
    last_run: str = Field(..., description="ISO-8601 timestamp")
    timezone: str
    overall_status: OverallState
    summarizer_used: str
    digest_date: str
    items_published: int = Field(default=0, ge=0)
    candidates_after_filter: int = Field(default=0, ge=0)
    fetchers: list[FetcherStatus] = Field(default_factory=list)
