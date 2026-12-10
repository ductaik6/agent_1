"""End-to-end AI Daily Radar pipeline with error isolation, quality gate, fallback, and notify-only."""

from __future__ import annotations

import logging
import math
from datetime import datetime
from zoneinfo import ZoneInfo

from src.config import RadarConfig
from src.fetchers import FetcherRegistry
from src.models import DailyDigest, DigestItem, FetcherStatus, OverallState, RawItem, SystemStatus
from src.notifiers import create_notifier
from src.storage import RadarStorage, normalize_url
from src.summarizers import BaseSummarizer, KeywordFallbackSummarizer, create_primary_summarizer

logger = logging.getLogger(__name__)


def _pre_score_candidate(item: RawItem, config: RadarConfig) -> float:
    haystack = f"{item.title} {item.description} {' '.join(item.tags)}".lower()
    score = 0.0
    for kw in config.interests.priority_keywords:
        if kw.lower() in haystack:
            score += 4.0
    for topic in config.interests.topics:
        if topic.lower() in haystack:
            score += 2.0
    if item.stars_or_likes > 0:
        score += min(5.0, math.log10(item.stars_or_likes + 1) * 1.5)
    return score


def filter_candidates(
    raw_items: list[RawItem],
    seen_ids: set[str],
    seen_urls: set[str],
    config: RadarConfig,
) -> list[RawItem]:
    """Apply deduplication, exclude_keywords, Quality Gate, and candidate cap."""
    exclude_terms = [kw.lower() for kw in config.interests.exclude_keywords if kw.strip()]
    batch_ids: set[str] = set()
    batch_urls: set[str] = set()
    passed: list[RawItem] = []

    for item in raw_items:
        norm_url = normalize_url(item.url)
        if (
            item.id in seen_ids
            or norm_url in seen_urls
            or item.id in batch_ids
            or norm_url in batch_urls
        ):
            continue

        haystack = f"{item.title} {item.description} {' '.join(item.tags)}".lower()
        if any(term in haystack for term in exclude_terms):
            continue

        # Quality Gate
        if item.source == "github" and item.stars_or_likes < config.quality_gate.github_min_stars:
            continue
        if (
            item.source == "huggingface_models"
            and item.stars_or_likes < config.quality_gate.huggingface_min_likes
        ):
            continue

        batch_ids.add(item.id)
        batch_urls.add(norm_url)
        passed.append(item)

    passed.sort(
        key=lambda item: (_pre_score_candidate(item, config), item.stars_or_likes),
        reverse=True,
    )
    cap = config.quality_gate.max_candidates_for_llm
    return passed[:cap]


def summarize_with_fallback(
    candidates: list[RawItem],
    config: RadarConfig,
    primary: BaseSummarizer | None = None,
    fallback: BaseSummarizer | None = None,
) -> tuple[list[DigestItem], str]:
    """Run primary summarizer; automatically fall back to KeywordFallbackSummarizer on failure."""
    primary_summarizer = primary or create_primary_summarizer(config)
    fallback_summarizer = fallback or KeywordFallbackSummarizer(config)

    try:
        items = primary_summarizer.summarize(candidates)
        if items:
            return items, primary_summarizer.name
        raise ValueError(f"{primary_summarizer.name} returned 0 items.")
    except Exception as exc:
        logger.warning(
            "Primary summarizer '%s' failed (%s). Falling back to '%s'.",
            primary_summarizer.name,
            exc,
            fallback_summarizer.name,
        )
        items = fallback_summarizer.summarize(candidates)
        return items, fallback_summarizer.name


