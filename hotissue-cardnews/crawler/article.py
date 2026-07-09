from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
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
    raw_text: str
    image_paths: list[Path]
    comments: list[dict[str, str | int]]
    article_dir: Path


class ArticleCrawler:
    """Open a Daum Cafe article page and save article text/images."""

    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": settings.user_agent})

    def collect(self, article: RankingArticle, article_dir: Path) -> ArticleResult:
        settings.ensure_directories()
        article_dir.mkdir(parents=True, exist_ok=True)

        raw_text, body_image_urls = self._read_article(article.readUrl)
        (article_dir / "article_body.txt").write_text(raw_text, encoding="utf-8")

        body_text = extract_article_body(raw_text)
        (article_dir / "body_text.txt").write_text(body_text, encoding="utf-8")

        image_paths = self._download_body_images(body_image_urls, article_dir)
        comments = extract_top_comments(raw_text, limit=10)
        (article_dir / "comments.json").write_text(
            json.dumps(comments, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        return ArticleResult(
            body_text=body_text,
            raw_text=raw_text,
            image_paths=image_paths,
            comments=comments,
            article_dir=article_dir,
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

    def _download_body_images(self, image_urls: list[str], article_dir: Path) -> list[Path]:
        paths: list[Path] = []
        for index, image_url in enumerate(image_urls, start=1):
            path = article_dir / f"article_{index:03d}.jpg"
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


def extract_article_body(raw_text: str) -> str:
    """Extract only the post body between '게시글 본문내용' and '댓글N/추천해요N/스크랩N'."""
    lines = [_clean_line(line) for line in raw_text.splitlines()]

    body_start = 0
    for index, line in enumerate(lines):
        if line == "게시글 본문내용":
            body_start = index + 1
            break

    reaction_summary_index = _find_reaction_summary(lines, start_index=body_start)
    body_end = reaction_summary_index if reaction_summary_index is not None else len(lines)

    body_lines = [
        line
        for line in lines[body_start:body_end]
        if line and not _is_body_noise_line(line)
    ]
    return "\n".join(body_lines).strip()


def extract_top_comments(raw_text: str, limit: int = 10) -> list[dict[str, str | int]]:
    """Extract comments after '댓글N / 추천해요N / 스크랩N / 댓글'."""
    lines = [_clean_line(line) for line in raw_text.splitlines()]
    comment_header = _find_comment_header(lines)
    if comment_header is None:
        return []

    _, comments_label_index = comment_header
    comments: list[dict[str, str | int]] = []
    seen: set[str] = set()
    index = comments_label_index + 1

    while index < len(lines) and len(comments) < limit:
        line = lines[index]
        if _is_comment_section_end(line):
            break

        if not _is_comment_time_line(line):
            index += 1
            continue

        index += 1
        while index < len(lines) and not lines[index]:
            index += 1

        if index >= len(lines):
            break

        comment_text = lines[index]
        if _is_comment_section_end(comment_text):
            break

        if _is_comment_candidate(comment_text) and comment_text not in seen:
            seen.add(comment_text)
            comments.append({"index": len(comments) + 1, "text": comment_text})

        index += 1

    return comments


def _find_comment_header(lines: list[str], start_index: int = 0) -> tuple[int, int] | None:
    """Return indexes for the comment count line and the final '댓글' label."""
    summary_index = _find_reaction_summary(lines, start_index=start_index)
    if summary_index is None:
        return None

    comments_label_index = summary_index + 3
    if comments_label_index >= len(lines):
        return None
    if lines[comments_label_index] != "댓글":
        return None

    return summary_index, comments_label_index


def _find_reaction_summary(lines: list[str], start_index: int = 0) -> int | None:
    """Find '댓글N / 추천해요N / 스크랩N', which ends the post body."""
    for index in range(start_index, len(lines) - 2):
        if not re.fullmatch(r"댓글\s*\d+", lines[index]):
            continue
        if not re.fullmatch(r"추천해요\s*\d+", lines[index + 1]):
            continue
        if not re.fullmatch(r"스크랩\s*\d*", lines[index + 2]):
            continue
        return index

    return None


def _clean_line(line: str) -> str:
    line = re.sub(r"\s+", " ", line).strip()
    return line.strip("ㆍ·|")


def _is_body_noise_line(line: str) -> bool:
    if line in {"북마크", "공유하기", "기능 더보기", "복사"}:
        return True
    if re.fullmatch(r"댓글\s*\d+", line):
        return True
    if re.fullmatch(r"추천해요\s*\d+", line):
        return True
    if re.fullmatch(r"스크랩\s*\d*", line):
        return True
    return False


def _is_comment_time_line(line: str) -> bool:
    return bool(
        re.fullmatch(r"\d{1,2}:\d{2}(\s*새글)?", line)
        or re.fullmatch(r"\d{2}\.\d{1,2}\.\d{1,2}\s+\d{1,2}:\d{2}(\s*새글)?", line)
        or re.fullmatch(r"\d{4}\.\d{1,2}\.\d{1,2}\s+\d{1,2}:\d{2}(\s*새글)?", line)
    )


def _is_comment_section_end(line: str) -> bool:
    end_markers = (
        "이전 목록으로 이동",
        "다음 목록으로 이동",
        "로그인을 하셔야 댓글에 글을 쓸 수 있습니다.",
        "글자 수",
        "검색 옵션 선택상자",
        "하단 게시글 목록",
        "서비스 약관/정책",
    )
    return any(marker in line for marker in end_markers)


def _is_comment_candidate(line: str) -> bool:
    if len(line) < 2:
        return False
    if _is_comment_time_line(line):
        return False
    if re.fullmatch(r"[\d\s.:/-]+", line):
        return False
    if line in {"댓글", "답글", "등록", "삭제", "수정", "신고"}:
        return False
    return True
