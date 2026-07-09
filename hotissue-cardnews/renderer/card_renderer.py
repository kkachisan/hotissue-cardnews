from __future__ import annotations

from pathlib import Path
import textwrap

from PIL import Image, ImageDraw, ImageFont

from ai.content_planner import CardNewsItem, CardSlide
from config import settings


class CardNewsRenderer:
    """Render Instagram portrait cards from platform-neutral content."""

    def __init__(self, output_dir: Path | None = None) -> None:
        self.output_dir = output_dir or settings.output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def render(self, item: CardNewsItem) -> list[Path]:
        item_dir = self.output_dir / item.id
        item_dir.mkdir(parents=True, exist_ok=True)

        rendered_paths: list[Path] = []
        for index, slide in enumerate(item.slides, start=1):
            path = item_dir / f"{index:02d}.png"
            self._render_slide(slide, path)
            rendered_paths.append(path)

        return rendered_paths

    def _render_slide(self, slide: CardSlide, path: Path) -> None:
        image = Image.new("RGB", (settings.card_width, settings.card_height), color=(246, 246, 242))
        draw = ImageDraw.Draw(image)

        title_font = ImageFont.load_default(size=54)
        body_font = ImageFont.load_default(size=34)

        draw.rectangle((0, 0, settings.card_width, 18), fill=(34, 34, 34))
        draw.text((72, 120), slide.headline, fill=(20, 20, 20), font=title_font)

        y = 280
        for line in textwrap.wrap(slide.body, width=34):
            draw.text((72, y), line, fill=(48, 48, 48), font=body_font)
            y += 54

        image.save(path)
