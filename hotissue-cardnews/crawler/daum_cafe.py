from __future__ import annotations

from bs4 import BeautifulSoup
from loguru import logger
import requests

from config import settings
from crawler.base import SourcePost


class DaumCafeCrawler:
    """Collect popular Daum Cafe posts.

    The selector map is intentionally isolated here because Daum can change
    markup without affecting downstream AI planning or rendering.
    """

    def __init__(self, hot_url: str | None = None) -> None:
        self.hot_url = hot_url or settings.daum_cafe_hot_url
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": settings.user_agent})

    def fetch_hot_posts(self, limit: int = 10) -> list[SourcePost]:
        response = self.session.get(self.hot_url, timeout=settings.request_timeout_seconds)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "lxml")
        posts = self._parse_hot_posts(soup, limit=limit)
        logger.info("Collected {} Daum Cafe posts", len(posts))
        return posts

    def _parse_hot_posts(self, soup: BeautifulSoup, limit: int) -> list[SourcePost]:
        candidates = soup.select("a[href]")
        posts: list[SourcePost] = []

        for link in candidates:
            title = " ".join(link.get_text(" ", strip=True).split())
            href = link.get("href")

            if not title or not href:
                continue
            if "cafe.daum.net" not in href and not href.startswith("/"):
                continue

            url = href if href.startswith("http") else f"https://top.cafe.daum.net{href}"
            posts.append(
                SourcePost(
                    source="daum_cafe",
                    title=title,
                    url=url,
                    rank=len(posts) + 1,
                    metadata={"raw_href": href},
                )
            )

            if len(posts) >= limit:
                break

        return posts
