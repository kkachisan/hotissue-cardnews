from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from config import settings
from renderer.image_cleaner import clean_all_article_images


class GPTInputBuilder:
    """Build a compact JSON payload for future GPT summarization."""

    def __init__(self, update_label: str | None = None) -> None:
        self.update_label = update_label or self._default_update_label()

    def build(self) -> dict[str, Any]:
        ranking_path = settings.output_articles_dir / "ranking.json"
        ranking = json.loads(ranking_path.read_text(encoding="utf-8"))
        clean_images = clean_all_article_images()

        return {
            "update_label": self.update_label,
            "articles": [self._build_article(article, clean_images) for article in ranking],
        }

    def save(self, output_path: Path | None = None) -> Path:
        settings.ensure_directories()
        output_path = output_path or settings.output_data_dir / "gpt_input.json"
        payload = self.build()
        output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return output_path

    def _build_article(self, article: dict[str, Any], clean_images: dict[str, list[str]]) -> dict[str, Any]:
        article_dir = Path(article["local_folder"])
        comments = self._read_comments(article_dir / "comments.json")
        images = clean_images.get(article_dir.name, [])

        return {
            "rank": article["rank"],
            "title": article["title"],
            "readUrl": article["readUrl"],
            "body_text": (article_dir / "body_text.txt").read_text(encoding="utf-8"),
            "comments": comments[:10],
            "images": images,
        }

    def _read_comments(self, comments_path: Path) -> list[str]:
        comments = json.loads(comments_path.read_text(encoding="utf-8"))
        return [str(comment.get("text", "")).strip() for comment in comments if comment.get("text")]

    def _to_output_path(self, path: Path) -> str:
        try:
            return path.relative_to(settings.project_root).as_posix()
        except ValueError:
            return path.as_posix()

    def _default_update_label(self) -> str:
        return f"{datetime.now().strftime('%Y.%m.%d')} 아침"
