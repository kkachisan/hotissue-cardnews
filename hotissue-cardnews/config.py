from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    project_root: Path = Path(__file__).resolve().parent
    output_dir: Path = project_root / "output"
    output_data_dir: Path = output_dir / "data"
    output_images_dir: Path = output_dir / "images"
    output_articles_dir: Path = output_dir / "articles"
    assets_dir: Path = project_root / "assets"
    templates_dir: Path = project_root / "templates"

    daum_cafe_hot_url: str = "https://top.cafe.daum.net/"
    daum_cafe_popular_api_url: str = "https://top.cafe.daum.net/_c21_/api/v3/popular/article"
    request_timeout_seconds: int = 15
    user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0 Safari/537.36"
    )

    openai_api_key: str | None = os.getenv("OPENAI_API_KEY")

    card_width: int = 1080
    card_height: int = 1350

    def ensure_directories(self) -> None:
        for path in (
            self.output_dir,
            self.output_data_dir,
            self.output_images_dir,
            self.output_articles_dir,
            self.assets_dir,
            self.templates_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)


settings = Settings()
