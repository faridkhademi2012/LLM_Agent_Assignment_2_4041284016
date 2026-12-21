from __future__ import annotations

import re
from typing import Any


def count_words(text: str) -> int:
    return len(re.findall(
        r"[A-Za-z]+(?:['’-][A-Za-z]+)*"
        r"|[\u0621-\u063A\u0641-\u064A\u066E-\u06D3\u06FA-\u06FC\u0750-\u077F\u08A0-\u08C9\uFB50-\uFDFF\uFE70-\uFEFF]+"
        r"(?:[‌\u0621-\u063A\u0641-\u064A\u066E-\u06D3\u06FA-\u06FC\u0750-\u077F\u08A0-\u08C9\uFB50-\uFDFF\uFE70-\uFEFF]+)*"
        r"|\d+",
        text,
    ))


def latin_words(text: str) -> list[str]:
    return sorted(set(re.findall(r"[A-Za-z]{2,}", text)))


def automatic_problems(story: str, length: tuple[int, int, int] | None) -> list[str]:
    problems: list[str] = []
    if length:
        count = count_words(story)
        target, low, high = length
        if count < low:
            problems.append(
                f"Story has {count} words; the allowed range is {low}-{high}. "
                f"Add about {low - count + 20} words of real scene content (no padding)."
            )
        elif count > high:
            problems.append(
                f"Story has {count} words; the allowed range is {low}-{high}. "
                f"Remove about {count - high + 20} words without dropping key events."
            )
    latin = latin_words(story)
    if latin:
        problems.append("Latin-script words must be replaced with Persian: " + ", ".join(latin[:10]))
    return problems


def adult_present(story: str, age: int | None) -> bool:
    if age is None or age > 8:
        return True
    adult_words = [
        "مامان", "بابا", "مادر", "پدر", "معلم", "دکتر", "مسئول",
        "خانم", "آقا", "مربی", "پرستار", "بزرگسال", "سرپرست",
    ]
    return any(w in story for w in adult_words)


PERSIAN_WORD = r"[\u0621-\u063A\u0641-\u064A\u066E-\u06D3\u06FA-\u06FC\u0750-\u077F\u08A0-\u08C9\u200c]+"


def story_character_names(story: str, data: dict[str, Any]) -> list[str]:
    names: list[str] = []

    def add_name(name: str) -> None:
        name = name.strip(" \t،؛:«»\"'()[]{}")
        if name and name not in names:
            names.append(name)

    child = data.get("child", {})
    for name in (child.get("first_name"), child.get("favorite_character")):
        if isinstance(name, str) and name.strip() and name in story:
            add_name(name)

    patterns = [
        rf"(?:من|اسم\s+من|نام\s+من)\s+({PERSIAN_WORD})\s+هستم",
        rf"(?:خانم|آقا|آقای|دکتر|استاد)\s+({PERSIAN_WORD})",
        rf"(?:ربات|دایناسور|پسر|دختر|دوست|شخصیت)ی?\s+(?:مهربان\s+)?(?:به\s+نام|نامش|اسمش)\s*(?:[«\"']({PERSIAN_WORD}(?:\s+{PERSIAN_WORD}){{0,2}})[»\"']|({PERSIAN_WORD}))",
        rf"ربات[^،؛:!?؟\n]{{0,40}}[،:؛]\s*[«\"']({PERSIAN_WORD}(?:\s+{PERSIAN_WORD}){{0,2}})[»\"']?",
    ]
    for pattern in patterns:
        for match in re.finditer(pattern, story):
            captured = match.group(1)
            if captured is None and match.lastindex and match.lastindex >= 2:
                captured = match.group(2)
            add_name(captured or "")
    return names


def missing_character_names(source_story: str, narrated_story: str, data: dict[str, Any]) -> list[str]:
    return [
        name for name in story_character_names(source_story, data)
        if name not in narrated_story
    ]