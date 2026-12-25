"""Drafts: invented facts, borrowed wording, unfinished text, and the files made from them."""
import tempfile
import unittest
from pathlib import Path

from helpers import Sandbox  # noqa: F401  (sets the import path)

import make_print  # noqa: E402
import mdlite  # noqa: E402
import verify  # noqa: E402


class DraftCheck(unittest.TestCase):
    CV = {"cv": "MSc Linguistics, thesis grade 9.1/10. Built a corpus of 12,000 sentences with spaCy.\n"
                "Languages: Spanish (native), English (C1)\n## Publications\nNone yet."}

    def flags(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "letter.md"
            path.write_text(text)
            return {(kind, item) for kind, item, _, _ in verify.check(path, self.CV)}

    def test_true_statements_pass(self):
        self.assertEqual(self.flags("My thesis received 9.1/10. I built a corpus of 12,000 sentences with spaCy. I speak English (C1)."), set())

    def test_invented_facts_are_flagged(self):
        got = self.flags("I built a corpus of 50,000 sentences with Kubernetes, speak German (B2) and published two papers.")
        kinds = {k for k, _ in got}
        self.assertIn(("number", "50,000"), got)
        self.assertIn(("name", "Kubernetes"), got)
        self.assertIn("language", kinds)
        self.assertIn("publication", kinds)

    def test_a_level_given_for_two_languages_is_understood(self):
        self.assertEqual(self.flags("I speak Spanish and English (both C1)."), set())

    def test_wrong_language_level_is_flagged(self):
        self.assertIn(("language level", "English (C2)"), self.flags("I speak English (C2)."))

    ADVERT = ("The successful candidate will develop novel methods for automatic analysis of spoken dialogue. "
              "The Department of Language Technology at Example University offers a position.")

    def copies(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "letter.md"
            path.write_text(text)
            return [item for kind, item, _, _ in verify.check(path, {**self.CV, "advert.txt": self.ADVERT}) if kind == "copied"]

    def test_wording_lifted_from_the_advert(self):
        self.assertEqual(self.copies("In my thesis I wanted to develop novel methods for automatic analysis of dialects."), ["develop novel methods for automatic analysis of"])
        for fine in ("I apply to the Department of Language Technology at Example University.",
                     'You ask for someone to "develop novel methods for automatic analysis of spoken dialogue".',
                     "I want to find new ways to analyse conversation automatically."):
            self.assertEqual(self.copies(fine), [], fine)

    def test_unfinished_marks_and_limits(self):
        kinds = {k: i for k, i in self.flags("> limit: 5 words\nDear [Name of professor], my thesis is [CHECK: title] and CONFIRM the rest.")}
        self.assertIn("unfinished", kinds)
        self.assertIn("limit 5", kinds["too long"])
        self.assertNotIn("too long", {k for k, _ in self.flags("> limit: 50 words\nShort.")})
        self.assertNotIn("unfinished", {k for k, _ in self.flags("See [Linguistics](https://uni.example/x).")})


class Export(unittest.TestCase):
    def test_editor_wrapping_is_undone_and_deliberate_breaks_stay(self):
        got = mdlite.blocks("Alex Example\nMain Street 1\n\nThis sentence was wrapped by an editor when it reached eighty characters, so\nit is one paragraph.\n")
        self.assertEqual([content for _, content in got], [["Alex Example", "Main Street 1"], [
            "This sentence was wrapped by an editor when it reached eighty characters, so it is one paragraph."]])

    def test_dated_lines_and_headlines(self):
        self.assertEqual(mdlite.blocks("**MSc** | 2024 - 2026")[0][0], "row")
        self.assertEqual(mdlite.blocks("MSc Linguistics | Corpus Methods")[0][0], "p")

    def test_print_page_escapes_markup_and_balances_lists(self):
        page = make_print.body("- a\n  - b\n- <script>x</script>\n1. one\n2. two\n\n[x](javascript:alert(1)) *it* **b**")
        self.assertNotIn("<script", page)
        self.assertNotIn("href", page)
        for tag in ("ul", "ol", "li"):
            self.assertEqual(page.count(f"<{tag}"), page.count(f"</{tag}>"), page)

    def test_notes_to_the_candidate_are_not_exported(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "letter.md"
            path.write_text("> limit: 400 words\n\nDear Dr Sample,\n")
            page = make_print.convert(path).read_text(encoding="utf-8")
            self.assertNotIn("limit:", page)
            self.assertIn("Dear Dr Sample", page)


if __name__ == "__main__":
    unittest.main()
