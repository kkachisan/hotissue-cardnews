from __future__ import annotations

import json
from pathlib import Path
import textwrap
from typing import Any

from PIL import Image, ImageDraw, ImageFont, ImageOps

from ai.plan_validator import validate_card_plan
from config import settings

WIDTH = 1080
HEIGHT = 1350
MARGIN = 70
FONT_REGULAR = Path("C:/Windows/Fonts/malgun.ttf")
FONT_BOLD = Path("C:/Windows/Fonts/malgunbd.ttf")

BG = (6, 6, 7)
WHITE = (255, 252, 243)
MUTED = (202, 196, 185)
ORANGE = (235, 111, 55)
YELLOW = (255, 203, 79)
PANEL = (21, 22, 24)


class CardNewsRenderer:
    """Render 12 Instagram feed cards from output/data/card_plan.json."""

    def __init__(self, output_dir: Path | None = None) -> None:
        self.output_dir = output_dir or settings.output_dir / "cards"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def render(self, plan_path: Path | None = None) -> list[Path]:
        plan_path = plan_path or settings.output_data_dir / "card_plan.json"
        plan = validate_card_plan(json.loads(plan_path.read_text(encoding="utf-8")))

        paths = [self._save_card(self._render_cover(plan["cover"]), 1)]

        ranking_cards = sorted(plan.get("ranking_cards", []), key=lambda item: int(item.get("rank", 0)), reverse=True)
        for offset, card in enumerate(ranking_cards[:10], start=2):
            paths.append(self._save_card(self._render_ranking_card(card), offset))

        paths.append(self._save_card(self._render_ending(plan["ending"]), 12))
        return paths

    def _render_cover(self, cover: dict[str, Any]) -> Image.Image:
        image = self._new_canvas()
        draw = ImageDraw.Draw(image)
        self._draw_noise_lines(draw)
        self._draw_top10_visual(draw)

        draw.text((MARGIN, 76), "COMMUNITY HOT ISSUE TOP 10", fill=YELLOW, font=self._font(28, bold=True))
        self._draw_pop_text(draw, cover.get("title", ""), (MARGIN, 260), self._font(78, bold=True), width=12, line_height=92)
        self._draw_pop_text(draw, cover.get("subtitle", ""), (MARGIN, 600), self._font(42, bold=True), width=18, line_height=54, shadow_offset=(3, 3))

        self._draw_wrapped_text(
            draw,
            "지금 커뮤니티에서 가장 뜨거운 글만 골라 담았어요.",
            (MARGIN, 760),
            self._font(35),
            width=22,
            fill=MUTED,
            line_height=54,
        )
        draw.rounded_rectangle((MARGIN, 1115, WIDTH - MARGIN, 1218), radius=34, outline=ORANGE, width=3)
        draw.text((MARGIN + 38, 1144), "SWIPE  |  오늘의 TOP 10", fill=WHITE, font=self._font(36, bold=True))
        return image

    def _render_ranking_card(self, card: dict[str, Any]) -> Image.Image:
        image = self._new_canvas()
        draw = ImageDraw.Draw(image)
        self._draw_noise_lines(draw, subtle=True)

        rank = int(card.get("rank", 0))
        image_paths = [settings.project_root / path for path in card.get("image_paths", [])]
        image_paths = [path for path in image_paths if path.exists()][:9]

        self._draw_rank_header(draw, rank, card.get("type", "ISSUE"), card.get("layout_hint", "TEXT_FOCUS"))

        title_bottom = self._draw_pop_text(
            draw,
            card.get("hook_title", ""),
            (MARGIN, 130),
            self._font(54, bold=True),
            width=17,
            line_height=66,
            max_lines=3,
        )
        sub_y = min(max(title_bottom + 18, 286), 330)
        self._draw_wrapped_text(
            draw,
            card.get("sub_text", ""),
            (MARGIN, sub_y),
            self._font(28),
            width=31,
            fill=MUTED,
            line_height=42,
            max_lines=2,
        )

        collage_box = (MARGIN, 430, WIDTH - MARGIN, 860)
        if image_paths:
            self._draw_overlap_collage(image, image_paths, collage_box)
        else:
            self._draw_text_focus_box(draw, collage_box, card.get("type", "ISSUE"))

        self._draw_reactions(draw, card.get("comment_reactions", [])[:3])
        return image

    def _render_ending(self, ending: dict[str, Any]) -> Image.Image:
        image = self._new_canvas()
        draw = ImageDraw.Draw(image)
        self._draw_noise_lines(draw)

        draw.text((MARGIN, 118), "NEXT DROP", fill=YELLOW, font=self._font(34, bold=True))
        self._draw_pop_text(draw, ending.get("title", ""), (MARGIN, 310), self._font(72, bold=True), width=12, line_height=86)
        self._draw_wrapped_text(draw, ending.get("body", ""), (MARGIN, 560), self._font(34), 23, MUTED, 54)

        draw.rounded_rectangle((MARGIN, 810, WIDTH - MARGIN, 960), radius=36, fill=(18, 18, 20), outline=ORANGE, width=4)
        draw.text((MARGIN + 42, 842), "6시간 뒤 다시 업데이트", fill=WHITE, font=self._font(42, bold=True))
        draw.text((MARGIN + 42, 900), "저장해두고 다음 이슈도 확인해요", fill=MUTED, font=self._font(27))

        draw.rounded_rectangle((MARGIN, 1045, WIDTH - MARGIN, 1164), radius=34, fill=ORANGE)
        draw.text((MARGIN + 42, 1078), "팔로우하면 핫이슈만 쏙 모아드려요", fill=BG, font=self._font(34, bold=True))
        draw.text((MARGIN, 1240), "COMMUNITY HOT ISSUE / CARD NEWS", fill=(118, 118, 122), font=self._font(24))
        return image

    def _draw_overlap_collage(self, canvas: Image.Image, image_paths: list[Path], box: tuple[int, int, int, int]) -> None:
        draw = ImageDraw.Draw(canvas)
        x1, y1, x2, y2 = box
        draw.rounded_rectangle((x1 - 14, y1 - 14, x2 + 14, y2 + 14), radius=34, fill=PANEL)

        count = min(len(image_paths), 9)
        slots = self._collage_slots(count, box)
        for index, path in enumerate(image_paths[:count]):
            slot = slots[index]
            try:
                photo = Image.open(path).convert("RGB")
                photo = self._resize_contain(photo, slot[2] - slot[0], slot[3] - slot[1])
            except Exception:
                continue

            px = slot[0] + (slot[2] - slot[0] - photo.width) // 2
            py = slot[1] + (slot[3] - slot[1] - photo.height) // 2
            frame = (px - 8, py - 8, px + photo.width + 8, py + photo.height + 8)
            draw.rounded_rectangle(frame, radius=20, fill=WHITE)
            canvas.paste(photo, (px, py))

    def _collage_slots(self, count: int, box: tuple[int, int, int, int]) -> list[tuple[int, int, int, int]]:
        x1, y1, x2, y2 = box
        if count == 1:
            return [(x1 + 90, y1 + 10, x2 - 90, y2 - 10)]
        if count == 2:
            return [(x1 + 18, y1 + 40, x1 + 500, y2 - 36), (x1 + 430, y1 + 8, x2 - 18, y2 - 66)]
        if count <= 4:
            return [
                (x1 + 10, y1 + 10, x1 + 474, y1 + 254),
                (x1 + 438, y1 + 42, x2 - 10, y1 + 292),
                (x1 + 42, y1 + 220, x1 + 520, y2 - 10),
                (x1 + 512, y1 + 250, x2 - 34, y2 - 22),
            ][:count]

        slots: list[tuple[int, int, int, int]] = []
        w, h = 300, 188
        for row in range(3):
            for col in range(3):
                left = x1 + 18 + col * 292 + (24 if row % 2 else 0)
                top = y1 + 10 + row * 136
                slots.append((left, top, left + w, top + h))
        return slots[:count]

    def _draw_reactions(self, draw: ImageDraw.ImageDraw, reactions: list[str]) -> None:
        y = 915
        for index in range(3):
            text = reactions[index] if index < len(reactions) else ""
            draw.rounded_rectangle((MARGIN, y, WIDTH - MARGIN, y + 112), radius=30, fill=(18, 18, 20), outline=(58, 58, 62), width=2)
            draw.ellipse((MARGIN + 28, y + 38, MARGIN + 52, y + 62), fill=ORANGE)
            self._draw_wrapped_text(draw, text, (MARGIN + 72, y + 24), self._font(25), 32, WHITE, 34, max_lines=2)
            y += 126

    def _draw_rank_header(self, draw: ImageDraw.ImageDraw, rank: int, card_type: str, layout_hint: str) -> None:
        draw.rounded_rectangle((MARGIN, 50, MARGIN + 142, 104), radius=24, fill=ORANGE)
        draw.text((MARGIN + 28, 58), f"{rank}위", fill=BG, font=self._font(31, bold=True))
        draw.text((MARGIN + 166, 64), card_type, fill=YELLOW, font=self._font(24, bold=True))
        draw.text((WIDTH - MARGIN - 90, 68), layout_hint[:1], fill=(82, 82, 86), font=self._font(18))

    def _draw_text_focus_box(self, draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], label: str) -> None:
        draw.rounded_rectangle(box, radius=34, fill=PANEL, outline=ORANGE, width=4)
        self._draw_pop_text(draw, label, (box[0] + 48, box[1] + 160), self._font(76, bold=True), 10, 88)

    def _draw_top10_visual(self, draw: ImageDraw.ImageDraw) -> None:
        for index in range(10):
            x = MARGIN + (index % 5) * 178
            y = 900 + (index // 5) * 82
            fill = ORANGE if index < 5 else (32, 32, 35)
            outline = YELLOW if index in {0, 9} else (62, 62, 66)
            draw.rounded_rectangle((x, y, x + 130, y + 48), radius=18, fill=fill, outline=outline, width=2)
            draw.text((x + 42, y + 8), str(index + 1), fill=BG if index < 5 else WHITE, font=self._font(24, bold=True))

    def _draw_noise_lines(self, draw: ImageDraw.ImageDraw, subtle: bool = False) -> None:
        color = (18, 18, 20) if subtle else (24, 24, 27)
        for y in range(0, HEIGHT, 92):
            draw.line((0, y, WIDTH, y + 40), fill=color, width=1)

    def _draw_pop_text(
        self,
        draw: ImageDraw.ImageDraw,
        text: str,
        xy: tuple[int, int],
        font: ImageFont.FreeTypeFont,
        width: int,
        line_height: int,
        max_lines: int | None = None,
        shadow_offset: tuple[int, int] = (5, 5),
    ) -> int:
        y = xy[1]
        lines = self._wrap_text(text, width)
        if max_lines is not None:
            lines = lines[:max_lines]
        for line in lines:
            draw.text((xy[0] + shadow_offset[0], y + shadow_offset[1]), line, fill=ORANGE, font=font)
            draw.text((xy[0], y), line, fill=WHITE, font=font, stroke_width=1, stroke_fill=(10, 10, 10))
            y += line_height
        return y

    def _draw_wrapped_text(
        self,
        draw: ImageDraw.ImageDraw,
        text: str,
        xy: tuple[int, int],
        font: ImageFont.FreeTypeFont,
        width: int,
        fill: tuple[int, int, int],
        line_height: int,
        max_lines: int | None = None,
    ) -> int:
        y = xy[1]
        lines = self._wrap_text(text, width)
        if max_lines is not None:
            lines = lines[:max_lines]
        for line in lines:
            draw.text((xy[0], y), line, fill=fill, font=font)
            y += line_height
        return y

    def _wrap_text(self, text: str, width: int) -> list[str]:
        lines: list[str] = []
        for paragraph in str(text).splitlines() or [""]:
            lines.extend(textwrap.wrap(paragraph, width=width, break_long_words=False) or [""])
        return lines

    def _resize_contain(self, image: Image.Image, max_width: int, max_height: int) -> Image.Image:
        image = image.copy()
        image.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
        return image

    def _font(self, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
        return ImageFont.truetype(str(FONT_BOLD if bold else FONT_REGULAR), size=size)

    def _new_canvas(self) -> Image.Image:
        return Image.new("RGB", (WIDTH, HEIGHT), color=BG)

    def _save_card(self, image: Image.Image, index: int) -> Path:
        path = self.output_dir / f"card_{index:02d}.png"
        image.save(path)
        return path


def main() -> None:
    paths = CardNewsRenderer().render()
    for path in paths:
        print(path)


if __name__ == "__main__":
    main()
