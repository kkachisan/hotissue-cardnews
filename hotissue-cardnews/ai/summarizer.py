from __future__ import annotations

from ai.prompt import ANALYZER_PROMPT, EDITOR_PROMPT


class Summarizer:
    """Placeholder for future GPT API integration."""

    analyzer_prompt = ANALYZER_PROMPT
    editor_prompt = EDITOR_PROMPT

    def analyze(self, article: dict) -> None:
        raise NotImplementedError("GPT API call is not implemented yet.")

    def edit(self, article: dict, analysis: dict) -> None:
        raise NotImplementedError("GPT API call is not implemented yet.")
