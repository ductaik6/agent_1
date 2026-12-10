"""arXiv API fetcher plugin for recent AI/CL/CV research papers."""

from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from datetime import datetime

from src.fetchers.base import BaseFetcher, FetcherRegistry
from src.models import RawItem

logger = logging.getLogger(__name__)

ATOM_NS = {"atom": "http://www.w3.org/2005/Atom"}


def _parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None


def _clean_whitespace(text: str | None) -> str:
    if not text:
        return ""
    return " ".join(text.split())


@FetcherRegistry.register("arxiv")
class ArxivFetcher(BaseFetcher):
    """Fetch recent papers from arXiv Atom API filtered by configured categories."""

    def fetch(self) -> list[RawItem]:
        categories = self.get_extra("categories", ["cs.AI", "cs.CL", "cs.CV"])
        max_results = int(self.get_extra("max_results", 25))
        search_query = " OR ".join(f"cat:{cat}" for cat in categories)

        params = {
            "search_query": search_query,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
            "max_results": max_results,
        }
        response = self.http_get(self.config.api_url, params=params)
        root = ET.fromstring(response.text)

        items: list[RawItem] = []
        for entry in root.findall("atom:entry", ATOM_NS):
            raw_id = _clean_whitespace(entry.findtext("atom:id", default="", namespaces=ATOM_NS))
            title = _clean_whitespace(entry.findtext("atom:title", default="", namespaces=ATOM_NS))
            summary = _clean_whitespace(
                entry.findtext("atom:summary", default="", namespaces=ATOM_NS)
            )
            published_str = entry.findtext("atom:published", default="", namespaces=ATOM_NS)

            if not raw_id or not title:
                continue

            short_id = raw_id.rsplit("/", 1)[-1].split("v")[0]
            url = raw_id if raw_id.startswith("http") else f"https://arxiv.org/abs/{short_id}"

            entry_cats = [
                cat_el.attrib.get("term", "")
                for cat_el in entry.findall("atom:category", ATOM_NS)
                if cat_el.attrib.get("term")
            ]

            items.append(
                RawItem(
                    id=f"arxiv:{short_id}",
                    source=self.name,
                    title=title,
                    url=url,
                    description=summary[:600],
                    item_type="Paper",
                    stars_or_likes=0,
                    license="arXiv / Open Access",
                    published_at=_parse_iso_datetime(published_str),
                    tags=entry_cats[:5],
                    extra={"categories": entry_cats},
                )
            )

        logger.info("Fetched %d items from %s", len(items), self.name)
        return items
