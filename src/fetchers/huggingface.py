"""Hugging Face fetcher plugins: Trending Models & Daily Papers."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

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


def _extract_hf_license(tags: list[str], card_data: dict[str, Any] | None = None) -> str:
    if isinstance(card_data, dict) and card_data.get("license"):
        lic = card_data["license"]
        if isinstance(lic, list):
            return ", ".join(str(x) for x in lic)
        return str(lic)
    for tag in tags:
        if tag.startswith("license:"):
            return tag.split(":", 1)[1].upper()
    return "Không rõ"


@FetcherRegistry.register("huggingface_models")
class HuggingFaceModelsFetcher(BaseFetcher):
    """Fetch trending models from Hugging Face public API."""

    def fetch(self) -> list[RawItem]:
        limit = int(self.get_extra("limit", 30))
        sort = str(self.get_extra("sort", "trendingScore"))
        params = {
            "sort": sort,
            "direction": "-1",
            "limit": limit,
        }
        response = self.http_get(self.config.api_url, params=params)
        payload = response.json()
        if not isinstance(payload, list):
            raise ValueError("Unexpected Hugging Face models API response format.")

        items: list[RawItem] = []
        for entry in payload:
            model_id = entry.get("id") or entry.get("modelId")
            if not model_id:
                continue
            tags = [str(t) for t in (entry.get("tags") or [])]
            pipeline_tag = entry.get("pipeline_tag") or ""
            downloads = entry.get("downloads", 0)
            likes = int(entry.get("likes") or 0)
            license_name = _extract_hf_license(tags, entry.get("cardData"))

            desc_parts = []
            if pipeline_tag:
                desc_parts.append(f"Task: {pipeline_tag}")
            if downloads:
                desc_parts.append(f"Downloads: {downloads:,}")
            useful_tags = [
                t for t in tags
                if not t.startswith(("region:", "license:", "arxiv:", "base_model:"))
            ][:8]
            if useful_tags:
                desc_parts.append(f"Tags: {', '.join(useful_tags)}")

            items.append(
                RawItem(
                    id=f"hf-model:{model_id}",
                    source=self.name,
                    title=model_id,
                    url=f"https://huggingface.co/{model_id}",
                    description=" | ".join(desc_parts) or "Trending model on Hugging Face",
                    item_type="Model",
                    stars_or_likes=likes,
                    license=license_name,
                    published_at=_parse_iso_datetime(
                        entry.get("createdAt") or entry.get("lastModified")
                    ),
                    tags=useful_tags[:6],
                    extra={"pipeline_tag": pipeline_tag, "downloads": downloads},
                )
            )
        logger.info("Fetched %d items from %s", len(items), self.name)
        return items


@FetcherRegistry.register("huggingface_papers")
class HuggingFacePapersFetcher(BaseFetcher):
    """Fetch Daily Papers from Hugging Face public API."""

    def fetch(self) -> list[RawItem]:
        limit = int(self.get_extra("limit", 25))
        response = self.http_get(self.config.api_url)
        payload = response.json()
        if not isinstance(payload, list):
            raise ValueError("Unexpected Hugging Face daily_papers API response format.")

        items: list[RawItem] = []
        for entry in payload[:limit]:
            paper = entry.get("paper") if isinstance(entry.get("paper"), dict) else entry
            paper_id = paper.get("id")
            title = (entry.get("title") or paper.get("title") or "").strip()
            if not paper_id or not title:
                continue

            summary = (entry.get("summary") or paper.get("summary") or "").strip()
            upvotes = int(paper.get("upvotes") or entry.get("upvotes") or 0)
            published = _parse_iso_datetime(
                entry.get("publishedAt") or paper.get("publishedAt")
            )
            ai_keywords = paper.get("ai_keywords") or []
            tags = [str(k) for k in ai_keywords[:6]] if isinstance(ai_keywords, list) else []

            items.append(
                RawItem(
                    id=f"hf-paper:{paper_id}",
                    source=self.name,
                    title=title,
                    url=f"https://huggingface.co/papers/{paper_id}",
                    description=summary[:600],
                    item_type="Paper",
                    stars_or_likes=upvotes,
                    license="arXiv / Open Access",
                    published_at=published,
                    tags=tags,
                    extra={"arxiv_id": paper_id},
                )
            )
        logger.info("Fetched %d items from %s", len(items), self.name)
        return items
