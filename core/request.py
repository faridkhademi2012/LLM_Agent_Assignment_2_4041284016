from __future__ import annotations

import json
import re
from typing import Any

PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

SENSITIVE_KEYS = {
    "last_name", "lastname", "family_name", "surname", "full_name", "address",
    "phone", "phone_number", "mobile", "email", "school", "school_name",
    "photo", "image", "national_id", "national_code", "birth_date", "birthday",
    "parent_name", "father_name", "mother_name", "city", "location",
}

LENGTH_TOLERANCE = 0.15


def to_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    numbers = re.findall(r"\d+", str(value or "").translate(PERSIAN_DIGITS))
    return int(numbers[0]) if numbers else None


def sanitize_input(data: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    clean = json.loads(json.dumps(data, ensure_ascii=False))
    removed: list[str] = []
    for section in (clean, clean.get("child", {}), clean.get("story_request", {})):
        if isinstance(section, dict):
            for key in list(section):
                if key.lower() in SENSITIVE_KEYS:
                    removed.append(key)
                    section.pop(key)
    child = clean.get("child", {})
    if isinstance(child, dict) and "age" in child:
        age = to_int(child.get("age"))
        if age is not None:
            child["age"] = age
    return clean, removed


def length_range(story_request: dict[str, Any]) -> tuple[int, int, int] | None:
    value = story_request.get("target_word_count")
    numbers = [
        int(n) for n in re.findall(
            r"\d+", str(value if value is not None else "").translate(PERSIAN_DIGITS)
        )
    ]
    numbers = [n for n in numbers if 30 <= n <= 3000]
    if not numbers:
        return None
    if len(numbers) >= 2:
        low, high = sorted(numbers[:2])
        return round((low + high) / 2), round(low * 0.95), round(high * 1.05)
    target = numbers[0]
    return target, round(target * (1 - LENGTH_TOLERANCE)), round(target * (1 + LENGTH_TOLERANCE))


def format_request(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def normalize_input(data: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data.get("child"), dict) or not isinstance(data.get("story_request"), dict):
        raise ValueError("Input JSON must contain object fields 'child' and 'story_request'.")
    clean, removed = sanitize_input(data)
    clean["_removed_fields"] = removed
    return clean