from __future__ import annotations

import json

import typer
from loguru import logger

from ai.input_builder import GPTInputBuilder
from config import settings
from crawler.article import ArticleCrawler
from crawler.ranking import RankingCrawler

app = typer.Typer(help="Collect Daum Cafe hot article text and images.")


@app.command()
def run() -> None:
    """Collect article text, images, and comments for the full TOP10 ranking."""
    settings.ensure_directories()

    ranking_crawler = RankingCrawler()
    article_crawler = ArticleCrawler()

    logger.info("Fetching Daum Cafe TOP10 ranking")
    ranking = ranking_crawler.fetch_top10()
    if not ranking:
        raise RuntimeError("No ranking articles were returned from Daum Cafe.")

    ranking_with_folders = []
    for article in ranking:
        article_dir = settings.output_articles_dir / f"rank_{article.rank:02d}"
        article_with_folder = article.with_local_folder(article_dir)
        ranking_with_folders.append(article_with_folder)

    ranking_path = settings.output_articles_dir / "ranking.json"
    ranking_path.write_text(
        json.dumps([article.to_json() for article in ranking_with_folders], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    logger.info("Saved ranking: {}", ranking_path)

    for article in ranking_with_folders:
        article_dir = settings.output_articles_dir / f"rank_{article.rank:02d}"
        logger.info("Collecting rank #{}: {}", article.rank, article.title)
        result = article_crawler.collect(article, article_dir)
        logger.info(
            "Saved rank #{}: body, {} images, {} comments",
            article.rank,
            len(result.image_paths),
            len(result.comments),
        )

    gpt_input_path = GPTInputBuilder().save()
    logger.info("Saved GPT input: {}", gpt_input_path)


if __name__ == "__main__":
    app()
