"""The check that keeps invented facts out of drafts."""
import tempfile
import unittest
from pathlib import Path

from helpers import Sandbox  # noqa: F401  (sets the import path)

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

    def test_wrong_language_level_is_flagged(self):
        self.assertIn(("language level", "English (C2)"), self.flags("I speak English (C2)."))


if __name__ == "__main__":
    unittest.main()
