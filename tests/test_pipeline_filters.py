"""Unit tests for Quality Gate, exclude_keywords, deduplication, and 0-item short-circuit."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from src.config import RadarConfig, load_config
from src.models import RawItem
from src.pipeline import filter_candidates, run_pipeline


def _make_config(tmp_path: Path) -> RadarConfig:
    cfg = load_config("config.yaml")
    cfg.app.storage.seen_items_path = str(tmp_path / "data" / "seen_items.json")
    cfg.app.storage.docs_data_dir = str(tmp_path / "docs" / "data")
    return cfg


def test_filter_candidates_quality_gate_exclude_and_dedup(tmp_path: Path) -> None:
    cfg = _make_config(tmp_path)
    raw_items = [
        # Passes: GitHub repo with enough stars
        RawItem(
            id="github:org/good-agent",
            source="github",
            title="org/good-agent",
            url="https://github.com/org/good-agent",
            description="Open-weights multimodal AI agent framework",
            item_type="Repo",
            stars_or_likes=120,
            license="MIT",
        ),
        # Rejected by Quality Gate (stars < 50)
        RawItem(
            id="github:org/low-stars",
            source="github",
            title="org/low-stars",
            url="https://github.com/org/low-stars",
            description="New LLM tool",
            item_type="Repo",
            stars_or_likes=12,
        ),
        # Rejected by Quality Gate (HF likes < 10)
        RawItem(
            id="hf-model:org/low-likes",
            source="huggingface_models",
            title="org/low-likes",
            url="https://huggingface.co/org/low-likes",
            description="Quantized model",
            item_type="Model",
            stars_or_likes=3,
        ),
        # Rejected by exclude_keywords ("awesome-list")
        RawItem(
            id="github:org/awesome-list-ai",
            source="github",
            title="org/awesome-list-ai",
            url="https://github.com/org/awesome-list-ai",
            description="Curated awesome-list of AI links",
            item_type="Repo",
            stars_or_likes=900,
        ),
        # Rejected by seen_ids
        RawItem(
            id="github:org/already-seen",
            source="github",
            title="org/already-seen",
            url="https://github.com/org/already-seen",
            description="RAG engine",
            item_type="Repo",
            stars_or_likes=500,
        ),
        # Rejected by seen_urls (normalized trailing slash & case)
        RawItem(
            id="github:org/different-id-same-url",
            source="github",
            title="org/dup-url",
            url="https://GITHUB.com/org/seen-url/",
            description="Fine-tuning toolkit",
            item_type="Repo",
            stars_or_likes=400,
        ),
        # Passes: HF Model with enough likes
        RawItem(
            id="hf-model:org/vietnamese-vlm",
            source="huggingface_models",
            title="org/vietnamese-vlm",
            url="https://huggingface.co/org/vietnamese-vlm",
            description="Open-weights Vietnamese OCR multimodal model",
            item_type="Model",
            stars_or_likes=45,
        ),
    ]

    filtered = filter_candidates(
        raw_items,
        seen_ids={"github:org/already-seen"},
        seen_urls={"https://github.com/org/seen-url"},
        config=cfg,
    )
    ids = {item.id for item in filtered}
    assert ids == {"github:org/good-agent", "hf-model:org/vietnamese-vlm"}


def test_zero_candidates_skips_summarizer_and_updates_status_and_seen_last_run(
    tmp_path: Path, monkeypatch
) -> None:
    cfg = _make_config(tmp_path)
    # Disable all fetchers so 0 candidates are produced
    for f_cfg in cfg.fetchers.values():
        f_cfg.enabled = False

    called = {"summarize": False, "notify": False}

    def _fail_if_called(*args, **kwargs):
        called["summarize"] = True
        raise AssertionError("Summarizer should not be called when there are 0 candidates")

    def _fail_notify(*args, **kwargs):
        called["notify"] = True
        raise AssertionError("Notifier should not be called when there are 0 candidates")

    monkeypatch.setattr("src.pipeline.summarize_with_fallback", _fail_if_called)
    monkeypatch.setattr("src.pipeline.create_notifier", _fail_notify)

    digest, status = run_pipeline(
        cfg,
        dry_run=False,
        skip_notify=False,
        now=datetime(2026, 12, 10, 8, 0, tzinfo=timezone.utc),
    )

    assert digest is None
    assert status.items_published == 0
    assert status.summarizer_used == "none"
    assert called["summarize"] is False
    assert called["notify"] is False
    assert (tmp_path / "docs" / "data" / "status.json").exists()
    assert (tmp_path / "data" / "seen_items.json").exists()
