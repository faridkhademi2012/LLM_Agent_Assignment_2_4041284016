"""Unit tests for the core workflow logic (no API key needed).

Run with:
    py -m unittest discover -s tests -v
"""

from __future__ import annotations

import unittest

from core.checks import (
    adult_present, automatic_problems, count_words, latin_words,
    missing_character_names, story_character_names,
)
from core.parsing import (
    checklist_ok, editor_approved, editor_score, fidelity_ok,
    inconsistent_revise_but_clean, message_text, quote_in_text,
    split_title,
)
from core.request import length_range, sanitize_input, to_int
from core.retry import is_rate_limit_error


SAMPLE_STORY = (
    "عنوان: داستان آزمایشی\n\n"
    "در یک ایستگاه فضایی، آراد همراه ربات مهربان زندگی می‌کرد. "
    "یک روز چراغ گلخانه خاموش شد. آراد از مسئول ایستگاه کمک خواست. "
    "ربات مهربان نقشه را نشان داد و آن‌ها با هم چراغ را روشن کردند."
)


class TestRequest(unittest.TestCase):
    def test_to_int_persian(self):
        self.assertEqual(to_int("۷"), 7)
        self.assertEqual(to_int(5), 5)
        self.assertIsNone(to_int("abc"))

    def test_sanitize_removes_sensitive(self):
        data = {
            "child": {"first_name": "آراد", "last_name": "رضایی", "age": "۷"},
            "story_request": {"target_word_count": 450},
        }
        clean, removed = sanitize_input(data)
        self.assertIn("last_name", removed)
        self.assertEqual(clean["child"]["age"], 7)
        self.assertNotIn("last_name", clean["child"])

    def test_length_range_number(self):
        target, low, high = length_range({"target_word_count": 450})
        self.assertEqual(target, 450)
        self.assertLess(low, 450)
        self.assertGreater(high, 450)

    def test_length_range_text(self):
        target, low, high = length_range({"target_word_count": "۲۰۰ تا ۲۵۰ کلمه"})
        self.assertEqual(target, 225)
        self.assertLess(low, 225)
        self.assertGreater(high, 225)

    def test_length_range_missing(self):
        self.assertIsNone(length_range({}))


class TestChecks(unittest.TestCase):
    def test_count_words_persian(self):
        self.assertEqual(count_words("سلام دنیا"), 2)
        self.assertEqual(count_words("یک‌دو سه"), 2)

    def test_latin_words(self):
        self.assertEqual(latin_words("سلام excitement دنیا"), ["excitement"])
        self.assertEqual(latin_words("فقط فارسی"), [])

    def test_automatic_problems_length(self):
        problems = automatic_problems("کوتاه", (450, 382, 518))
        self.assertTrue(any("words" in p for p in problems))

    def test_automatic_problems_latin(self):
        problems = automatic_problems("سلام world", None)
        self.assertTrue(any("Latin" in p for p in problems))

    def test_adult_present_young_child(self):
        self.assertTrue(adult_present("آراد با مامانش رفت", 7))
        self.assertFalse(adult_present("آراد تنها رفت", 7))
        self.assertTrue(adult_present("آراد تنها رفت", 9))

    def test_story_character_names(self):
        story = "آراد با ربات مهربان به نام «رابو» بازی می‌کرد."
        data = {"child": {"first_name": "آراد", "favorite_character": "ربات مهربان"}}
        names = story_character_names(story, data)
        self.assertIn("آراد", names)
        self.assertIn("ربات مهربان", names)

    def test_missing_character_names(self):
        source = "دایناسوری به نام «رابو» آمد."
        narrated = "دایناسوری به نام «رابی» آمد."
        data = {"child": {"first_name": "آراد"}}
        missing = missing_character_names(source, narrated, data)
        self.assertTrue(missing)


