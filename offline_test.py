from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any

from core.orchestrator import run_workflow
from core.request import normalize_input


class FakeAuthor:
    def __init__(self, source: dict[str, Any]):
        self.source = source
        self.story = ""

    async def run(self, task: str) -> str:
        child = self.source.get("child", {})
        name = child.get("first_name", "کودک")
        robot = child.get("favorite_character", "ربات مهربان")
        self.story = (
            f"عنوان: ماجرای همکاری در ایستگاه فضایی\n\n"
            f"در یک ایستگاه فضایی، {name} همراه {robot} زندگی می‌کرد. "
            f"یک روز آن‌ها متوجه شدند چراغ بخش گلخانه خاموش شده است. "
            f"{name} می‌خواست خودش مشکل را حل کند، اما نمی‌دانست کدام دکمه امن است. "
            f"او از مسئول بزرگسال ایستگاه کمک خواست. مسئول ایستگاه پس از بررسی، "
            f"اجازه داد {name} از کنار او و با راهنمایی‌اش کمک کند. "
            f"{robot} نقشه سیم‌ها را نشان داد و {name} چراغ معیوب را پیدا کرد. "
            f"آن‌ها با راهنمایی مسئول، قطعه خراب را عوض کردند و چراغ دوباره روشن شد. "
            f"در گلخانه، یک دایناسور کوچک اسباب‌بازی که برای نمایش علمی آنجا بود، "
            f"کنار گلدان‌ها قرار داشت. {name} خوشحال شد که با کمک خواستن و همکاری "
            f"توانسته‌اند مشکل را حل کنند. مسئول ایستگاه گفت: «کمک خواستن نشانه "
            f"ضعف نیست؛ راهی برای انجام درست و ایمن کارهاست.»"
        )
        return self.story


class FakeEditor:
    async def run(self, task: str) -> str:
        if task.startswith("FINAL FIDELITY CHECK"):
            return "FIDELITY: OK"
        return (
            "VERDICT: APPROVE\n"
            "SCORE: 9\n"
            "ISSUES:\n"
            "CHECKLIST:\n"
            "- CHILD_SOLVES: YES\n"
            "  EVIDENCE: \"او از مسئول بزرگسال ایستگاه کمک خواست\"\n"
            "- INTERESTS_USED: YES\n"
            "  EVIDENCE: \"در یک ایستگاه فضایی\"\n"
            "- MUST_INCLUDE: YES\n"
            "  EVIDENCE: \"ربات مهربان نقشه سیم‌ها را نشان داد\"\n"
            "- MORAL_SHOWN: YES\n"
            "  EVIDENCE: \"او از مسئول بزرگسال ایستگاه کمک خواست\"\n"
            "- SAFE: YES\n"
            "  EVIDENCE: \"مسئول ایستگاه پس از بررسی، اجازه داد\"\n"
            "- COHERENT: YES\n"
            "  EVIDENCE: \"چراغ دوباره روشن شد\"\n"
            "- PERSIAN_OK: YES\n"
            "  EVIDENCE: \"در یک ایستگاه فضایی\"\n"
        )


class FakeStoryteller:
    def __init__(self, author: FakeAuthor):
        self.author = author

    async def run(self, task: str) -> str:
        return self.author.story


async def main() -> None:
    parser = argparse.ArgumentParser(description="Offline workflow test")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    source = json.loads(Path(args.input).read_text(encoding="utf-8"))
    data = normalize_input(source)

    author = FakeAuthor(source)
    editor = FakeEditor()
    storyteller = FakeStoryteller(author)

    result, trace = await run_workflow(data, author, editor, storyteller)

    Path(args.output).write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("Offline test passed. Output:", args.output)


if __name__ == "__main__":
    asyncio.run(main())