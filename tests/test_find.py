"""The search without setup: settings made from a topic, and a user's own search left alone."""
import contextlib
import io
from unittest import mock

from helpers import Sandbox, make

import find  # noqa: E402
import scan  # noqa: E402
import store  # noqa: E402


class Find(Sandbox):
    def run_find(self, *argv, posts=()):
        with mock.patch.object(scan, "collect", lambda *a, **k: {"kth": scan.Result(list(posts), len(posts), [], [], True)}), \
                mock.patch.object(find.webbrowser, "open") as opened, contextlib.redirect_stderr(io.StringIO()):
            return self.run_script(find, *argv), opened

    def test_your_own_search_is_not_touched(self):
        self.put(make("PhD in speech recognition"))
        before = store.POSTINGS.read_bytes(), store.CONFIG.read_bytes()
        self.run_find("marine ecology", "--no-open", posts=[make("PhD in marine ecology")])
        self.assertEqual(before, ((self.root / "data/postings.json").read_bytes(), (self.root / "config/search.json").read_bytes()))
        self.assertFalse((self.root / "dashboard.html").exists())
        self.assertTrue((self.root / "data/try/dashboard.html").exists())

    def test_finds_the_topic_and_opens_the_page_only_when_wanted(self):
        posts = [make("PhD in marine ecology"), make("PhD in medieval law")]
        out, opened = self.run_find("marine ecology", "--no-open", posts=posts)
        self.assertIn("1 open position match", out)
        self.assertNotIn("medieval", out)
        opened.assert_not_called()

    def test_country_filter(self):
        out, _ = self.run_find("ecology", "--country", "Norway", "--no-open", posts=[make("PhD in ecology"), make("PhD in plant ecology", country="Norway")])
        self.assertIn("1 open position match", out)
        self.assertIn("plant ecology", out)

    def test_common_words_do_not_match_alone(self):
        self.assertEqual(find.words("machine learning"), [])
        self.assertEqual(find.words("marine ecology"), ["marine", "ecology"])

    def test_research_fields_come_from_the_topic(self):
        self.assertIn("Neurosciences", find.facets(["computational neuroscience"]))
        self.assertEqual(list(find.facets(["qwerty"])), ["Any field"])
