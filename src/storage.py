"""Storage manager for seen_items, latest/archive digests, index, status, and 90-day retention."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from src.config import RadarConfig
from src.models import DailyDigest, SystemStatus

logger = logging.getLogger(__name__)


def normalize_url(url: str) -> str:
    return url.strip().rstrip("/").lower()


class RadarStorage:
    """Handles persistence, deduplication state, and automatic retention cleanup."""

    def __init__(self, config: RadarConfig) -> None:
        self.config = config
        self.retention_days = config.app.retention_days
        self.seen_items_path = Path(config.app.storage.seen_items_path)
        self.docs_data_dir = Path(config.app.storage.docs_data_dir)
        self.archive_dir = self.docs_data_dir / "archive"
        self.latest_path = self.docs_data_dir / "latest.json"
        self.index_path = self.docs_data_dir / "index.json"
        self.status_path = self.docs_data_dir / "status.json"

    def ensure_dirs(self) -> None:
        self.seen_items_path.parent.mkdir(parents=True, exist_ok=True)
        self.docs_data_dir.mkdir(parents=True, exist_ok=True)
        self.archive_dir.mkdir(parents=True, exist_ok=True)

    def load_seen_state(self) -> dict[str, Any]:
        """Load seen_items.json state; returns clean empty structure if missing."""
        if not self.seen_items_path.exists():
            return {"last_run": None, "items": {}}

        try:
            data = json.loads(self.seen_items_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            logger.warning("Failed to parse %s (%s). Starting fresh.", self.seen_items_path, exc)
            return {"last_run": None, "items": {}}

        if not isinstance(data, dict):
            return {"last_run": None, "items": {}}
        items = data.get("items")
        if not isinstance(items, dict):
            items = {}
        return {"last_run": data.get("last_run"), "items": items}

    def get_seen_keys(self, state: dict[str, Any]) -> tuple[set[str], set[str]]:
        """Return (seen_ids, seen_normalized_urls) from seen state."""
        items = state.get("items", {})
        seen_ids = set(items.keys())
        seen_urls = {
            normalize_url(meta["url"])
            for meta in items.values()
            if isinstance(meta, dict) and meta.get("url")
        }
        return seen_ids, seen_urls

    def prune_seen_items(self, state: dict[str, Any], now: datetime) -> int:
        """Remove seen_items entries older than retention_days."""
        cutoff = now - timedelta(days=self.retention_days)
        items = state.get("items", {})
        kept: dict[str, Any] = {}
        removed = 0

        for item_id, meta in items.items():
            seen_at_str = meta.get("seen_at") if isinstance(meta, dict) else None
            keep = True
            if seen_at_str:
                try:
                    seen_dt = datetime.fromisoformat(seen_at_str.replace("Z", "+00:00"))
                    # Normalize naive vs aware comparison
                    if seen_dt.tzinfo is None and now.tzinfo is not None:
                        seen_dt = seen_dt.replace(tzinfo=now.tzinfo)
                    elif seen_dt.tzinfo is not None and now.tzinfo is None:
                        seen_dt = seen_dt.replace(tzinfo=None)
                    if seen_dt < cutoff:
                        keep = False
                except ValueError:
                    keep = True
            if keep:
                kept[item_id] = meta
            else:
                removed += 1

        state["items"] = kept
        if removed:
            logger.info("Pruned %d expired entries from seen_items.json (> %d days).", removed, self.retention_days)
        return removed

    def save_seen_state(
        self,
        state: dict[str, Any],
        now: datetime,
        new_items: list[tuple[str, str]] | None = None,
    ) -> None:
        """Update last_run, record new (id, url) pairs, prune old entries, and persist."""
        self.ensure_dirs()
        now_iso = now.isoformat()
        items = state.setdefault("items", {})
        if new_items:
            for item_id, url in new_items:
                items[item_id] = {"url": url, "seen_at": now_iso}

        self.prune_seen_items(state, now)
        state["last_run"] = now_iso
        self.seen_items_path.write_text(
            json.dumps(state, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def prune_old_archives(self, now: datetime) -> int:
        """Delete docs/data/archive/YYYY-MM-DD.json files older than retention_days."""
        if not self.archive_dir.exists():
            return 0

        cutoff_date = (now - timedelta(days=self.retention_days)).date()
        removed = 0
        for file_path in self.archive_dir.glob("*.json"):
            try:
                file_date = datetime.strptime(file_path.stem, "%Y-%m-%d").date()
            except ValueError:
                continue
            if file_date < cutoff_date:
                file_path.unlink(missing_ok=True)
                removed += 1

        if removed:
            logger.info("Deleted %d archive files older than %d days.", removed, self.retention_days)
        return removed

    def rebuild_index(self) -> list[dict[str, Any]]:
        """Rebuild docs/data/index.json from existing archive files, newest first."""
        self.ensure_dirs()
        entries: list[dict[str, Any]] = []
        for file_path in sorted(self.archive_dir.glob("*.json"), reverse=True):
            date_str = file_path.stem
            item_count = 0
            try:
                payload = json.loads(file_path.read_text(encoding="utf-8"))
                item_count = len(payload.get("items", []))
            except (json.JSONDecodeError, OSError):
                pass
            entries.append(
                {
                    "date": date_str,
                    "path": f"data/archive/{file_path.name}",
                    "count": item_count,
                }
            )

        index_payload = {
            "schema_version": "1.0",
            "dates": [e["date"] for e in entries],
            "archives": entries,
        }
        self.index_path.write_text(
            json.dumps(index_payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return entries

    def save_digest(self, digest: DailyDigest, now: datetime) -> None:
        """Write latest.json, archive/YYYY-MM-DD.json, prune old archives, and update index.json."""
        self.ensure_dirs()
        serialized = digest.model_dump_json(indent=2) + "\n"
        self.latest_path.write_text(serialized, encoding="utf-8")

        archive_path = self.archive_dir / f"{digest.date}.json"
        archive_path.write_text(serialized, encoding="utf-8")

        self.prune_old_archives(now)
        self.rebuild_index()
        logger.info("Saved digest for %s (%d items).", digest.date, len(digest.items))

    def save_status(self, status: SystemStatus) -> None:
        """Write docs/data/status.json."""
        self.ensure_dirs()
        self.status_path.write_text(
            status.model_dump_json(indent=2) + "\n",
            encoding="utf-8",
        )

    def load_latest_digest(self) -> DailyDigest | None:
        if not self.latest_path.exists():
            return None
        try:
            return DailyDigest.model_validate_json(self.latest_path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning("Could not load latest digest: %s", exc)
            return None

    def load_status(self) -> SystemStatus | None:
        if not self.status_path.exists():
            return None
        try:
            return SystemStatus.model_validate_json(self.status_path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning("Could not load system status: %s", exc)
            return None
