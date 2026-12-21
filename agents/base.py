from __future__ import annotations

from pathlib import Path
from autogen_agentchat.agents import AssistantAgent

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


def load_prompt(name: str) -> str:
    return (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8").strip()


def create_agent(name: str, model_client) -> AssistantAgent:
    return AssistantAgent(
        name=name,
        model_client=model_client,
        system_message=load_prompt(name.lower()),
    )