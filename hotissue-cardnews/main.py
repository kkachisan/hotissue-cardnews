from __future__ import annotations

import json
from pathlib import Path

import typer
from loguru import logger

from ai.content_planner import ContentPlanner
from config import settings
from crawler.daum_cafe import DaumCafeCrawler
from renderer.card_renderer import CardNewsRenderer

app = typer.Typer(help="Create Instagram card news from hot Daum Cafe posts.")


@app.command()
def run(
    limit: int = typer.Option(5, help="Maximum number of posts to collect."),
    render: bool = typer.Option(True, help="Render card images after planning."),
) -> None:
    """Run the default crawl -> plan -> render pipeline."""
    settings.ensure_directories()

    crawler = DaumCafeCrawler()
    planner = ContentPlanner()
    renderer = CardNewsRenderer()

    logger.info("Collecting hot posts from Daum Cafe")
    posts = crawler.fetch_hot_posts(limit=limit)

    logger.info("Planning card news content")
    card_news_items = [planner.create_card_news(post) for post in posts]

    data_path = settings.output_dir / "card_news_data.json"
    data_path.write_text(
        json.dumps([item.model_dump() for item in card_news_items], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    logger.info("Saved shared content data: {}", data_path)

    if render:
        for item in card_news_items:
            renderer.render(item)
        logger.info("Rendered card news images to {}", settings.output_dir)


if __name__ == "__main__":
    app()
