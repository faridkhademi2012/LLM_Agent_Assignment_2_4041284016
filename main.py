from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from core.config import Settings, make_model_client
from core.request import normalize_input
from core.orchestrator import run_workflow
from agents.author import create_author
from agents.editor import create_editor
from agents.storyteller import create_storyteller


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_log(story_id: str, trace: list[str]) -> Path:
    log_dir = Path("logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    safe_id = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in (story_id or "story"))
    log_path = log_dir / f"{safe_id}.log"
    log_path.write_text("\n\n".join(trace), encoding="utf-8")
    return log_path


async def main_async(input_path: Path, output_path: Path) -> None:
    source = load_json(input_path)
    data = normalize_input(source)

    settings = Settings.from_env()
    clients = (
        make_model_client(settings, settings.author_temperature),
        make_model_client(settings, settings.editor_temperature),
        make_model_client(settings, settings.storyteller_temperature),
    )
    agents = (
        create_author(clients[0]),
        create_editor(clients[1]),
        create_storyteller(clients[2]),
    )
    try:
        result, trace = await run_workflow(
            data, agents[0], agents[1], agents[2],
            max_revisions=settings.max_revisions,
        )
    finally:
        for client in clients:
            try:
                await client.close()
            except Exception:
                pass

    log_path = save_log(data.get("story_id", "story"), trace)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Story saved to: {output_path}")
    print(f"Execution log saved to: {log_path}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Multi-agent personalized children's story generator (Grok / xAI)"
    )
    parser.add_argument("--input", required=True, help="Path to input JSON")
    parser.add_argument("--output", required=True, help="Path to output JSON")
    args = parser.parse_args()

    asyncio.run(main_async(Path(args.input), Path(args.output)))


if __name__ == "__main__":
    main()