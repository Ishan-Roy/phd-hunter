"""Scores, the tracker, contacts, letters, and what outcomes teach."""
import unittest

from helpers import Sandbox, day, make

import ops  # noqa: E402
import rubric  # noqa: E402
import store  # noqa: E402


class Scores(Sandbox):
    def test_weighted_total_and_gate_cap(self):
        p = make("PhD in parsing")
        self.put(p)
        self.assertIn("fit 3.8, Apply", self.run_script(ops, "score", p["id"], "--dims", "4,3,5,3,4,3,5"))
        self.assertIn("fit 2.0, Blocked: Language", self.run_script(ops, "score", p["id"], "--dims", "5,5,5,5,5,5,5", "--gate", "Language"))
        self.assertIn("seven scores", self.run_script(ops, "score", p["id"], "--dims", "5,5"))

    def test_own_weights_from_the_profile(self):
        ones = rubric.parse("5,1,1,1,1,1,1")
        for text in ("rubric_weights: {research: 70, methods: 5, eligibility: 5, supervisor: 5, funding: 5, odds: 5, place: 5}\n",
                     "rubric_weights:\n  research: 70  # mine\n  methods: 5\n  eligibility: 5\n  supervisor: 5\n  funding: 5\n  odds: 5\n  place: 5\nnarrative:\n"):
            store.write_atomic(store.PROFILE / "profile.yml", text)
            self.assertEqual(rubric.total(ones), (3.8, True))
        store.write_atomic(store.PROFILE / "profile.yml", "rubric_weights: {}\n")
        self.assertEqual(rubric.total(ones), (2.2, False))
        store.write_atomic(store.PROFILE / "profile.yml", "rubric_weights: {research: 90}\n")
        with self.assertRaises(SystemExit):
            rubric.total(ones)

    def test_rubric_file_and_code_agree(self):
        text = (rubric.store.Path(__file__).resolve().parent.parent / "reference" / "rubric.md").read_text(encoding="utf-8")
        for _, name, weight in rubric.DIMS:
            self.assertIn(f"| {name} | {weight}% |", text)

    def test_scoring_a_tracked_position_keeps_it_tracked(self):
        p = make("PhD in parsing")
        self.put(p)
        self.run_script(ops, "track", p["id"])
        self.run_script(ops, "score", p["id"], "4.1")
        self.assertEqual(store.load_postings()[p["id"]]["status"], "tracked")
        self.assertEqual(store.read_csv(store.TRACKER)[0]["fit"], "4.1")


class People(Sandbox):
    def test_a_contact_is_updated_not_added_again(self):
        self.run_script(ops, "contact", "--name", "Prof Ada Sample", "--inst", "Uni A", "--email", "ada@uni.example", "--status", "sent", "--on", day(-20))
        self.assertIn("FOLLOW-UP", self.run_script(ops, "due"))
        self.assertIn("updated", self.run_script(ops, "contact", "--name", "Prof Ada Sample", "--inst", "Uni A", "--status", "replied"))
        rows = store.read_csv(store.CONTACTS)
        self.assertEqual([(r["status"], r["email"]) for r in rows], [("replied", "ada@uni.example")])
        self.assertNotIn("FOLLOW-UP", self.run_script(ops, "due"))

    def test_files_from_before_with_one_row_per_update_are_read_correctly(self):
        store.write_csv(store.CONTACTS, store.C_FIELDS, [{"name": "Prof B", "institution": "Uni", "status": s, "date": day(-30)} for s in ("sent", "replied")])
        self.assertNotIn("FOLLOW-UP", self.run_script(ops, "due"))
        self.assertEqual(len(store.contacts()), 1)

    def test_letters_show_up_until_they_are_sent(self):
        self.run_script(ops, "add", "--inst", "Uni", "--position", "PhD", "--deadline", day(20))
        self.run_script(ops, "letter", "--tid", "a001", "--referee", "Prof C", "--status", "asked", "--due", day(9))
        self.assertIn("LETTER", self.run_script(ops, "due"))
        self.run_script(ops, "letter", "--tid", "A001", "--referee", "prof c", "--status", "sent")
        self.assertEqual(len(store.read_csv(store.LETTERS)), 1)
        self.assertNotIn("LETTER", self.run_script(ops, "due"))