class TestParsing(unittest.TestCase):
    def test_split_title(self):
        title, body = split_title("عنوان: داستان من\n\nمتن داستان")
        self.assertEqual(title, "داستان من")
        self.assertEqual(body, "متن داستان")

    def test_editor_approved(self):
        self.assertTrue(editor_approved("VERDICT: APPROVE\nSCORE: 9"))
        self.assertFalse(editor_approved("VERDICT: REVISE\nSCORE: 5"))

    def test_editor_score(self):
        self.assertEqual(editor_score("VERDICT: APPROVE\nSCORE: 8.5"), 8.5)
        self.assertEqual(editor_score("بدون نمره"), 0.0)

    def test_fidelity_ok(self):
        self.assertTrue(fidelity_ok("FIDELITY: OK"))
        self.assertFalse(fidelity_ok("FIDELITY: PROBLEM"))

    def test_quote_in_text(self):
        self.assertTrue(quote_in_text("چراغ گلخانه", "امروز چراغ گلخانه خاموش شد"))
        self.assertFalse(quote_in_text("چیزی که نیست", "متن کوتاه"))

    def test_checklist_ok(self):
        story = "آراد از مسئول ایستگاه کمک خواست."
        feedback = (
            "CHECKLIST:\n"
            "- CHILD_SOLVES: YES\n  EVIDENCE: \"آراد از مسئول ایستگاه کمک خواست\"\n"
            "- INTERESTS_USED: YES\n  EVIDENCE: \"آراد\"\n"
            "- MUST_INCLUDE: YES\n  EVIDENCE: \"آراد\"\n"
            "- MORAL_SHOWN: YES\n  EVIDENCE: \"آراد\"\n"
            "- SAFE: YES\n  EVIDENCE: \"آراد\"\n"
            "- COHERENT: YES\n  EVIDENCE: \"آراد\"\n"
            "- PERSIAN_OK: YES\n  EVIDENCE: \"آراد\"\n"
        )
        ok, problems = checklist_ok(feedback, story)
        self.assertTrue(ok, problems)

    def test_checklist_fails_on_missing_evidence(self):
        feedback = (
            "CHECKLIST:\n"
            "- CHILD_SOLVES: YES\n  EVIDENCE: \"جمله‌ای که در متن نیست\"\n"
            "- INTERESTS_USED: YES\n  EVIDENCE: \"آراد\"\n"
            "- MUST_INCLUDE: YES\n  EVIDENCE: \"آراد\"\n"
            "- MORAL_SHOWN: YES\n  EVIDENCE: \"آراد\"\n"
            "- SAFE: YES\n  EVIDENCE: \"آراد\"\n"
            "- COHERENT: YES\n  EVIDENCE: \"آراد\"\n"
            "- PERSIAN_OK: YES\n  EVIDENCE: \"آراد\"\n"
        )
        ok, problems = checklist_ok(feedback, "آراد در متن است")
        self.assertFalse(ok)

    def test_inconsistent_revise_but_clean(self):
        story = "آراد در متن است."
        feedback = (
            "VERDICT: REVISE\nSCORE: 9\nISSUES:\n\nCHECKLIST:\n"
            "- CHILD_SOLVES: YES\n  EVIDENCE: \"آراد\"\n"
            "- INTERESTS_USED: YES\n  EVIDENCE: \"آراد\"\n"
            "- MUST_INCLUDE: YES\n  EVIDENCE: \"آراد\"\n"
            "- MORAL_SHOWN: YES\n  EVIDENCE: \"آراد\"\n"
            "- SAFE: YES\n  EVIDENCE: \"آراد\"\n"
            "- COHERENT: YES\n  EVIDENCE: \"آراد\"\n"
            "- PERSIAN_OK: YES\n  EVIDENCE: \"آراد\"\n"
        )
        self.assertTrue(inconsistent_revise_but_clean(feedback, story))


class TestRetry(unittest.TestCase):
    def test_rate_limit_error_429(self):
        class FakeError(Exception):
            status_code = 429
        self.assertTrue(is_rate_limit_error(FakeError()))

    def test_rate_limit_error_400(self):
        class FakeError(Exception):
            status_code = 400
        self.assertFalse(is_rate_limit_error(FakeError()))

    def test_timeout(self):
        self.assertTrue(is_rate_limit_error(TimeoutError("timeout")))


if __name__ == "__main__":
    unittest.main()