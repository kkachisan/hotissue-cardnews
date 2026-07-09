from __future__ import annotations

from datetime import datetime
from typing import Protocol

from pydantic import BaseModel, Field, HttpUrl


class SourcePost(BaseModel):
    source: str
    title: str
    url: HttpUrl | str
    author: str | None = None
    summary: str | None = None
    body: str | None = None
    rank: int | None = None
    collected_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class Crawler(Protocol):
    def fetch_hot_posts(self, limit: int = 10) -> list[SourcePost]:
        """Collect hot posts from a source."""
