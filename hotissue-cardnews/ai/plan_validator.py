from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from typing import Any

from config import settings
from renderer.image_cleaner import clean_all_article_images

GENERIC_REACTIONS = (
    "재밌었어요",
    "재미있었어요",
    "충격이네요",
    "의견이 많네요",
    "의견이 많아요",
    "뜨겁네요",
    "신기하네요",
    "화제예요",
    "반응이 폭발",
    "다들 놀라네요",
    "관심이 많네요",
    "다양한 반응",
    "다양한 의견",
    "다양한 유머",
    "커뮤니티 반응",
    "사람들이 궁금",
    "많은 사람들이",
    "누리꾼",
    "바라보고 있어요",
    "웃음을 터뜨",
    "깔깔",
    "감동이에요",
    "신기해요",
    "정말 변하지",
    "자연스럽게",
    "모두",
)

COMMENT_ENDINGS = ("ㅋㅋ", "ㄹㅇ", "인정", "뭐임", "아닌가", "같은데", "했네", "하네", "싶다")


def validate_card_plan(card_plan: dict[str, Any], gpt_input: dict[str, Any] | None = None) -> dict[str, Any]:
    """Normalize image paths, layout hints, and comment reactions."""
    gpt_input = gpt_input or _load_gpt_input()
    articles_by_rank = {int(article["rank"]): article for article in gpt_input.get("articles", [])}
    clean_images_by_rank = _clean_images_by_rank()

    validated_cards = []
    for card in card_plan.get("ranking_cards", []):
        rank = int(card.get("rank", 0))
        article = articles_by_rank.get(rank, {})
        clean_images = clean_images_by_rank.get(rank, [])
        validated_cards.append(validate_ranking_card(card, article=article, clean_images=clean_images))

    card_plan["ranking_cards"] = sorted(
        validated_cards,
        key=lambda item: int(item.get("rank", 0)),
        reverse=True,
    )
    return card_plan