def run_pipeline(
    config: RadarConfig,
    *,
    dry_run: bool = False,
    skip_notify: bool = False,
    now: datetime | None = None,
) -> tuple[DailyDigest | None, SystemStatus]:
    """Execute full fetch -> filter -> summarize -> persist -> notify workflow."""
    tz = ZoneInfo(config.app.timezone)
    current_time = now.astimezone(tz) if now else datetime.now(tz)
    digest_date = current_time.strftime("%Y-%m-%d")

    storage = RadarStorage(config)
    storage.ensure_dirs()

    # 1. Fetch from all enabled plugins with Error Isolation
    raw_items: list[RawItem] = []
    fetcher_statuses: list[FetcherStatus] = []
    enabled_total = 0
    enabled_failed = 0

    for name, fetcher, enabled, reg_error in FetcherRegistry.build_enabled(config.fetchers):
        if not enabled:
            fetcher_statuses.append(
                FetcherStatus(name=name, enabled=False, status="skipped", items_fetched=0)
            )
            continue

        enabled_total += 1
        if reg_error or fetcher is None:
            enabled_failed += 1
            fetcher_statuses.append(
                FetcherStatus(
                    name=name,
                    enabled=True,
                    status="error",
                    items_fetched=0,
                    error_message=reg_error or "Unregistered fetcher",
                )
            )
            continue

        try:
            fetched = fetcher.fetch()
            raw_items.extend(fetched)
            fetcher_statuses.append(
                FetcherStatus(
                    name=name,
                    enabled=True,
                    status="ok",
                    items_fetched=len(fetched),
                )
            )
        except Exception as exc:
            enabled_failed += 1
            logger.warning("Fetcher '%s' failed (isolated): %s", name, exc)
            fetcher_statuses.append(
                FetcherStatus(
                    name=name,
                    enabled=True,
                    status="error",
                    items_fetched=0,
                    error_message=str(exc)[:300],
                )
            )

    if enabled_total == 0 or enabled_failed == 0:
        overall_status: OverallState = "ok"
    elif enabled_failed < enabled_total:
        overall_status = "partial"
    else:
        overall_status = "error"

    # 2. Load seen items & filter candidates (Dedup + Exclude + Quality Gate)
    seen_state = storage.load_seen_state()
    seen_ids, seen_urls = storage.get_seen_keys(seen_state)
    candidates = filter_candidates(raw_items, seen_ids, seen_urls, config)
    logger.info(
        "Fetched %d total raw items -> %d candidates passed Dedup & Quality Gate.",
        len(raw_items),
        len(candidates),
    )

    # 3. Short-circuit if 0 new items: skip Gemini & Web Push, only update status + seen_items.last_run
    if not candidates:
        logger.info(
            "0 new items passed Dedup + Quality Gate. Skipping Gemini and Web Push; "
            "updating status.json and seen_items.json last_run only."
        )
        status = SystemStatus(
            last_run=current_time.isoformat(),
            timezone=config.app.timezone,
            overall_status=overall_status,
            summarizer_used="none",
            digest_date=digest_date,
            items_published=0,
            candidates_after_filter=0,
            fetchers=fetcher_statuses,
        )
        storage.save_status(status)
        if not dry_run:
            storage.save_seen_state(seen_state, current_time, new_items=None)
        return None, status

    # 4. Summarize (Gemini 1-request batched -> automatic KeywordFallback)
    digest_items, summarizer_used = summarize_with_fallback(candidates, config)
    digest = DailyDigest(
        date=digest_date,
        generated_at=current_time.isoformat(),
        summarizer_used=summarizer_used,
        total_candidates=len(candidates),
        items=digest_items,
    )

    status = SystemStatus(
        last_run=current_time.isoformat(),
        timezone=config.app.timezone,
        overall_status=overall_status,
        summarizer_used=summarizer_used,
        digest_date=digest_date,
        items_published=len(digest_items),
        candidates_after_filter=len(candidates),
        fetchers=fetcher_statuses,
    )

    # 5. Persist digest, archive, index, status, and seen items
    storage.save_digest(digest, current_time)
    storage.save_status(status)
    if dry_run:
        logger.info("Dry-run mode: skipped updating seen_items.json and sending Web Push.")
        return digest, status

    new_pairs = [(item.id, item.url) for item in digest_items]
    storage.save_seen_state(seen_state, current_time, new_items=new_pairs)

    # 6. Notify unless --skip-notify (used in GitHub Actions before git push + sleep 45)
    if skip_notify:
        logger.info("Skip-notify mode: deferring Web Push to --notify-only step.")
    else:
        notifier = create_notifier(config)
        notifier.notify(digest)

    return digest, status


def run_notify_only(config: RadarConfig) -> int:
    """Send Web Push for today's saved digest if new items were published."""
    storage = RadarStorage(config)
    status = storage.load_status()
    digest = storage.load_latest_digest()

    if status is None or digest is None:
        logger.info("No status.json or latest.json found. Skipping Web Push.")
        return 0

    if status.items_published <= 0:
        logger.info("Latest run published 0 new items. Skipping Web Push.")
        return 0

    if digest.date != status.digest_date or not digest.items:
        logger.info(
            "Latest digest date (%s) does not match status date (%s) or has no items. Skipping Web Push.",
            digest.date,
            status.digest_date,
        )
        return 0

    notifier = create_notifier(config)
    return notifier.notify(digest)
