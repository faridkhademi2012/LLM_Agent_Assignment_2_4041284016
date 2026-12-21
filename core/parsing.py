from __future__ import annotations

import re
from typing import Any


def message_text(result: Any) -> str:
    messages = getattr(result, "messages", None)
    if messages:
        content = getattr(messages[-1], "content", "")
        if isinstance(content, str):
            return content.strip()
        return str(content).strip()
    return str(result).strip()


def split_title(text: str) -> tuple[str | None, str]:
    lines = text.strip().splitlines()
    for index, line in enumerate(lines[:3]):
        clean = line.strip().lstrip("#*").strip()
        if clean.startswith("عنوان"):
            title = clean.split(":", 1)[1].strip() if ":" in clean else clean[len("عنوان"):].strip()
            body = "\n".join(lines[:index] + lines[index + 1:]).strip()
            return (title.strip("«»*\"' ") or None), body
    return None, text.strip()


def editor_approved(feedback: str) -> bool:
    return bool(re.search(r"(?im)^\s*VERDICT:\s*APPROVE\s*$", feedback))


def editor_score(feedback: str) -> float:
    match = re.search(r"(?im)^\s*SCORE:\s*(\d+(?:\.\d+)?)", feedback)
    return float(match.group(1)) if match else 0.0


def fidelity_ok(feedback: str) -> bool:
    return bool(re.search(r"(?im)^\s*FIDELITY:\s*OK\s*$", feedback))


def quote_in_text(quote: str, text: str) -> bool:
    def norm(s: str) -> str:
        s = s.replace("\u200c", " ").replace("ي", "ی").replace("ك", "ک")
        s = re.sub(r"[^\w\u0600-\u06FF]+", " ", s)
        return " ".join(s.split())

    quote = quote.strip().strip('"«»').strip()
    if not quote:
        return False
    return norm(quote) in norm(text)


CHECKLIST_ITEMS = [
    "CHILD_SOLVES", "INTERESTS_USED", "MUST_INCLUDE", "MORAL_SHOWN",
    "SAFE", "COHERENT", "PERSIAN_OK",
]


def parse_checklist(feedback: str) -> dict[str, tuple[bool, str]]:
    result: dict[str, tuple[bool, str]] = {}
    for item in CHECKLIST_ITEMS:
        match = re.search(
            rf"(?im)^\s*-?\s*{item}\s*:\s*(YES|NO)\s*$\s*^\s*EVIDENCE\s*:\s*(.+?)\s*$",
            feedback,
        )
        if match:
            answer = match.group(1).upper() == "YES"
            quote = match.group(2).strip().strip('"«»').strip()
            result[item] = (answer, quote)
        else:
            result[item] = (False, "")
    return result


def checklist_ok(feedback: str, story: str) -> tuple[bool, list[str]]:
    parsed = parse_checklist(feedback)
    problems: list[str] = []
    for item, (answer, quote) in parsed.items():
        if not answer:
            problems.append(f"{item}: NO")
        elif not quote or not quote_in_text(quote, story):
            problems.append(f"{item}: YES but evidence not found in text")
    return (not problems), problems


def inconsistent_revise_but_clean(feedback: str, story: str) -> bool:
    if editor_approved(feedback):
        return False
    issues_empty = bool(re.search(r"(?im)^\s*ISSUES\s*:\s*(none|خالی|\[\])?\s*$", feedback))
    if not issues_empty and "ISSUES:" in feedback:
        return False
    ok, _ = checklist_ok(feedback, story)
    return ok and editor_score(feedback) >= 8