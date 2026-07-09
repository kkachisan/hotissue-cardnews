from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import requests

from config import settings


@dataclass(frozen=True)
class RankingArticle:
    rank: int
    title: str
    commentCount: int
    readUrl: str
    thumbnail: str | None


class RankingCrawler:
    """Fetch Daum Cafe popular article rankings from the public JSON API."""

    def __init__(self, api_url: str | None = None) -> None:
        self.api_url = api_url or settings.daum_cafe_popular_api_url
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Accept": "application/json, text/plain, */*",
                "Referer": settings.daum_cafe_hot_url,
                "User-Agent": settings.user_agent,
            }
        )

    def fetch_top10(self) -> list[RankingArticle]:
        response = self.session.get(self.api_url, timeout=settings.request_timeout_seconds)
        response.raise_for_status()

        payload = response.json()
        articles = self._extract_articles(payload)
        return [self._to_article(article, index) for index, article in enumerate(articles[:10], start=1)]

    def _extract_articles(self, payload: Any) -> list[dict[str, Any]]:
        if isinstance(payload, list):
            return [item for item in payload if isinstance(item, dict)]

        if not isinstance(payload, dict):
            return []

        for key in ("articles", "articleList", "items", "data"):
            value = payload.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
            if isinstance(value, dict):
                nested = self._extract_articles(value)
                if nested:
                    return nested

        return []

    def _to_article(self, item: dict[str, Any], fallback_rank: int) -> RankingArticle:
        return RankingArticle(
            rank=int(item.get("rank") or item.get("ranking") or fallback_rank),
            title=str(item.get("title") or ""),
            commentCount=int(item.get("commentCount") or item.get("commentCnt") or 0),
            readUrl=str(item.get("readUrl") or item.get("url") or ""),
            thumbnail=item.get("thumbnail") or item.get("thumbnailUrl"),
        )
