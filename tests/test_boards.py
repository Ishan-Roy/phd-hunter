"""One small, made-up page per parser, in the shape the real site uses. When a
board changes its layout, change its page here together with the parser."""
import json
import unittest
from unittest import mock

from helpers import CFG, online

import places  # noqa: E402
import web  # noqa: E402
from boards import BOARDS, advert_html, base, enabled, universities  # noqa: E402

EURAXESS = """<article id="job-teaser-content"><span class="ecl-label ecl-label--low">JOB</span><span class="ecl-label">{country}</span>
<ul><li class="ecl-content-block__primary-meta-item"><a href="/x">{org}</a></li><li>Posted on: 1 December 2026</li></ul>
<h3><a href="/jobs/{n}" class="t">{title}</a></h3><div class="ecl-content-block__description">Study small languages.</div>
<div class="id-Application-Deadline"><time datetime="2027-01-31T23:59:00Z">31 Jan</time></div></article>"""

PAGES = {
    "academictransfer": ({"academictransfer.com/en/jobs/": """<article class="card"><a href="/en/jobs/1001/phd-parsing/"><h3 class="t">PhD in parsing</h3></a><p>Build a parser.</p>
        <div><span>Deadline</span> <span>31 Jan ’27</span></div><div><span>Published</span> <span>1 Dec ’26</span></div><span>Exampledam</span><span>Example University</span></article>"""},
        {"title": "PhD in parsing", "country": "Netherlands", "deadline": "2027-01-31", "org": "Example University", "city": "Exampledam"}),
    "jobsacuk": ({"jobs.ac.uk/search": """<div class="j-search-result__result "><a href="/job/ABC1/phd-in-tagging?x=1">PhD in tagging</a><div class="j-search-result__employer">Example Business School</div>
        <div>Location: Milan</div><div><strong>Date Placed:</strong> 1 Dec</div><span>Closes</span> <span class="d">31 January 2027</span></div>"""},
        {"title": "PhD in tagging", "country": "Italy", "deadline": "2027-01-31", "url": "https://www.jobs.ac.uk/job/ABC1/phd-in-tagging"}),
    "jobbnorge": ({"v3/Jobs?page=1": json.dumps({"jobs": [
        {"id": 1, "title": "Stipendiat i språkteknologi", "link": "https://www.jobbnorge.no/en/available-jobs/job/1", "employer": "Eksempel universitet", "deadline": "2027-01-31T23:59:59",
         "locations": [{"area": "Oslo"}], "jobType": {"name": "PhD"}},
        {"id": 2, "title": "Postdoktor i språkteknologi", "link": "https://www.jobbnorge.no/en/available-jobs/job/2", "jobType": {"name": "Postdoctoral"}}]})},
        {"title": "Stipendiat i språkteknologi", "country": "Norway", "deadline": "2027-01-31", "city": "Oslo"}),
    "academics": ({"academics.com/jobs": """<li id="job-teaser-7-container"><a href="/jobs/phd-7" title="PhD Student in Phonetics"></a><img alt="Universität Beispiel - Logo">
        <p>PhD Student in Phonetics</p><p>Universität Beispiel</p><p>Vienna</p><p>Full Time</p><p>2026-12-01</p></li>"""},
        {"title": "PhD Student in Phonetics", "country": "Austria", "org": "Universität Beispiel", "posted": "2026-12-01"}),
    "ethz": ({"jobs.ethz.ch/site/index": """<div class="job-ad__item__wrapper"><a href="/job/view/77"><h3 class="job-ad__item__title">Doctoral position in dialogue systems</h3></a>
        <div class="job-ad__item__details">100%, Zurich, fixed-term</div><div class="job-ad__item__company">01.12.2026 | Example Lab</div></div>
        <div class="job-ad__item__wrapper"><a href="/job/view/78"><h3 class="job-ad__item__title">Gardener</h3></a></div>"""},
        {"title": "Doctoral position in dialogue systems", "country": "Switzerland", "field": "Example Lab"}),
    "kth": ({"kth.se/lediga-jobb": """<table><tr> <td class="job-title"><a href="/lediga-jobb/900?l=en">Doctoral student in speech technology</a></td><td>Stockholm</td><td>EECS</td><td>31.Jan.2027</td></tr></table>"""},
        {"title": "Doctoral student in speech technology", "country": "Sweden", "deadline": "2027-01-31", "field": "EECS"}),
    "tum": ({"category=doctoral&lang=en&page=1": """<article class="job-row"><a href="https://jobs.tum.de/stellen/55-phd?x"></a><h3 class="job-row__title">PhD Computerlinguistik (m/w/d)</h3><p>Lehrstuhl Beispiel</p>
        <div class="job-row__meta">Bewerbung bis 31.01.2027 · 100%</div><p>x · Garching </p></article>"""},
        {"title": "PhD Computerlinguistik (m/w/d)", "country": "Germany", "deadline": "2027-01-31", "field": "Lehrstuhl Beispiel"}),
    "aalto": ({"open-positions?page=0": """<div class="aalto-listing__item-title"><a href="/en/open-positions/doctoral-researcher-1">Doctoral Researcher in speech synthesis</a></div>
        <span>Closes on: <time datetime="2027-01-31T21:59:00Z">31.1.</time></span>"""},
        {"title": "Doctoral Researcher in speech synthesis", "country": "Finland", "deadline": "2027-01-31"}),
    "inria": ({"jobs.inria.fr": """<div id="offre-desc-1"><h2><a href="/public/classic/en/offres/2026-09999">PhD Position F/M Example topic</a></h2><b>Town/city</b> : Nancy<br><b>Inria Team</b> : EXAMPLE<br>
        Deadline to apply <time datetime="2027-01-31">31</time></div><div id="offre-desc-2"><a href="/public/classic/en/offres/2026-09998">Post-Doctoral Research Visit</a></div>"""},
        {"title": "PhD Position F/M Example topic", "country": "France", "city": "Nancy", "deadline": "2027-01-31"}),
    "ellis": ({"research/jobs?page=1": """<div wire:key="1"><a href="/research/jobs/2026-phd-x">PhD position at the Example Institute</a><span>Apply by 31/01/27 • Milan • ELLIS Site</span></div>
        <div wire:key="2"><a href="/research/jobs/2026-y">Postdoc in vision</a><span>Apply by 31/01/27 • Paris</span></div>"""},
        {"title": "PhD position at the Example Institute", "country": "Italy", "deadline": "2027-01-31", "org": "Example Institute"}),
    "lund": ({"lu.varbi.com": """<rss><item><title>Doktorand i datorlingvistik</title><link>https://lu.varbi.com/en/what:job/jobID:1/</link><pubDate>Tue, 01 Dec 2026 00:00:00 +0100</pubDate>
        <description>&amp;lt;p&amp;gt;Du ska studera språkmodeller. Sista ansökningsdag: 31 januari 2027.&amp;lt;/p&amp;gt;</description></item>
        <item><title>Postdoktor i fysik</title><link>https://lu.varbi.com/en/what:job/jobID:2/</link></item></rss>"""},
        {"title": "Doktorand i datorlingvistik", "country": "Sweden", "deadline": "2027-01-31", "org": "Lund University"}),
    "tudelft": ({"careers.tudelft.nl/search/": """<table><tr class="data-row"><td class="colTitle"><a class="jobTitle-link" href="/job/Delft-PhD-Example/123/">PhD Position Example Topic</a></td>
        <td class="colFacility">EEMCS</td><td class="colShifttype">31 Jan 2027</td></tr></table>"""},
        {"title": "PhD Position Example Topic", "country": "Netherlands", "deadline": "2027-01-31", "field": "EEMCS"}),
}


