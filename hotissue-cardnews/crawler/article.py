from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin

import requests
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from config import settings
from crawler.ranking import RankingArticle


@dataclass(frozen=True)
class ArticleResult:
    body_text: str
    thumbnail_path: Path | None
    image_paths: list[Path]


class ArticleCrawler:
    """Open a Daum Cafe article page and save article text/images."""

    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": settings.user_agent})

    def collect(self, article: RankingArticle) -> ArticleResult:
        settings.ensure_directories()

        body_text, body_image_urls = self._read_article(article.readUrl)
        body_path = settings.output_data_dir / "article_body.txt"
        body_path.write_text(body_text, encoding="utf-8")

        thumbnail_path = self._download_thumbnail(article.thumbnail)
        image_paths = self._download_body_images(body_image_urls)

        return ArticleResult(
            body_text=body_text,
            thumbnail_path=thumbnail_path,
            image_paths=image_paths,
        )

    def _read_article(self, read_url: str) -> tuple[str, list[str]]:
        options = Options()
        options.add_argument("--headless=new")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument(f"--user-agent={settings.user_agent}")

        driver = webdriver.Chrome(options=options)
        try:
            driver.get(read_url)
            wait = WebDriverWait(driver, settings.request_timeout_seconds)
            wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "down")))
            body = wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))

            body_text = body.text.strip()
            image_urls = []
            for image in driver.find_elements(By.TAG_NAME, "img"):
                src = image.get_attribute("src") or ""
                if "cafeattach" in src:
                    image_urls.append(urljoin(read_url, src))

            return body_text, image_urls
        finally:
            driver.quit()

    def _download_thumbnail(self, thumbnail_url: str | None) -> Path | None:
        if not thumbnail_url:
            return None

        path = settings.output_images_dir / "thumbnail.jpg"
        self._download_image(self._normalize_url(thumbnail_url), path)
        return path

    def _download_body_images(self, image_urls: list[str]) -> list[Path]:
        paths: list[Path] = []
        for index, image_url in enumerate(image_urls, start=1):
            path = settings.output_images_dir / f"article_{index:03d}.jpg"
            self._download_image(self._normalize_url(image_url), path)
            paths.append(path)
        return paths

    def _normalize_url(self, url: str) -> str:
        if url.startswith("//"):
            return f"https:{url}"
        return url

    def _download_image(self, image_url: str, path: Path) -> None:
        response = self.session.get(image_url, timeout=settings.request_timeout_seconds)
        response.raise_for_status()
        path.write_bytes(response.content)
