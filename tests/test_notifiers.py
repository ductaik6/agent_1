"""Unit tests for WebPushNotifier (multi-device, 410 Gone isolation) and VAPID generator."""

from __future__ import annotations

import json
from types import SimpleNamespace

from pywebpush import WebPushException

from scripts.generate_vapid import generate_vapid_keys
from src.config import load_config
from src.models import DailyDigest, DigestItem
from src.notifiers.webpush import WebPushNotifier, parse_subscriptions


def _sample_digest() -> DailyDigest:
    return DailyDigest(
        date="2026-12-10",
        generated_at="2026-12-10T08:00:00+07:00",
        summarizer_used="gemini",
        total_candidates=10,
        items=[
            DigestItem(
                id="github:org/demo",
                source="github",
                title="org/demo",
                url="https://github.com/org/demo",
                stars_or_likes=350,
                item_type="Repo",
                hardware_note="Chạy được GPU cá nhân",
                license="MIT",
                summary_vi=["Hỗ trợ lượng tử hóa 4-bit."],
                why_it_matters="Giảm 60% VRAM.",
                tags=["LLM"],
            )
        ],
    )


def test_parse_subscriptions_single_and_array() -> None:
    single = json.dumps({"endpoint": "https://push.example/1", "keys": {"p256dh": "a", "auth": "b"}})
    assert len(parse_subscriptions(single)) == 1

    multi = json.dumps([
        {"endpoint": "https://push.example/1", "keys": {"p256dh": "a", "auth": "b"}},
        {"endpoint": "https://push.example/2", "keys": {"p256dh": "c", "auth": "d"}},
    ])
    assert len(parse_subscriptions(multi)) == 2


def test_webpush_handles_410_gone_without_crashing(monkeypatch) -> None:
    cfg = load_config("config.yaml")
    subs = [
        {"endpoint": "https://push.example/expired", "keys": {"p256dh": "a", "auth": "b"}},
        {"endpoint": "https://push.example/active", "keys": {"p256dh": "c", "auth": "d"}},
    ]

    def fake_webpush(subscription_info, **kwargs):
        if "expired" in subscription_info["endpoint"]:
            err = WebPushException("Gone")
            err.response = SimpleNamespace(status_code=410)
            raise err
        return SimpleNamespace(status_code=201)

    monkeypatch.setattr("src.notifiers.webpush.webpush", fake_webpush)

    notifier = WebPushNotifier(
        cfg,
        vapid_private_key="dummy_private_key",
        vapid_claims_email="test@example.com",
        subscriptions_json=json.dumps(subs),
    )
    sent = notifier.notify(_sample_digest())
    assert sent == 1


def test_generate_vapid_keys_single_line_base64url() -> None:
    pub, priv = generate_vapid_keys()
    assert "\n" not in pub and "\r" not in pub
    assert "\n" not in priv and "\r" not in priv
    assert "=" not in pub and "=" not in priv
    assert len(pub) >= 80
    assert len(priv) >= 40
