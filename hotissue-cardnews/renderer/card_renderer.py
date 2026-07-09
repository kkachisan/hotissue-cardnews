from __future__ import annotations

import json
from pathlib import Path
import textwrap
from typing import Any

from PIL import Image, ImageDraw, ImageFont, ImageOps

from config import settings

WIDTH = 1080
HEIGHT = 1350
MARGIN = 72
FONT_REGULAR = Path("C:/Windows/Fonts/malgun.ttf")
FONT_BOLD = Path("C:/Windows/Fonts/malgunbd.ttf")


class CardNewsRenderer:
    """Render 12 Instagram feed cards from output/data/card_plan.json."""

    def __init__(self, output_dir: Path | None = None) -> None:
        self.output_dir = output_dir or settings.output_dir / "cards"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def render(self, plan_path: Path | None = None) -> list[Path]:
        plan_path = plan_path or settings.output_data_dir / "card_plan.json"
        plan = json.loads(plan_path.read_text(encoding="utf-8"))

        paths = [
            self._save_card(self._render_cover(plan["cover"]), 1),
        ]

        ranking_cards = sorted(
            plan.get("ranking_cards", []),
            key=lambda item: int(item.get("rank", 0)),
            reverse=True,
        )
        for offset, card in enumerate(ranking_cards[:10], start=2):
            paths.append(self._save_card(self._render_ranking_card(card), offset))

        paths.append(self._save_card(self._render_ending(plan["ending"]), 12))
        return paths

    def _render_cover(self, cover: dict[str, Any]) -> Image.Image:
        image = self._new_canvas((248, 245, 236))
        draw = ImageDraw.Draw(image)

        self._draw_accent_blocks(draw)
        draw.text((MARGIN, 104), "COMMUNITY HOT ISSUE TOP 10", fill=(79, 89, 96), font=self._font(28))
        self._draw_wrapped_text(draw, cover.get("title", ""), (MARGIN, 270), self._font(72, bold=True), 8, (20, 24, 27), 84)
        draw.text((MARGIN, 640), cover.get("subtitle", ""), fill=(232, 82, 67), font=self._font(42, bold=True))
        draw.line((MARGIN, 820, WIDTH - MARGIN, 820), fill=(20, 24, 27), width=4)
        self._draw_wrapped_text(
            draw,
            "오늘 커뮤니티에서 가장 많이 본 이야기만 골라 담았어요.",
            (MARGIN, 880),
            self._font(34),
            22,
            (50, 58, 64),
            52,
        )
        draw.text((MARGIN, 1190), "SWIPE", fill=(20, 24, 27), font=self._font(56, bold=True))
        draw.text((MARGIN + 170, 1212), "10 stories", fill=(79, 89, 96), font=self._font(28))
        return image

    def _render_ranking_card(self, card: dict[str, Any]) -> Image.Image:
        image = self._new_canvas((250, 248, 242))
        draw = ImageDraw.Draw(image)

        rank = int(card.get("rank", 0))
        layout_hint = card.get("layout_hint", "COLLAGE")
        image_paths = [settings.project_root / path for path in card.get("image_paths", [])]
        image_paths = [path for path in image_paths if path.exists()][:9]

        self._draw_rank_badge(draw, rank, layout_hint)
        self._draw_wrapped_text(
            draw,
            card.get("hook_title", ""),
            (MARGIN, 126),
            self._font(58, bold=True),
            13,
            (20, 24, 27),
            70,
        )
        self._draw_wrapped_text(
            draw,
            card.get("sub_text", ""),
            (MARGIN, 280),
            self._font(30),
            25,
            (82, 91, 98),
            44,
        )

        collage_box = (MARGIN, 382, WIDTH - MARGIN, 885)
        if image_paths:
            self._draw_collage(image, image_paths, collage_box)
        else:
            self._draw_text_focus_box(draw, collage_box, card.get("type", "ISSUE"))

        self._draw_reactions(draw, card.get("comment_reactions", [])[:3])
        return image

    def _render_ending(self, ending: dict[str, Any]) -> Image.Image:
        image = self._new_canvas((24, 28, 32))
        draw = ImageDraw.Draw(image)

        draw.rectangle((0, 0, WIDTH, 18), fill=(232, 82, 67))
        draw.text((MARGIN, 180), "NEXT UPDATE", fill=(250, 218, 92), font=self._font(32, bold=True))
        self._draw_wrapped_text(draw, ending.get("title", ""), (MARGIN, 330), self._font(76, bold=True), 11, (248, 245, 236), 88)
        self._draw_wrapped_text(draw, ending.get("body", ""), (MARGIN, 585), self._font(34), 23, (211, 216, 219), 54)

        draw.rounded_rectangle((MARGIN, 880, WIDTH - MARGIN, 1028), radius=34, fill=(248, 245, 236))
        draw.text((MARGIN + 44, 918), "6시간 뒤 다시 업데이트", fill=(20, 24, 27), font=self._font(42, bold=True))
        draw.text((MARGIN, 1188), "COMMUNITY HOT ISSUE", fill=(138, 146, 151), font=self._font(26))
        return image

    def _draw_collage(self, canvas: Image.Image, image_paths: list[Path], box: tuple[int, int, int, int]) -> None:
        draw = ImageDraw.Draw(canvas)
        x1, y1, x2, y2 = box
        draw.rounded_rectangle(box, radius=28, fill=(28, 32, 36))

        count = min(len(image_paths), 9)
        cols = 1 if count == 1 else 2 if count <= 4 else 3
        rows = (count + cols - 1) // cols
        gap = 10
        cell_w = (x2 - x1 - gap * (cols + 1)) // cols
        cell_h = (y2 - y1 - gap * (rows + 1)) // rows

        for index, path in enumerate(image_paths[:count]):
            row = index // cols
            col = index % cols
            cell = (
                x1 + gap + col * (cell_w + gap),
                y1 + gap + row * (cell_h + gap),
                x1 + gap + col * (cell_w + gap) + cell_w,
                y1 + gap + row * (cell_h + gap) + cell_h,
            )
            try:
                photo = Image.open(path).convert("RGB")
                photo = ImageOps.fit(photo, (cell[2] - cell[0], cell[3] - cell[1]), method=Image.Resampling.LANCZOS)
                canvas.paste(photo, (cell[0], cell[1]))
            except Exception:
                draw.rectangle(cell, fill=(210, 214, 216))

    def _draw_reactions(self, draw: ImageDraw.ImageDraw, reactions: list[str]) -> None:
        y = 930
        for index in range(3):
            text = reactions[index] if index < len(reactions) else ""
            fill = (255, 255, 255) if index % 2 == 0 else (238, 242, 244)
            draw.rounded_rectangle((MARGIN, y, WIDTH - MARGIN, y + 104), radius=28, fill=fill)
            draw.ellipse((MARGIN + 26, y + 35, MARGIN + 48, y + 57), fill=(232, 82, 67))
            self._draw_wrapped_text(draw, text, (MARGIN + 70, y + 24), self._font(25), 31, (32, 38, 43), 34)
            y += 122

    def _draw_rank_badge(self, draw: ImageDraw.ImageDraw, rank: int, layout_hint: str) -> None:
        draw.rounded_rectangle((MARGIN, 48, MARGIN + 138, 100), radius=22, fill=(20, 24, 27))
        draw.text((MARGIN + 28, 56), f"{rank}위", fill=(248, 245, 236), font=self._font(30, bold=True))
        draw.text((MARGIN + 164, 58), layout_hint, fill=(232, 82, 67), font=self._font(24, bold=True))

    def _draw_text_focus_box(self, draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], label: str) -> None:
        draw.rounded_rectangle(box, radius=30, fill=(232, 82, 67))
        draw.text((box[0] + 44, box[1] + 205), label, fill=(248, 245, 236), font=self._font(76, bold=True))

    def _draw_accent_blocks(self, draw: ImageDraw.ImageDraw) -> None:
        draw.rectangle((0, 0, WIDTH, 20), fill=(20, 24, 27))
        draw.rectangle((WIDTH - 260, 0, WIDTH, HEIGHT), fill=(232, 82, 67))
        draw.rectangle((WIDTH - 214, 0, WIDTH - 170, HEIGHT), fill=(250, 218, 92))

    def _draw_wrapped_text(
        self,
        draw: ImageDraw.ImageDraw,
        text: str,
        xy: tuple[int, int],
        font: ImageFont.FreeTypeFont,
        width: int,
        fill: tuple[int, int, int],
        line_height: int,
    ) -> int:
        y = xy[1]
        for line in self._wrap_text(text, width):
            draw.text((xy[0], y), line, fill=fill, font=font)
            y += line_height
        return y

    def _wrap_text(self, text: str, width: int) -> list[str]:
        lines: list[str] = []
        for paragraph in str(text).splitlines() or [""]:
            lines.extend(textwrap.wrap(paragraph, width=width, break_long_words=False) or [""])
        return lines

    def _font(self, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
        return ImageFont.truetype(str(FONT_BOLD if bold else FONT_REGULAR), size=size)

    def _new_canvas(self, color: tuple[int, int, int]) -> Image.Image:
        return Image.new("RGB", (WIDTH, HEIGHT), color=color)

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
