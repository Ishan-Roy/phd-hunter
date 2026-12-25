"""Pages that announce positions without a job board."""
import unittest

from helpers import Sandbox, online

import pages  # noqa: E402
import store  # noqa: E402
import watch  # noqa: E402

URL = "https://uni.example/chair/jobs"
TEXT = "<h1>Chair of Example Studies</h1><p>We study how people use language in towns, villages and online, and we teach in two programmes.</p>"


class Openings(unittest.TestCase):
    def lines(self, body):
        return [line for line, _, _ in watch.openings(pages.read(TEXT + body, URL), URL)]

    def test_an_opening_is_told_from_a_list_of_people(self):
        self.assertEqual(self.lines("<ul><li>Open PhD position in dialogue modelling</li><li>PhD students: Ada Sample, Ben Sample</li>"
                                    "<li>Former PhD positions</li><li>We currently have no open PhD positions</li><li>Position as gardener</li></ul>"),
                         ["Open PhD position in dialogue modelling"])

    def test_other_languages(self):
        self.assertEqual(len(self.lines("<p>Promotionsstelle (65 %) zu besetzen</p><p>Doctoraatsstudent gezocht</p>")), 2)

    def test_the_link_of_the_line_is_used(self):
        page = pages.read(TEXT + '<a href="/chair/phd-1.html">PhD position in tagging</a>', URL)
        self.assertEqual(watch.openings(page, URL), [("PhD position in tagging", "https://uni.example/chair/phd-1.html", "")])


    def test_the_text_under_a_headline_is_not_a_second_opening(self):
        teaser = "We are looking for a doctoral candidate to join a team that builds tools for small languages together with the people who speak them every day."
        self.assertEqual(self.lines(f"<h3>Funded PhD position in language technology</h3><p>{teaser}</p>"), ["Funded PhD position in language technology"])


class Checking(Sandbox):
    def check(self, body, status=200):
        with online({"uni.example": TEXT + body}, status):
            return self.run_script(watch)

    def test_only_what_was_not_there_before_is_reported(self):
        with online({"uni.example": TEXT}):
            self.run_script(watch, "add", URL, "--name", "Chair of Example Studies, Uni Y", "--country", "Germany")
        self.assertIn("1 new opening(s)", self.check("<p>Open PhD position in speech recognition</p>"))
        self.assertIn("0 new opening(s)", self.check("<p>Open PhD position in speech recognition</p>"))
        self.assertIn("Could not read", self.check("", status=500))
        out = self.check("<p>Open PhD position in speech recognition</p><p>Second: funded doctoral position in machine translation</p>")
        self.assertIn("1 new opening(s)", out)
        found = store.load_postings().values()
        self.assertEqual({p["country"] for p in found}, {"Germany"})
        self.assertTrue(all(p["prefilter"] > 15 and p["status"] == "new" for p in found), found)

    def test_a_page_that_refuses_scripts_is_not_added(self):
        with online({"uni.example/robots.txt": "User-agent: *\nDisallow: /chair/"}):
            self.assertIn("asks scripts not to read", self.run_script(watch, "add", URL))
        self.assertFalse((store.DATA / "watch.json").exists())


if __name__ == "__main__":
    unittest.main()
