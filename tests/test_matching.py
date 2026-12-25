"""Dates, keywords, roles, places, and telling two adverts apart."""
import datetime as dt
import unittest

from helpers import CFG, day, make

import matching  # noqa: E402
import places  # noqa: E402
import scan  # noqa: E402
import store  # noqa: E402
from boards.base import posting  # noqa: E402
from dates import find_deadline, parse_date  # noqa: E402


class Dates(unittest.TestCase):
    def test_formats(self):
        for raw, iso in {
            "2026-11-24T23:59:00+00:00": "2026-11-24", "15.11.2026": "2026-11-15", "27 Nov ’26": "2026-11-27", "10 November 2026": "2026-11-10",
            "December 15, 2026": "2026-12-15", "15/12/2026": "2026-12-15", "1st March 2027": "2027-03-01", "15 maj 2027": "2027-05-15",
            "15 Dez 2026": "2026-12-15", "3. März 2027": "2027-03-03", "15 décembre 2026": "2026-12-15", "15.Jan.2027": "2027-01-15",
            "": "", "soon": "", "12-month contract": "",
        }.items():
            with self.subTest(raw=raw):
                self.assertEqual(parse_date(raw), iso)

    def test_impossible_dates_are_empty_and_do_not_crash(self):
        for raw in ("2027-02-30", "31.11.2026", "2026-13-45", "45 March 2027"):
            self.assertEqual(parse_date(raw), "", raw)

    def test_day_month_without_year_is_not_in_the_distant_past(self):
        self.assertGreaterEqual(dt.date.fromisoformat(parse_date("08 Dec")), store.today() - dt.timedelta(days=61))

    def test_deadline_in_running_text(self):
        for text in ("Published 17.Dec.2026 Last application date 06.Feb.2027", "Please apply by 6 February 2027. Interviews on 20 February 2027.",
                     "Bewerbungsfrist: 06.02.2027", "Sista ansökningsdag: 6 februari 2027"):
            with self.subTest(text=text):
                self.assertEqual(find_deadline(text)[0], "2027-02-06")
        self.assertEqual(find_deadline("The project started on 6 February 2027.")[0], "")


class Keywords(unittest.TestCase):
    def found(self, term, text):
        return bool(matching.find(term, places.fold(text)))

    def test_words_are_matched_from_their_start(self):
        for term, text in (("biolog", "Molecular biologist"), ("chemistry", "Biochemistry of plants"), ("low-resource", "low resource languages"),
                           ("nlp", "NLP for health"), ("llm", "LLMs in law"), ("genom", "genomics")):
            self.assertTrue(self.found(term, text), f"{term} in {text}")
        for term, text in (("marine", "submarine cables"), ("nlp", "unlplanned"), ("history", "ahistorical"), ("genom", "genom att studera")):
            self.assertFalse(self.found(term, text), f"{term} in {text}")

    def test_english_keywords_find_adverts_in_other_languages(self):
        for term, text in (("computational linguistics", "Doktorand i datorlingvistik"), ("machine learning", "Promotion im Bereich maschinelles Lernen"),
                           ("language model", "Großsprachmodelle"), ("physics", "partikelfysik"), ("natural language processing", "traitement automatique des langues")):
            self.assertTrue(self.found(term, text), f"{term} in {text}")

    def test_the_foreign_word_is_shown_in_the_reason(self):
        self.assertIn("as datorlingvistik", make("Doktorand i datorlingvistik", country="Sweden")["why"])

    def test_glossary_forms_are_long_enough_to_be_safe(self):
        for term, forms in matching.glossary().items():
            for form in forms:
                self.assertGreaterEqual(len(form.strip()), 4, f"{term}: {form}")


class Roles(unittest.TestCase):
    def test_doctoral_wording(self):
        for title in ("PhD candidate", "Doktorand i fysik", "Universitätsassistent*in Praedoc", "Doctoraatsstudent", "Stipendiat i kjemi", "Dottorato di ricerca",
                      "Allocation doctorale", "Doctoral Researcher", "Promotionsstelle", "ESR 4: speech"):
            self.assertTrue(matching.is_doctoral(title), title)
        for title in ("Postdoctoral Researcher", "Post-doctoral fellow", "Postdoktor i fysik", "Professor of physics", "Lab manager"):
            self.assertFalse(matching.is_doctoral(title), title)

    def test_non_doctoral_roles_are_capped(self):
        for title in ("Professor of natural language processing", "Postdoctoral researcher in natural language processing"):
            p = make(title)
            self.assertIn("not-phd-role", p["flags"])
            self.assertLessEqual(p["prefilter"], 5)


