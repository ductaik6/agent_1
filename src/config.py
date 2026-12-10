"""Configuration loader and strict Pydantic validator for config.yaml."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml
from pydantic import BaseModel, Field, field_validator


class StorageConfig(BaseModel):
    seen_items_path: str = "data/seen_items.json"
    docs_data_dir: str = "docs/data"


class AppConfig(BaseModel):
    name: str = "AI Daily Radar"
    timezone: str = "Asia/Ho_Chi_Minh"
    max_items_per_day: int = Field(default=6, ge=1, le=20)
    retention_days: int = Field(default=90, ge=1, le=3650)
    storage: StorageConfig = Field(default_factory=StorageConfig)

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Invalid IANA timezone: {value!r}") from exc
        return value


class InterestsConfig(BaseModel):
    topics: list[str] = Field(default_factory=list)
    priority_keywords: list[str] = Field(default_factory=list)
    exclude_keywords: list[str] = Field(default_factory=list)


class QualityGateConfig(BaseModel):
    github_min_stars: int = Field(default=50, ge=0)
    huggingface_min_likes: int = Field(default=10, ge=0)
    max_candidates_for_llm: int = Field(default=35, ge=1, le=200)


class BaseFetcherConfig(BaseModel):
    enabled: bool = True
    api_url: str = Field(..., min_length=1)
    timeout_seconds: int = Field(default=20, ge=1, le=120)
    retries: int = Field(default=3, ge=1, le=10)

    model_config = {"extra": "allow"}


class SummarizerConfig(BaseModel):
    provider: str = "gemini"
    model: str = "gemini-2.5-flash"
    prompt_path: str = "prompts/summarize.md"
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    max_output_tokens: int = Field(default=4096, ge=256, le=32768)
    fallback_count: int = Field(default=5, ge=1, le=20)


class NotifierConfig(BaseModel):
    enabled: bool = True
    provider: str = "webpush"
    title_prefix: str = "AI Daily Radar"
    app_url: str = ""
    ttl_seconds: int = Field(default=86400, ge=60, le=2419200)


class RadarConfig(BaseModel):
    """Top-level configuration validated against config.yaml."""

    app: AppConfig = Field(default_factory=AppConfig)
    interests: InterestsConfig = Field(default_factory=InterestsConfig)
    quality_gate: QualityGateConfig = Field(default_factory=QualityGateConfig)
    fetchers: dict[str, BaseFetcherConfig] = Field(default_factory=dict)
    summarizer: SummarizerConfig = Field(default_factory=SummarizerConfig)
    notifier: NotifierConfig = Field(default_factory=NotifierConfig)


def load_config(path: str | Path = "config.yaml") -> RadarConfig:
    """Load and validate config.yaml using Pydantic."""
    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    with config_path.open("r", encoding="utf-8") as handle:
        raw: Any = yaml.safe_load(handle)

    if not isinstance(raw, dict):
        raise ValueError(f"Configuration file {config_path} must contain a YAML mapping.")

    return RadarConfig.model_validate(raw)