class Parsers(unittest.TestCase):
    def test_every_parser_reads_its_page(self):
        for name, (answers, expected) in PAGES.items():
            with self.subTest(board=name), online(answers):
                got = BOARDS[name].search("parsing", 1, CFG["sources"].get(name, {}))
                self.assertEqual(len(got), 1, [p["title"] for p in got])
                self.assertEqual({k: got[0][k] for k in expected}, expected)
                self.assertTrue(got[0]["url"].startswith("https://"))
                self.assertGreaterEqual(got.listed, 1)

    def test_every_board_has_a_page_here(self):
        systems = {spec["system"] for name, spec in universities().items() if name in PAGES}
        self.assertEqual(systems, {spec["system"] for spec in universities().values()})
        self.assertEqual(set(BOARDS) - set(universities()) - set(PAGES), {"euraxess"})

    def test_an_empty_or_changed_page_gives_nothing_and_does_not_crash(self):
        for name in BOARDS:
            for junk in ("", "<html><body><p>We have moved</p></body></html>"):
                with self.subTest(board=name), online({"": junk}):
                    self.assertEqual(list(BOARDS[name].search("x", 1, {})), [])


class Euraxess(unittest.TestCase):
    def test_marked_positions_are_doctoral_and_only_european_countries_are_asked_for(self):
        marked = EURAXESS.format(country="Finland", org="Example Uni", n=1, title="Grammar of a small language")
        other = marked + EURAXESS.format(country="Finland", org="Example Uni", n=2, title="Researcher in tagging")
        asked = []
        with online({"php_positions": marked, "job_research_profile": other}):
            real = web.fetch
            with mock.patch.object(web, "fetch", lambda url, **kw: asked.append(url) or real(url, **kw)):
                got = BOARDS["euraxess"].search("__all__", 1, {"facets": {"Languages": "job_research_field%3A281"}})
        self.assertEqual([(p["title"], p.get("doctoral")) for p in got], [("Grammar of a small language", "yes"), ("Researcher in tagging", None)])
        self.assertEqual((got[0]["country"], got[0]["deadline"], got[0]["posted"], got[0]["org"]), ("Finland", "2027-01-31", "2026-12-01", "Example Uni"))
        japan = json.loads((universities.__globals__["UNIVERSITIES"].parent / "euraxess-fields.json").read_text(encoding="utf-8"))["countries"].get("Japan")
        self.assertFalse(any(f"job_country%3A{japan}&" in u for u in asked if japan))
        self.assertTrue(any("job_country" in u for u in asked))


