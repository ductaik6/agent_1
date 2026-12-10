"""Unit tests for automatic fallback from GeminiSummarizer to KeywordFallbackSummarizer."""

from __future__ import annotations

from src.config import load_config
from src.models import RawItem
from src.pipeline import summarize_with_fallback
from src.summarizers.base import BaseSummarizer


class BrokenGeminiSummarizer(BaseSummarizer):
    name = "gemini"

    def summarize(self, candidates: list[RawItem]):
        raise RuntimeError("429 RESOURCE_EXHAUSTED: Free tier quota exceeded")


def test_fallback_triggers_when_gemini_fails() -> None:
    cfg = load_config("config.yaml")
    candidates = [
        RawItem(
            id=f"item:{i}",
            source="github" if i % 2 == 0 else "huggingface_models",
            title=f"AI Project {i} quantized agent",
            url=f"https://example.com/project-{i}",
            description=f"Open-weights multimodal RAG and fine-tuning engine #{i}",
            item_type="Repo" if i % 2 == 0 else "Model",
            stars_or_likes=100 + i * 25,
            license="Apache-2.0",
            tags=["agent", "quantized"],
        )
        for i in range(1, 8)
    ]

    digest_items, used = summarize_with_fallback(
        candidates,
        cfg,
        primary=BrokenGeminiSummarizer(cfg),
    )

    assert used == "keyword_fallback"
    assert len(digest_items) == cfg.summarizer.fallback_count
    for item in digest_items:
        assert item.url.startswith("https://example.com/project-")
        assert len(item.summary_vi) >= 1
        assert item.why_it_matters