class Tracker(Sandbox):
    def add(self, n, status="applied", fit="", country="Sweden"):
        with store.edit_tracker(day(-40)) as rows:
            for _ in range(n):
                rows.append({"tid": store.next_tid(rows), "institution": "Uni", "position": "PhD", "country": country, "status": status, "fit": fit})

    def test_dates_are_checked(self):
        self.add(1)
        self.assertIn("Could not read", self.run_script(ops, "set", "A001", "deadline=2027-02-30"))
        self.run_script(ops, "set", "A001", "deadline=15 January 2027")
        self.assertEqual(store.read_csv(store.TRACKER)[0]["deadline"], "2027-01-15")

    def test_answer_time_comes_from_the_history(self):
        self.add(1)
        self.run_script(ops, "set", "A001", "status=rejected", "--on", day(-10))
        self.assertIn("30 days in the middle", self.run_script(ops, "stats"))

    def test_an_interview_still_counts_after_a_rejection(self):
        self.add(1)
        self.run_script(ops, "set", "A001", "status=interview")
        self.run_script(ops, "set", "A001", "status=rejected")
        self.assertIn("reached an interview or beyond 1", self.run_script(ops, "stats"))

    def test_submit_freezes_a_copy(self):
        self.add(1, status="drafting")
        pack = store.OUTPUT / "A001-uni"
        store.write_atomic(pack / "letter.md", "first version")
        self.assertIn("recorded as applied", self.run_script(ops, "submit", "A001", "--on", "2026-12-01"))
        store.write_atomic(pack / "letter.md", "changed later")
        self.assertEqual((pack / "submitted-2026-12-01" / "letter.md").read_text(), "first version")
        self.assertIn("letter.md", (pack / "submitted-2026-12-01" / "RECORD.txt").read_text())
        self.assertEqual(store.read_csv(store.TRACKER)[0]["status"], "applied")
        self.assertIn("already exists", self.run_script(ops, "submit", "A001", "--on", "2026-12-01"))

    def test_calibration_needs_enough_outcomes(self):
        self.add(3, "interview", "4.5")
        self.add(3, "rejected", "3.6")
        self.assertIn("Too early to say", self.run_script(ops, "calibrate"))
        self.add(3, "interview", "4.5")
        self.add(3, "rejected", "3.6")
        self.assertIn("Higher scores went further", self.run_script(ops, "calibrate"))

    def test_gaps_across_reports(self):
        table = "# X\n\n## D. Requirement match\n\n| Requirement | Verdict | Evidence |\n|---|---|---|\n| {} | gap | none |\n| Python | met | cv |\n\n## E. People\n"
        for i, need in enumerate(("Experience with formal semantics", "Knowledge of formal logic")):
            store.write_atomic(store.REPORTS / f"r{i}.md", table.format(need))
        out = self.run_script(ops, "gaps")
        self.assertIn("formal: 2 reports", out)
        self.assertNotIn("Python", out)

    def test_calendar_escapes_and_folds(self):
        with store.edit_tracker() as rows:
            rows.append({"tid": "A001", "institution": "Uni; of, Ä" + "ö" * 80, "position": "PhD", "status": "drafting", "deadline": day(9)})
        self.run_script(ops, "ics")
        raw = (store.DATA / "deadlines.ics").read_bytes()
        self.assertIn(b"Uni\\; of\\, ", raw)
        self.assertLessEqual(max(map(len, raw.split(b"\r\n"))), 75)


class Audit(Sandbox):
    def test_names_idle_keywords_and_near_misses(self):
        self.put(dict(make("PhD in computational linguistics"), status="new"), dict(make("PhD in machine learning and data science", country="Austria"), status="new"))
        out = self.run_script(ops, "audit")
        self.assertRegex(out, r"computational linguistics\s+1 postings,\s+1 good")
        self.assertIn("never seen so far", out)


if __name__ == "__main__":
    unittest.main()
