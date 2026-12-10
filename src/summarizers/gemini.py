"""GeminiSummarizer using google-genai SDK in a single batched API request."""

from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from typing import Any

from src.config import RadarConfig
from src.models import DigestItem, RawItem
from src.summarizers.base import BaseSummarizer

logger = logging.getLogger(__name__)

VALID_ITEM_TYPES = {"Model", "Repo", "Paper"}


def _strip_code_fences(raw_text: str) -> str:
    text = raw_text.strip()
    fence_match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        return fence_match.group(1).strip()
    return text


def _build_compact_candidates(candidates: list[RawItem]) -> list[dict[str, Any]]:
    """Keep payload compact (name, short description, stars/likes, license) to save Free Tier tokens."""
    compact: list[dict[str, Any]] = []
    for item in candidates:
        compact.append(
            {
                "id": item.id,
                "source": item.source,
                "title": item.title,
                "item_type_hint": item.item_type,
                "stars_or_likes": item.stars_or_likes,
                "license": item.license,
                "tags": item.tags[:5],
                "description": item.description[:280],
            }
        )
    return compact


class GeminiSummarizer(BaseSummarizer):
    """Batched single-request summarizer powered by Google Gemini (google-genai)."""

    name = "gemini"

    def __init__(self, config: RadarConfig, api_key: str | None = None) -> None:
        super().__init__(config)
        self.api_key = (api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")).strip()

    def _render_prompt(self, candidates: list[RawItem]) -> str:
        prompt_path = Path(self.config.summarizer.prompt_path)
        if not prompt_path.exists():
            raise FileNotFoundError(f"Prompt template not found: {prompt_path}")

        template = prompt_path.read_text(encoding="utf-8")
        compact_json = json.dumps(
            _build_compact_candidates(candidates),
            ensure_ascii=False,
            indent=2,
        )
        return (
            template.replace("{topics}", ", ".join(self.config.interests.topics))
            .replace("{keywords}", ", ".join(self.config.interests.priority_keywords))
            .replace("{max_items}", str(self.config.app.max_items_per_day))
            .replace("{items}", compact_json)
        )

    def _call_gemini(self, prompt: str) -> str:
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY is not set.")

        from google import genai
        from google.genai import types

        client = genai.Client(api_key=self.api_key)
        response = client.models.generate_content(
            model=self.config.summarizer.model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=self.config.summarizer.temperature,
                max_output_tokens=self.config.summarizer.max_output_tokens,
                response_mime_type="application/json",
            ),
        )
        text = getattr(response, "text", None)
        if not text:
            raise RuntimeError("Gemini returned an empty response.")
        return text

    def summarize(self, candidates: list[RawItem]) -> list[DigestItem]:
        if not candidates:
            return []

        prompt = self._render_prompt(candidates)
        logger.info(
            "Sending %d candidates to Gemini model '%s' in 1 batched request.",
            len(candidates),
            self.config.summarizer.model,
        )
        raw_response = self._call_gemini(prompt)
        cleaned = _strip_code_fences(raw_response)

        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Gemini returned invalid JSON: {exc}") from exc

        raw_items = parsed.get("items") if isinstance(parsed, dict) else parsed
        if not isinstance(raw_items, list):
            raise ValueError("Gemini JSON payload does not contain an 'items' list.")

        candidate_map = {c.id: c for c in candidates}
        digest_items: list[DigestItem] = []
        used_ids: set[str] = set()

        for entry in raw_items:
            if not isinstance(entry, dict):
                continue
            item_id = str(entry.get("id", "")).strip()
            source_item = candidate_map.get(item_id)
            if source_item is None or item_id in used_ids:
                continue
            used_ids.add(item_id)

            raw_type = str(entry.get("item_type", source_item.item_type)).strip()
            item_type = raw_type if raw_type in VALID_ITEM_TYPES else source_item.item_type

            summary_raw = entry.get("summary_vi")
            if isinstance(summary_raw, list):
                summary_bullets = [str(s).strip() for s in summary_raw if str(s).strip()][:3]
            elif isinstance(summary_raw, str) and summary_raw.strip():
                summary_bullets = [summary_raw.strip()]
            else:
                summary_bullets = [source_item.description[:180] or "Dự án AI mới đáng chú ý."]

            why_it_matters = str(entry.get("why_it_matters", "")).strip() or (
                "Phù hợp với các chủ đề AI bạn đang theo dõi."
            )
            hardware_note = str(entry.get("hardware_note", "")).strip() or "Không rõ"
            license_name = str(entry.get("license", "")).strip() or source_item.license or "Không rõ"
            tags_raw = entry.get("tags")
            tags = (
                [str(t).strip() for t in tags_raw if str(t).strip()][:4]
                if isinstance(tags_raw, list)
                else source_item.tags[:4]
            )

            digest_items.append(
                DigestItem(
                    id=source_item.id,
                    source=source_item.source,
                    title=source_item.title,
                    url=source_item.url,
                    stars_or_likes=source_item.stars_or_likes,
                    item_type=item_type,
                    hardware_note=hardware_note,
                    license=license_name,
                    summary_vi=summary_bullets,
                    why_it_matters=why_it_matters,
                    tags=tags,
                    published_at=(
                        source_item.published_at.isoformat() if source_item.published_at else None
                    ),
                )
            )
            if len(digest_items) >= self.config.app.max_items_per_day:
                break

        if not digest_items:
            raise ValueError("Gemini output did not match any valid candidate IDs.")

        logger.info("GeminiSummarizer produced %d digest items.", len(digest_items))
        return digest_items
