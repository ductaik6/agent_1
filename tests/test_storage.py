"""Unit tests for RadarStorage deduplication and 90-day retention cleanup."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.config import load_config
from src.models import DailyDigest, DigestItem
from src.storage import RadarStorage


def _make_storage(tmp_path: Path, retention_days: int = 90) -> RadarStorage:
    cfg = load_config("config.yaml")
    cfg.app.retention_days = retention_days
    cfg.app.storage.seen_items_path = str(tmp_path / "data" / "seen_items.json")
    cfg.app.storage.docs_data_dir = str(tmp_path / "docs" / "data")
    return RadarStorage(cfg)


def test_seen_items_dedup_and_90_day_pruning(tmp_path: Path) -> None:
    storage = _make_storage(tmp_path, retention_days=90)
    now = datetime(2026, 12, 10, 8, 0, tzinfo=timezone.utc)
    old_ts = (now - timedelta(days=95)).isoformat()
    recent_ts = (now - timedelta(days=10)).isoformat()

    state = {
        "last_run": recent_ts,
        "items": {
            "old:item": {"url": "https://example.com/old", "seen_at": old_ts},
            "recent:item": {"url": "https://example.com/recent", "seen_at": recent_ts},
        },
    }

    storage.save_seen_state(
        state,
        now=now,
        new_items=[("new:item", "https://example.com/new")],
    )

    reloaded = storage.load_seen_state()
    seen_ids, seen_urls = storage.get_seen_keys(reloaded)

    assert "old:item" not in seen_ids
    assert "recent:item" in seen_ids
    assert "new:item" in seen_ids
    assert "https://example.com/new" in seen_urls
    assert reloaded["last_run"] == now.isoformat()


def test_archive_pruning_and_index_rebuild(tmp_path: Path) -> None:
    storage = _make_storage(tmp_path, retention_days=90)
    storage.ensure_dirs()

    now = datetime(2026, 12, 10, 8, 0, tzinfo=timezone.utc)
    expired_date = (now - timedelta(days=100)).strftime("%Y-%m-%d")
    valid_old_date = (now - timedelta(days=20)).strftime("%Y-%m-%d")
    today_date = now.strftime("%Y-%m-%d")

    (storage.archive_dir / f"{expired_date}.json").write_text('{"items": []}', encoding="utf-8")
    (storage.archive_dir / f"{valid_old_date}.json").write_text('{"items": [{}]}', encoding="utf-8")

    digest = DailyDigest(
        date=today_date,
        generated_at=now.isoformat(),
        summarizer_used="gemini",
        total_candidates=5,
        items=[
            DigestItem(
                id="github:org/test",
                source="github",
                title="org/test",
                url="https://github.com/org/test",
                stars_or_likes=200,
                item_type="Repo",
                hardware_note="Chạy được GPU cá nhân",
                license="MIT",
                summary_vi=["Tóm tắt kỹ thuật 1", "Tóm tắt kỹ thuật 2"],
                why_it_matters="Rất hữu ích cho RAG.",
                tags=["RAG"],
            )
        ],
    )

    storage.save_digest(digest, now=now)

    assert not (storage.archive_dir / f"{expired_date}.json").exists()
    assert (storage.archive_dir / f"{valid_old_date}.json").exists()
    assert (storage.archive_dir / f"{today_date}.json").exists()
    assert storage.latest_path.exists()

    index_data = json.loads(storage.index_path.read_text(encoding="utf-8"))
    assert index_data["dates"] == [today_date, valid_old_date]
