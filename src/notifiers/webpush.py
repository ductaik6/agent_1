"""WebPushNotifier using pywebpush with multi-device support and 410 Gone handling."""

from __future__ import annotations

import json
import logging
import os
from typing import Any

from pywebpush import WebPushException, webpush

from src.config import RadarConfig
from src.models import DailyDigest
from src.notifiers.base import BaseNotifier

logger = logging.getLogger(__name__)


def parse_subscriptions(raw_json: str) -> list[dict[str, Any]]:
    """Accept either a single subscription JSON object or a JSON array of subscriptions."""
    cleaned = raw_json.strip()
    if not cleaned:
        return []

    parsed = json.loads(cleaned)
    if isinstance(parsed, dict):
        return [parsed]
    if isinstance(parsed, list):
        return [item for item in parsed if isinstance(item, dict)]
    raise ValueError("PUSH_SUBSCRIPTION_JSON must be a JSON object or an array of objects.")


class WebPushNotifier(BaseNotifier):
    """Send Web Push notifications directly to installed PWA devices."""

    name = "webpush"

    def __init__(
        self,
        config: RadarConfig,
        *,
        vapid_private_key: str | None = None,
        vapid_claims_email: str | None = None,
        subscriptions_json: str | None = None,
    ) -> None:
        super().__init__(config)
        self.vapid_private_key = (
            vapid_private_key
            if vapid_private_key is not None
            else os.getenv("VAPID_PRIVATE_KEY", "")
        ).strip()
        self.vapid_claims_email = (
            vapid_claims_email
            if vapid_claims_email is not None
            else os.getenv("VAPID_CLAIMS_EMAIL", "")
        ).strip()
        self.subscriptions_json = (
            subscriptions_json
            if subscriptions_json is not None
            else os.getenv("PUSH_SUBSCRIPTION_JSON", "")
        ).strip()

    def _build_payload(self, digest: DailyDigest) -> str:
        top_titles = [item.title for item in digest.items[:2]]
        preview = " • ".join(top_titles)
        if len(digest.items) > 2:
            preview += f" (+{len(digest.items) - 2} mục khác)"

        payload = {
            "title": f"{self.config.notifier.title_prefix} — {len(digest.items)} tin mới ({digest.date})",
            "body": preview or "Bản tin AI hôm nay đã sẵn sàng.",
            "url": self.config.notifier.app_url or "./",
            "date": digest.date,
            "tag": f"ai-daily-radar-{digest.date}",
        }
        return json.dumps(payload, ensure_ascii=False)

    def _format_sub_claim(self) -> str:
        email = self.vapid_claims_email
        if not email:
            return "mailto:admin@example.com"
        return email if email.startswith("mailto:") else f"mailto:{email}"

    def notify(self, digest: DailyDigest) -> int:
        if not self.config.notifier.enabled:
            logger.info("Notifier is disabled in config.yaml. Skipping push.")
            return 0

        if not digest.items:
            logger.info("Digest has 0 items. Skipping Web Push.")
            return 0

        if not self.vapid_private_key:
            logger.warning("VAPID_PRIVATE_KEY is missing. Skipping Web Push.")
            return 0

        if not self.subscriptions_json:
            logger.warning("PUSH_SUBSCRIPTION_JSON is empty. Skipping Web Push.")
            return 0

        try:
            subscriptions = parse_subscriptions(self.subscriptions_json)
        except (json.JSONDecodeError, ValueError) as exc:
            logger.error("Invalid PUSH_SUBSCRIPTION_JSON: %s", exc)
            return 0

        if not subscriptions:
            logger.warning("No valid push subscriptions found.")
            return 0

        data = self._build_payload(digest)
        vapid_claims = {"sub": self._format_sub_claim()}
        sent_count = 0

        for idx, sub in enumerate(subscriptions, start=1):
            endpoint = str(sub.get("endpoint", ""))
            endpoint_hint = endpoint[:48] + ("..." if len(endpoint) > 48 else "")
            try:
                webpush(
                    subscription_info=sub,
                    data=data,
                    vapid_private_key=self.vapid_private_key,
                    vapid_claims=vapid_claims,
                    ttl=self.config.notifier.ttl_seconds,
                )
                sent_count += 1
                logger.info("Web Push sent successfully to device #%d (%s).", idx, endpoint_hint)
            except WebPushException as exc:
                status_code = getattr(getattr(exc, "response", None), "status_code", None)
                if status_code in (404, 410):
                    logger.warning(
                        "Device #%d subscription expired (HTTP %s Gone). "
                        "Hãy mở PWA -> Cài đặt -> bấm 'Bật thông báo trên máy này' để đăng ký lại "
                        "và cập nhật PUSH_SUBSCRIPTION_JSON trong GitHub Secrets. Endpoint: %s",
                        idx,
                        status_code,
                        endpoint_hint,
                    )
                else:
                    logger.error(
                        "Web Push failed for device #%d (HTTP %s): %s",
                        idx,
                        status_code,
                        exc,
                    )
            except Exception as exc:
                logger.error("Unexpected Web Push error for device #%d: %s", idx, exc)

        logger.info("Web Push summary: %d/%d devices notified.", sent_count, len(subscriptions))
        return sent_count
