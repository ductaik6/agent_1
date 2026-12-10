"""Summarizer package exports and factory."""

from __future__ import annotations

from src.config import RadarConfig
from src.summarizers.base import BaseSummarizer
from src.summarizers.fallback import KeywordFallbackSummarizer
from src.summarizers.gemini import GeminiSummarizer


def create_primary_summarizer(config: RadarConfig) -> BaseSummarizer:
    """Create the configured primary summarizer instance."""
    provider = config.summarizer.provider.lower().strip()
    if provider == "gemini":
        return GeminiSummarizer(config)
    if provider in {"fallback", "keyword_fallback"}:
        return KeywordFallbackSummarizer(config)
    raise ValueError(f"Unsupported summarizer provider: {provider!r}")


__all__ = [
    "BaseSummarizer",
    "GeminiSummarizer",
    "KeywordFallbackSummarizer",
    "create_primary_summarizer",
]