class Adverts(unittest.TestCase):
    def test_a_jobbnorge_advert_is_read_in_the_language_it_exists_in(self):
        english = json.dumps({"components": [{"heading": "About", "text": "<p>A PhD position in syntax.</p>"}]})
        for address in ("https://www.jobbnorge.no/ledige-stillinger/stilling/7", "https://www.jobbnorge.no/en/available-jobs/job/7"):
            with online({"jobId=7&languageId=2": english}):
                self.assertIn("A PhD position in syntax.", advert_html(address))


class Walking(unittest.TestCase):
    def cards(self, pages, **kw):
        def read(card):
            return {"id": card, "posted": card[:10]}
        with mock.patch.object(base, "fetch", lambda url: pages.get(url, "")):
            return base.walk(5, lambda n: n, str.split, read, full=2, **kw)

    def test_stops_at_a_short_page_and_knows_the_list_is_complete(self):
        got = self.cards({1: "a b", 2: "c"})
        self.assertEqual((len(got), got.truncated), (3, False))

    def test_stops_where_the_last_scan_began(self):
        got = self.cards({1: "2026-12-09a 2026-12-08b", 2: "2026-12-05c 2026-12-04d", 3: "2026-12-01e 2026-12-01f"}, since="2026-12-06")
        self.assertEqual((len(got), got.truncated), (4, True))

    def test_a_site_that_repeats_its_last_page_does_not_loop(self):
        self.assertEqual(len(self.cards({n: "a b" for n in range(1, 6)})), 2)


class Settings(unittest.TestCase):
    def test_switching_boards_off(self):
        self.assertTrue(enabled("lund", {}))
        self.assertFalse(enabled("lund", {"universities": {"enabled": False}}))
        self.assertFalse(enabled("lund", {"lund": {"enabled": False}}))
        self.assertFalse(enabled("kth", {"kth": {"enabled": False}}))

    def test_university_list_is_well_formed(self):
        for name, spec in universities().items():
            self.assertEqual(places.country(spec["country"]), spec["country"], name)
            self.assertTrue({"system", "site", "name"} <= set(spec), name)


if __name__ == "__main__":
    unittest.main()
