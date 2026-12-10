"""BaseSummarizer interface for pluggable LLM/fallback summarizers."""

from __future__ import annotations

from abc import ABC, abstractmethod

from src.config import RadarConfig
from src.models import DigestItem, RawItem


class BaseSummarizer(ABC):
    """Abstract base class for all summarizers."""

    name: str = "base"

    def __init__(self, config: RadarConfig) -> None:
        self.config = config

    @abstractmethod
    def summarize(self, candidates: list[RawItem]) -> list[DigestItem]:
        """Select and summarize the most relevant items into DigestItem records."""