class Prefilter(unittest.TestCase):
    def test_relevant_beats_irrelevant(self):
        good = make("PhD position in computational linguistics for low-resource languages")
        bad = make("PhD position in polymer chemistry", "catalysis and materials")
        self.assertGreater(good["prefilter"], 25)
        self.assertLess(bad["prefilter"], good["prefilter"])

    def test_expired_and_urgent(self):
        self.assertIn("expired", make("PhD in NLP", deadline="2020-01-01")["flags"])
        self.assertIn("urgent-3d", make("PhD in NLP", deadline=day(3))["flags"])

    def test_language_gate_follows_the_candidates_languages(self):
        blocked = make("PhD in natural language processing", signals=["lang-required:Dutch"])
        self.assertIn("gate-language-dutch", blocked["flags"])
        fine = make("PhD in natural language processing", signals=["lang-required:Spanish"])
        self.assertFalse([f for f in fine["flags"] if f.startswith("gate-language")])
        self.assertGreater(fine["prefilter"], blocked["prefilter"])

    def test_msca_mobility_rule(self):
        self.assertIn("msca-mobility-rule-blocks", make("PhD in NLP (MSCA Doctoral Network)", country="Spain")["flags"])
        allowed = make("PhD in NLP (MSCA Doctoral Network)", country="Germany")
        self.assertIn("msca", allowed["flags"])
        self.assertNotIn("msca-mobility-rule-blocks", allowed["flags"])

    def test_config_words_for_countries_may_differ_from_the_board(self):
        cfg = {**CFG, "country_bonus": {"The Netherlands": 7}}
        self.assertIn("Netherlands +7", scan.prefilter(make("PhD in NLP", country="Netherlands"), cfg)["why"])


class Places(unittest.TestCase):
    def test_country_from_a_place(self):
        self.assertEqual(places.guess("Milan"), "Italy")
        self.assertEqual(places.guess("Aarhus University"), "Denmark")
        self.assertTrue(places.outside("Japan", []))
        self.assertFalse(places.outside("Japan", ["japan"]))
        self.assertFalse(places.outside("", []))


class SameAdvert(unittest.TestCase):
    TITLE = "PhD candidate in the sociolinguistics of multilingual cities"

    def relation(self, a, b):
        base = {"title": self.TITLE, "org": "Uni A", "country": "Germany"}
        p, q = ({**base, **x} for x in (a, b))
        return matching.relation(*(posting(x.pop("source"), x.pop("url"), x.pop("title"), **x) for x in (p, q)))

    def test_one_advert_on_two_boards_is_one_position(self):
        self.assertEqual(self.relation({"source": "x", "url": "https://a.example/1", "deadline": "2027-01-10"},
                                       {"source": "y", "url": "https://b.example/2", "deadline": "2027-01-10", "org": "Uni A via Board"}), "same")

    def test_same_title_in_another_country_or_with_another_deadline_stays_apart(self):
        a = {"source": "x", "url": "https://a.example/1", "deadline": "2027-01-10"}
        self.assertIsNone(self.relation(a, {"source": "y", "url": "https://b.example/2", "deadline": "2027-01-10", "country": "Sweden"}))
        self.assertIsNone(self.relation(a, {"source": "y", "url": "https://b.example/2", "deadline": "2027-03-01"}))

    def test_generic_titles_never_merge(self):
        for title in ("PhD position", "Universitätsassistent*in Praedoc", "Doctoral student (m/f/d)"):
            self.assertIsNone(self.relation({"source": "x", "url": "https://a.example/1", "title": title}, {"source": "y", "url": "https://b.example/2", "title": title}))

    def test_a_second_id_on_the_same_board_is_a_repost(self):
        self.assertEqual(self.relation({"source": "x", "url": "https://a.example/1"}, {"source": "x", "url": "https://a.example/2"}), "repost")


class FalseFriends(unittest.TestCase):
    def test_everyday_words_of_other_languages_are_not_research_terms(self):
        for text in ("Arbetet genomförs genom fältstudier.", "Vi genomför intervjuer."):
            self.assertEqual(matching.find("genom", places.fold(text)), "", text)
        for text in ("genomics", "Genomik", "génomique", "the human genome", "epigenomic data"):
            self.assertTrue(matching.find("genom", places.fold(text)), text)
        self.assertEqual(matching.find("quantum", places.fold("kvantitativa metoder och kvantifiering")), "")
        self.assertTrue(matching.find("quantum", places.fold("kvantmekaniska system")))


if __name__ == "__main__":
    unittest.main()
