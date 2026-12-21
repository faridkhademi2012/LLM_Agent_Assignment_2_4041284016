from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv
from autogen_ext.models.openai import OpenAIChatCompletionClient
from autogen_core.models import ModelFamily

load_dotenv()


@dataclass(frozen=True)
class Settings:
    api_key: str
    base_url: str
    model: str
    author_temperature: float
    editor_temperature: float
    storyteller_temperature: float
    max_revisions: int

    @classmethod
    def from_env(cls) -> "Settings":
        api_key = os.getenv("AVALAI_API_KEY")
        if not api_key:
            raise RuntimeError("AVALAI_API_KEY is not set. Put it in .env")
        return cls(
            api_key=api_key,
            base_url=os.getenv("AVALAI_BASE_URL", "https://api.avalai.ir/v1"),
            model=os.getenv("AVALAI_MODEL", "gpt-4o-mini"),
            author_temperature=float(os.getenv("AUTHOR_TEMPERATURE", "0.85")),
            editor_temperature=float(os.getenv("EDITOR_TEMPERATURE", "0.2")),
            storyteller_temperature=float(os.getenv("STORYTELLER_TEMPERATURE", "0.7")),
            max_revisions=int(os.getenv("MAX_REVISIONS", "2")),
        )


def make_model_client(settings: Settings, temperature: float) -> OpenAIChatCompletionClient:
    return OpenAIChatCompletionClient(
        model=settings.model,
        api_key=settings.api_key,
        base_url=settings.base_url,
        temperature=temperature,
        model_info={
            "vision": False,
            "function_calling": True,
            "json_output": False,
            "family": ModelFamily.UNKNOWN,
            "structured_output": False,
        },
    )