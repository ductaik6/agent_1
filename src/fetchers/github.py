"""GitHub Search API fetcher plugin for fast-growing AI repositories."""

from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone

from src.fetchers.base import BaseFetcher, FetcherRegistry
from src.models import RawItem

logger = logging.getLogger(__name__)


def _parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


@FetcherRegistry.register("github")
class GitHubFetcher(BaseFetcher):
    """Fetch newly created or rapidly starred AI repositories via GitHub Search API."""

    def fetch(self) -> list[RawItem]:
        lookback_hours = int(self.get_extra("lookback_hours", 72))
        per_query_limit = int(self.get_extra("per_query_limit", 20))
        queries = self.get_extra(
            "queries",
            ["topic:llm OR topic:ai-agents OR topic:rag OR topic:computer-vision"],
        )

        since_dt = datetime.now(timezone.utc) - timedelta(hours=lookback_hours)
        since_date = since_dt.strftime("%Y-%m-%d")

        headers: dict[str, str] = {"Accept": "application/vnd.github+json"}
        token = os.getenv("GITHUB_TOKEN", "").strip()
        if token:
            headers["Authorization"] = f"Bearer {token}"

        seen_ids: set[str] = set()
        items: list[RawItem] = []

        for raw_query in queries:
            q = f"({raw_query}) created:>={since_date} archived:false"
            params = {
                "q": q,
                "sort": "stars",
                "order": "desc",
                "per_page": per_query_limit,
            }
            response = self.http_get(self.config.api_url, params=params, headers=headers)
            payload = response.json()
            repos = payload.get("items", []) if isinstance(payload, dict) else []

            for repo in repos:
                full_name = repo.get("full_name")
                html_url = repo.get("html_url")
                if not full_name or not html_url:
                    continue
                item_id = f"github:{full_name}"
                if item_id in seen_ids:
                    continue
                seen_ids.add(item_id)

                license_info = repo.get("license") or {}
                license_name = (
                    license_info.get("spdx_id")
                    or license_info.get("name")
                    or "Không rõ"
                )
                if license_name == "NOASSERTION":
                    license_name = "Custom"

                topics = [str(t) for t in (repo.get("topics") or [])][:6]
                language = repo.get("language")
                if language and language not in topics:
                    topics.append(str(language))

                items.append(
                    RawItem(
                        id=item_id,
                        source=self.name,
                        title=full_name,
                        url=html_url,
                        description=(repo.get("description") or "").strip()[:600],
                        item_type="Repo",
                        stars_or_likes=int(repo.get("stargazers_count") or 0),
                        license=license_name,
                        published_at=_parse_iso_datetime(
                            repo.get("created_at") or repo.get("pushed_at")
                        ),
                        tags=topics[:6],
                        extra={
                            "language": language,
                            "forks": repo.get("forks_count", 0),
                        },
                    )
                )

        logger.info("Fetched %d unique items from %s", len(items), self.name)
        return items
