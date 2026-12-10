"""KeywordFallbackSummarizer when LLM API is unavailable or rate-limited."""

from __future__ import annotations

import logging
import math

from src.models import DigestItem, RawItem
from src.summarizers.base import BaseSummarizer

logger = logging.getLogger(__name__)


def _infer_hardware_note(text_lower: str) -> str:
    if any(k in text_lower for k in ("gguf", "quantized", "4bit", "4-bit", "8bit", "edge", "mobile", "1b", "3b", "onnx")):
        return "Nhẹ / chạy được GPU cá nhân hoặc CPU"
    if any(k in text_lower for k in ("7b", "8b", "9b", "14b", "lora", "qlora")):
        return "Chạy được GPU cá nhân"
    if any(k in text_lower for k in ("70b", "72b", "405b", "671b", "moe", "multi-gpu", "h100")):
        return "Cần server lớn"
    return "Không rõ"


class KeywordFallbackSummarizer(BaseSummarizer):
    """Deterministic keyword-scoring fallback that guarantees Top N items with links."""

    name = "keyword_fallback"

    def _score(self, item: RawItem) -> tuple[float, list[str]]:
        haystack = " ".join([item.title, item.description, " ".join(item.tags)]).lower()
        score = 0.0
        matched: list[str] = []

        for kw in self.config.interests.priority_keywords:
            if kw.lower() in haystack:
                score += 5.0
                matched.append(kw)

        for topic in self.config.interests.topics:
            if topic.lower() in haystack:
                score += 3.0
                if topic not in matched:
                    matched.append(topic)

        # Gentle logarithmic popularity boost so high-signal items break ties
        if item.stars_or_likes > 0:
            score += min(4.0, math.log10(item.stars_or_likes + 1))

        return score, matched

    def summarize(self, candidates: list[RawItem]) -> list[DigestItem]:
        if not candidates:
            return []

        scored = [(self._score(item), item) for item in candidates]
        scored.sort(key=lambda pair: (pair[0][0], pair[1].stars_or_likes), reverse=True)

        limit = min(self.config.summarizer.fallback_count, self.config.app.max_items_per_day)
        results: list[DigestItem] = []

        for (score, matched_terms), item in scored[:limit]:
            haystack = f"{item.title} {item.description} {' '.join(item.tags)}".lower()
            desc = item.description.strip() or "Chưa có mô tả chi tiết từ nguồn gốc."
            if len(desc) > 220:
                desc = desc[:217].rstrip() + "..."

            bullets = [f"Mô tả gốc: {desc}"]
            if matched_terms:
                bullets.append(
                    f"Khớp từ khóa/chủ đề ưu tiên: {', '.join(matched_terms[:4])}."
                )
            else:
                bullets.append(
                    f"Nổi bật từ nguồn {item.source} với {item.stars_or_likes:,} lượt thích/sao."
                )

            why = (
                f"Chế độ dự phòng (Keyword Fallback, điểm {score:.1f}): "
                "được chọn tự động vì khớp cấu hình quan tâm của bạn."
            )

            tags = list(dict.fromkeys([*matched_terms[:3], *item.tags[:3]]))[:4]
            results.append(
                DigestItem(
                    id=item.id,
                    source=item.source,
                    title=item.title,
                    url=item.url,
                    stars_or_likes=item.stars_or_likes,
                    item_type=item.item_type,
                    hardware_note=_infer_hardware_note(haystack),
                    license=item.license or "Không rõ",
                    summary_vi=bullets,
                    why_it_matters=why,
                    tags=tags,
                    published_at=item.published_at.isoformat() if item.published_at else None,
                )
            )

        logger.info("KeywordFallbackSummarizer produced %d digest items.", len(results))
        return results
