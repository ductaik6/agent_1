"""Notifier package exports and factory."""

from __future__ import annotations

from src.config import RadarConfig
from src.notifiers.base import BaseNotifier
from src.notifiers.webpush import WebPushNotifier


def create_notifier(config: RadarConfig) -> BaseNotifier:
    provider = config.notifier.provider.lower().strip()
    if provider == "webpush":
        return WebPushNotifier(config)
    raise ValueError(f"Unsupported notifier provider: {provider!r}")


__all__ = ["BaseNotifier", "WebPushNotifier", "create_notifier"]
