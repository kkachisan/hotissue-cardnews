from __future__ import annotations

import typer
from loguru import logger

from config import settings
from crawler.article import ArticleCrawler
from crawler.ranking import RankingCrawler

app = typer.Typer(help="Collect Daum Cafe hot article text and images.")


@app.command()
def run() -> None:
    """Test one article from the Daum Cafe TOP10 ranking."""
    settings.ensure_directories()

    ranking_crawler = RankingCrawler()
    article_crawler = ArticleCrawler()

    logger.info("Fetching Daum Cafe TOP10 ranking")
    ranking = ranking_crawler.fetch_top10()
    if not ranking:
        raise RuntimeError("No ranking articles were returned from Daum Cafe.")

    article = ranking[0]
    logger.info("Testing rank #{}: {}", article.rank, article.title)

    result = article_crawler.collect(article)

    logger.info("Saved body text: {}", settings.output_data_dir / "article_body.txt")
    if result.thumbnail_path:
        logger.info("Saved thumbnail: {}", result.thumbnail_path)
    logger.info("Saved {} article images: {}", len(result.image_paths), settings.output_images_dir)


if __name__ == "__main__":
    app()
