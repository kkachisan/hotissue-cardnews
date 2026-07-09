from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field
from slugify import slugify

from crawler.base import SourcePost


class CardSlide(BaseModel):
    headline: str
    body: str
    visual_hint: str | None = None


class CardNewsItem(BaseModel):
    id: str
    source_post: SourcePost
    title: str
    slides: list[CardSlide]
    created_at: datetime = Field(default_factory=datetime.utcnow)
    formats: dict[str, bool] = Field(default_factory=lambda: {"instagram_card": True, "youtube_shorts": False})


class ContentPlanner:
    """Create platform-neutral story data from crawled posts."""

    def create_card_news(self, post: SourcePost) -> CardNewsItem:
        item_id = slugify(f"{post.rank or 0}-{post.title}")[:80] or "card-news-item"
        summary = post.summary or post.body or "Source post needs summarization."

        return CardNewsItem(
            id=item_id,
            source_post=post,
            title=post.title,
            slides=[
                CardSlide(headline=post.title, body="Why people are talking about this now."),
                CardSlide(headline="Key point", body=summary),
                CardSlide(headline="Source", body=str(post.url)),
            ],
        )