def validate_card_plan_file(input_path: Path | None = None, output_path: Path | None = None) -> Path:
    input_path = input_path or settings.output_data_dir / "card_plan.json"
    output_path = output_path or input_path
    card_plan = json.loads(input_path.read_text(encoding="utf-8"))
    validated = validate_card_plan(card_plan)
    output_path.write_text(json.dumps(validated, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_path


def validate_ranking_card(
    card: dict[str, Any],
    article: dict[str, Any] | None = None,
    clean_images: list[str] | None = None,
) -> dict[str, Any]:
    article = article or {}
    clean_images = clean_images if clean_images is not None else []

    card = dict(card)
    card["rank"] = int(card.get("rank") or article.get("rank") or 0)
    card["type"] = card.get("type") or "INFO"

    image_paths = _filter_image_paths(card.get("image_paths", []), preferred_paths=clean_images)
    card["image_paths"] = image_paths
    if not image_paths:
        card["layout_hint"] = "TEXT_FOCUS"
    else:
        card["layout_hint"] = card.get("layout_hint") or "COLLAGE"

    card["comment_reactions"] = _normalize_reactions(card.get("comment_reactions", []), article, card)
    return card


def _filter_image_paths(image_paths: list[str], preferred_paths: list[str]) -> list[str]:
    candidate_paths = preferred_paths or image_paths
    seen_hashes: set[str] = set()
    filtered: list[str] = []

    for image_path in candidate_paths:
        path = settings.project_root / image_path
        if not path.exists():
            continue

        digest = _file_hash(path)
        if digest in seen_hashes:
            continue

        seen_hashes.add(digest)
        filtered.append(image_path)

    return filtered[:9]


def _normalize_reactions(reactions: list[str], article: dict[str, Any], card: dict[str, Any]) -> list[str]:
    cleaned = [reaction.strip() for reaction in reactions if _is_good_reaction(str(reaction))]
    fallbacks = _reaction_fallbacks(article)

    result: list[str] = []
    seen_keys: set[str] = set()
    for candidate in [*cleaned, *fallbacks]:
        if len(result) >= 3:
            break
        key = _dedupe_key(candidate)
        if key not in seen_keys and _is_good_reaction(candidate):
            result.append(candidate)
            seen_keys.add(key)

    while len(result) < 3:
        result.append(_body_based_reaction(article, card, len(result)))

    return result[:3]


def _is_good_reaction(text: str) -> bool:
    text = _normalize_space(text)
    if len(text) < 10:
        return False
    if _looks_broken_encoding(text):
        return False
    if any(generic in text for generic in GENERIC_REACTIONS):
        return False
    if re.search(r"\d{1,2}:\d{2}|\d{4}\.\d{1,2}\.\d{1,2}|추천|스크랩|댓글\s*\d*", text):
        return False
    if re.fullmatch(r"[\W_]+", text):
        return False
    return True


def _reaction_fallbacks(article: dict[str, Any]) -> list[str]:
    comments = [str(comment).strip() for comment in article.get("comments", []) if str(comment).strip()]
    body_lines = [
        line.strip()
        for line in str(article.get("body_text", "")).splitlines()
        if len(line.strip()) >= 12 and not re.search(r"\d{1,2}:\d{2}|추천|스크랩|댓글", line)
    ]

    fallbacks: list[str] = []
    for comment in comments:
        rewritten = _soft_rewrite_comment(comment)
        if rewritten:
            fallbacks.append(rewritten)

    for line in body_lines[:4]:
        fallbacks.append(_line_reaction(line))

    return fallbacks


def _soft_rewrite_comment(text: str) -> str:
    text = _normalize_space(text)
    text = re.sub(r"^(대댓글|답글|삭제|신고)\s*", "", text)
    text = re.sub(r"\s*\d{1,2}:\d{2}.*$", "", text)
    text = text.strip(" -·")
    if not text or len(text) < 8:
        return ""

    if len(text) > 34:
        text = text[:31].rstrip() + "..."

    if text.endswith(("요", "다", "네", "음", "듯", "?", "!", ".", "…", "...", "ㅋ")):
        return text

    ending = COMMENT_ENDINGS[hash(text) % len(COMMENT_ENDINGS)]
    return f"{text} {ending}"


def _line_reaction(line: str) -> str:
    line = _normalize_space(line)
    if len(line) > 28:
        line = line[:25].rstrip() + "..."
    return f"본문 저 부분 보고 다들 '{line}' 얘기할 듯"


def _body_based_reaction(article: dict[str, Any], card: dict[str, Any], index: int) -> str:
    source = _normalize_space(
        str(card.get("sub_text") or card.get("hook_title") or article.get("body_text") or article.get("title") or "이 글")
    )
    if _looks_broken_encoding(source):
        source = "이 포인트"
    if len(source) > 26:
        source = source[:23].rstrip() + "..."

    fallbacks = [
        f"'{source}' 이 부분은 댓글에서 바로 갈릴 듯",
        "사진이랑 본문 같이 보면 한 번 더 보게 됨",
        "원글 맥락 궁금해서 다시 눌러볼 사람 많겠다",
    ]
    return fallbacks[index % len(fallbacks)]


def _normalize_space(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _dedupe_key(text: str) -> str:
    text = _normalize_space(text)
    text = re.sub(r"[.。…!?\s]+", "", text)
    return text[:18]


def _looks_broken_encoding(text: str) -> bool:
    if not text:
        return False
    cjk_or_kana = len(re.findall(r"[\u3040-\u30ff\u3400-\u9fff]", text))
    hangul = len(re.findall(r"[\uac00-\ud7a3]", text))
    return cjk_or_kana >= 4 and cjk_or_kana > hangul


def _clean_images_by_rank() -> dict[int, list[str]]:
    clean_images = clean_all_article_images()
    result: dict[int, list[str]] = {}
    for rank_name, paths in clean_images.items():
        try:
            rank = int(rank_name.replace("rank_", ""))
        except ValueError:
            continue
        result[rank] = paths
    return result


def _load_gpt_input() -> dict[str, Any]:
    path = settings.output_data_dir / "gpt_input.json"
    if not path.exists():
        return {"articles": []}
    return json.loads(path.read_text(encoding="utf-8"))


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    output_path = validate_card_plan_file()
    print(f"validated: {output_path}")


if __name__ == "__main__":
    main()
