"""Unit tests for config.yaml loading and Pydantic validation."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from src.config import load_config


def test_load_default_config_succeeds() -> None:
    cfg = load_config("config.yaml")
    assert cfg.app.timezone == "Asia/Ho_Chi_Minh"
    assert cfg.app.retention_days == 90
    assert 5 <= cfg.app.max_items_per_day <= 7
    assert "huggingface_models" in cfg.fetchers
    assert "github" in cfg.fetchers
    assert cfg.summarizer.model == "gemini-2.5-flash"


def test_invalid_timezone_raises_validation_error(tmp_path: Path) -> None:
    bad_cfg = tmp_path / "bad_config.yaml"
    bad_cfg.write_text(
        """
app:
  timezone: "Mars/Olympus_Mons"
""",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError):
        load_config(bad_cfg)


def test_invalid_retention_days_raises_validation_error(tmp_path: Path) -> None:
    bad_cfg = tmp_path / "bad_retention.yaml"
    bad_cfg.write_text(
        """
app:
  retention_days: 0
""",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError):
        load_config(bad_cfg)


def test_missing_config_file_raises_file_not_found(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_config(tmp_path / "nonexistent.yaml")
