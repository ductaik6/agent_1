"""BaseNotifier interface for pluggable notification channels."""

from __future__ import annotations

from abc import ABC, abstractmethod

from src.config import RadarConfig
from src.models import DailyDigest


class BaseNotifier(ABC):
    """Abstract base class for notification providers."""

    name: str = "base"

    def __init__(self, config: RadarConfig) -> None:
        self.config = config

    @abstractmethod
    def notify(self, digest: DailyDigest) -> int:
        """Send notification for a daily digest. Returns count of successful deliveries."""
