from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from openai import OpenAI

from ai.prompt import ANALYZER_PROMPT, EDITOR_PROMPT
from ai.plan_validator import validate_card_plan, validate_ranking_card
from config import settings

DEFAULT_MODEL = "gpt-4o-mini"


class Summarizer:
    """Create card-news plans from gpt_input.json using the OpenAI API."""

    analyzer_prompt = ANALYZER_PROMPT
    editor_prompt = EDITOR_PROMPT

    def __init__(self, model: str = DEFAULT_MODEL) -> None:
        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is not set. Add it to .env first.")

        self.model = model
        self.client = OpenAI(api_key=settings.openai_api_key)

    def analyze(self, article: dict[str, Any]) -> dict[str, Any]:
        content = self._call_json(
            system_prompt=self.analyzer_prompt,
            payload=article,
        )
        return self._parse_json(content)

    def edit(self, article: dict[str, Any], analyzer_result: dict[str, Any]) -> dict[str, Any]:
        payload = {
            "article": article,
            "analyzer_result": analyzer_result,
        }
        content = self._call_json(
            system_prompt=self.editor_prompt,
            payload=payload,
        )
        return self._parse_json(content)

    def build_card_plan(self, input_path: Path | None = None, output_path: Path | None = None) -> Path:
        input_path = input_path or settings.output_data_dir / "gpt_input.json"
        output_path = output_path or settings.output_data_dir / "card_plan.json"

        gpt_input = json.loads(input_path.read_text(encoding="utf-8"))
        ranking_cards: list[dict[str, Any]] = []

        for article in gpt_input.get("articles", []):
            rank = article.get("rank", "unknown")
            try:
                analyzer_result = self.analyze(article)
                editor_result = self.edit(article, analyzer_result)
                editor_result = validate_ranking_card(editor_result, article=article)
                ranking_cards.append(editor_result)
                print(f"[rank {rank}] summarized")
            except Exception as exc:
                print(f"[rank {rank}] failed: {exc}")
                continue

        card_plan = {
            "cover": {
                "title": "현재 커뮤니티 핫이슈 TOP 10",
                "subtitle": gpt_input.get("update_label", ""),
            },
            "ranking_cards": sorted(
                ranking_cards,
                key=lambda item: int(item.get("rank", 0)),
                reverse=True,
            ),
            "ending": {
                "title": "다음 업데이트에서 또 만나요",
                "body": "지금 가장 뜨거운 커뮤니티 글만 모아옵니다.",
            },
        }
        card_plan = validate_card_plan(card_plan, gpt_input=gpt_input)

        settings.ensure_directories()
        output_path.write_text(json.dumps(card_plan, ensure_ascii=False, indent=2), encoding="utf-8")
        return output_path

    def _call_json(self, system_prompt: str, payload: dict[str, Any]) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": json.dumps(payload, ensure_ascii=False),
                },
            ],
        )
        content = response.choices[0].message.content
        if not content:
            raise RuntimeError("OpenAI returned an empty response.")
        return content

    def _parse_json(self, content: str) -> dict[str, Any]:
        content = content.strip()
        if content.startswith("```"):
            content = content.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        parsed = json.loads(content)
        if not isinstance(parsed, dict):
            raise ValueError("OpenAI response JSON must be an object.")
        return parsed


def main() -> None:
    output_path = Summarizer().build_card_plan()
    print(f"saved: {output_path}")


if __name__ == "__main__":
    main()
