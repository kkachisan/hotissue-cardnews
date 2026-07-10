from __future__ import annotations

import hashlib
from pathlib import Path
import shutil

from PIL import Image, ImageStat

from config import settings

MIN_WIDTH = 180
MIN_HEIGHT = 180
MIN_FILE_SIZE = 12_000


def clean_all_article_images() -> dict[str, list[str]]:
    """Create per-rank clean_images folders and return relative clean image paths."""
    rank_dirs = sorted(settings.output_articles_dir.glob("rank_*"))
    hash_counts = _collect_hash_counts(rank_dirs)
    cleaned: dict[str, list[str]] = {}

    for rank_dir in rank_dirs:
        clean_paths = clean_article_images(rank_dir, hash_counts=hash_counts)
        cleaned[rank_dir.name] = [_to_output_path(path) for path in clean_paths]

    return cleaned


def clean_article_images(rank_dir: Path, hash_counts: dict[str, int] | None = None) -> list[Path]:
    """Copy usable article images into rank_xx/clean_images."""
    hash_counts = hash_counts or {}
    source_paths = sorted(rank_dir.glob("article_*.jpg"))
    clean_dir = rank_dir / "clean_images"
    clean_dir.mkdir(parents=True, exist_ok=True)

    for old_file in clean_dir.glob("*.jpg"):
        old_file.unlink()

    accepted: list[Path] = []
    for index, source_path in enumerate(source_paths, start=1):
        if not _is_usable_image(source_path):
            continue
        if hash_counts.get(_file_hash(source_path), 0) > 1:
            continue
        if index == 1 and len(source_paths) > 1 and _looks_like_cover_or_logo(source_path):
            continue

        target_path = clean_dir / f"image_{len(accepted) + 1:03d}.jpg"
        shutil.copy2(source_path, target_path)
        accepted.append(target_path)

    return accepted


def _collect_hash_counts(rank_dirs: list[Path]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for rank_dir in rank_dirs:
        for image_path in sorted(rank_dir.glob("article_*.jpg")):
            if not image_path.is_file():
                continue
            digest = _file_hash(image_path)
            counts[digest] = counts.get(digest, 0) + 1
    return counts


def _is_usable_image(path: Path) -> bool:
    if path.stat().st_size < MIN_FILE_SIZE:
        return False

    try:
        with Image.open(path) as image:
            width, height = image.size
            if width < MIN_WIDTH or height < MIN_HEIGHT:
                return False
            stat = ImageStat.Stat(image.convert("L").resize((64, 64)))
            if stat.stddev[0] < 6:
                return False
    except Exception:
        return False

    return True


def _looks_like_cover_or_logo(path: Path) -> bool:
    try:
        with Image.open(path) as image:
            width, height = image.size
            ratio = width / max(height, 1)
            if 0.9 <= ratio <= 1.1 and width <= 1200 and height <= 1200:
                return True
    except Exception:
        return True

    return False


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _to_output_path(path: Path) -> str:
    try:
        return path.relative_to(settings.project_root).as_posix()
    except ValueError:
        return path.as_posix()
