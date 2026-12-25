"""Batch workers, the terminal view and the shared due list."""
import contextlib
import io
import json
import re
import unittest

from helpers import Sandbox, day, make

import agenda  # noqa: E402
import batch  # noqa: E402
import dashboard  # noqa: E402
import ops  # noqa: E402
import progress  # noqa: E402
import store  # noqa: E402
import tui  # noqa: E402


class Batch(unittest.TestCase):
    def test_prompt_is_complete_and_selection_skips_blocked(self):
        found = {
            "a": {"id": "a", "title": "PhD in parsing", "org": "Uni", "country": "Sweden", "url": "https://x.example/a",
                  "status": "seen", "prefilter": 40, "flags": []},
            "b": {"id": "b", "title": "PhD in tagging", "org": "Uni", "country": "Netherlands", "url": "https://x.example/b",
                  "status": "new", "prefilter": 60, "flags": ["gate-language-dutch"]},
            "c": {"id": "c", "title": "PhD in speech", "org": "Uni", "country": "Norway", "url": "https://x.example/c",
                  "status": "evaluated", "prefilter": 70, "flags": [], "fit": 4.0},
        }
        self.assertEqual([p["id"] for p in batch.pick(found, 5, None)], ["a"])
        prompt, fields = batch.build_prompt(found["a"], deep=False)
        self.assertNotRegex(prompt, r"\{[a-z_]+\}|\{\{")  # every placeholder filled in
        for needle in ("Position id: a", "https://x.example/a", fields["result"], fields["report"], "Do NOT run"):
            self.assertIn(needle, prompt)


class BatchMerge(Sandbox):
    def merge(self, **result):
        p = make("PhD in parsing")
        path = self.root / "result.json"
        path.write_text(json.dumps({"id": p["id"], "report": "reports/x.md", **result}))
        self.put(p)
        with store.edit_postings() as postings:
            batch.merge(postings, [(p["id"], "done", 1, path)])
        return store.load_postings()[p["id"]]

    DIMS = {"research": 5, "methods": 4, "eligibility": 4, "supervisor": 3, "funding": 5, "odds": 3, "place": 4}

    def test_total_is_computed_not_taken_from_the_worker(self):
        self.assertEqual(self.merge(dims=self.DIMS, fit=4.9, gates_failed=[])["fit"], 4.2)

    def test_failed_gate_caps_the_total(self):
        p = self.merge(dims=self.DIMS, fit=4.9, gates_failed=["Language"])
        self.assertEqual((p["fit"], p["verdict"]), (2.0, "Blocked: Language"))


class Dashboard(Sandbox):
    def page(self):
        with contextlib.redirect_stdout(io.StringIO()):
            dashboard.main()
        return (self.root / "dashboard.html").read_text(encoding="utf-8")

    def test_page_holds_the_data_and_nothing_can_break_out_of_it(self):
        p = make("PhD in </script><img src=x onerror=alert(1)> parsing", status="new")
        p["prefilter"] = 50
        self.put(p)
        page = self.page()
        self.assertEqual(page.count("</script>"), 1)
        data = json.loads(re.search(r"^const D = (.*);$", page, re.M).group(1))
        self.assertEqual(len(data["postings"]), 1)
        self.assertNotRegex(page, r"__D\w+__|<link|<script src|@import|url\(")  # filled in, and loads nothing

    def test_every_section_in_the_bar_exists(self):
        page = self.page()
        targets = re.findall(r'<a href="#([\w-]+)">', page.split("<main>")[0])
        self.assertEqual(len(targets), 7)
        for name in targets:
            self.assertEqual(page.count(f'id="{name}"'), 1, name)

    def test_empty_folder_gives_a_page_too(self):
        self.assertIn("PhD pipeline", self.page())


class Clicks(Sandbox):
    """What the shortlist's buttons export, brought into the tracker."""

    def setUp(self):
        super().setUp()
        self.p, self.q = make("PhD in parsing", status="new"), make("PhD in tagging", status="new")
        self.put(self.p, self.q)

    def click(self, cid, posting, status="shortlisted", on=0):
        return {"id": cid, "kind": "track", "posting": posting["id"], "title": posting["title"], "status": status, "day": day(on)}

    def export(self, *changes, name="phd-progress.json", browser="b1", when="1"):
        store.write_atomic(self.root / "Downloads" / name, json.dumps({"browser": browser, "exported": when, "changes": list(changes)}))
        return progress.import_clicks()

    def rows(self):
        return [(r["tid"], r["status"]) for r in store.read_csv(store.TRACKER)]

    def test_each_click_is_applied_once(self):
        done, problems = self.export(self.click("c1", self.p), self.click("c2", self.q, "applied", on=-3))
        self.assertEqual((len(done), problems), (2, []))
        self.assertEqual(self.rows(), [("A001", "shortlisted"), ("A002", "applied")])
        row = store.read_csv(store.TRACKER)[1]
        self.assertEqual((row["added"], row["next_date"]), (day(-3), day(ops.ANSWER_AFTER - 3)))
        self.assertEqual({h["date"] for h in store.read_csv(store.HISTORY) if h["tid"] == "A002"}, {day(-3)})
        with store.edit_tracker() as rows:
            rows[0]["status"] = "skipped"  # changed since: the old export must not undo it
        self.assertEqual(progress.import_clicks(), ([], []))
        self.assertEqual(self.rows(), [("A001", "skipped"), ("A002", "applied")])

    def test_save_then_applied_is_one_application(self):
        self.export(self.click("c1", self.p), self.click("c2", self.p, "applied"))
        self.assertEqual(self.rows(), [("A001", "applied")])

    def test_applied_never_moves_an_application_back(self):
        store.track(self.p["id"])
        for status in ("interview", "offer", "accepted", "rejected", "withdrawn"):
            with store.edit_tracker() as rows:
                rows[0]["status"] = status
            self.assertEqual(self.export(self.click("c-" + status, self.p, "applied")), ([], []))
            self.assertEqual(self.rows(), [("A001", status)])

    def test_only_the_newest_export_of_a_browser_counts(self):
        store.write_atomic(self.root / "Downloads" / "phd-progress (1).json", json.dumps(
            {"browser": "b1", "exported": "2", "changes": [self.click("c2", self.q)]}))
        self.export(self.click("c1", self.p), self.click("c2", self.q), when="1")  # c1 was taken back before the second export
        self.assertEqual([r["position"] for r in store.read_csv(store.TRACKER)], [self.q["title"]])
        self.export(self.click("c3", self.p), name="phd-progress-other.json", browser="b2", when="0")
        self.assertEqual(len(self.rows()), 2)

    def test_a_bad_change_does_not_stop_the_rest(self):
        good = self.click("ok", self.q)
        bad = [{**good, "id": "a", "posting": "gone"}, {**good, "id": "b", "status": "accepted"}, {**good, "id": "c", "day": "soon"}, {"kind": "track"}, "text",
               {**good, "id": "d", "posting": self.p["id"][:6]}]
        done, problems = self.export(*bad, good)
        self.assertEqual((len(done), len(problems)), (1, len(bad)))
        self.assertEqual(self.rows(), [("A001", "shortlisted")])
        store.write_atomic(self.root / "Downloads" / "phd-progress-x.json", "[1")
        self.assertIn("phd-progress-x.json was skipped", " ".join(progress.import_clicks()[1]))

    def test_the_page_is_told_what_is_in_the_tracker(self):
        self.export(self.click("c1", self.p))
        with contextlib.redirect_stdout(io.StringIO()):
            dashboard.main()
        page = (self.root / "dashboard.html").read_text(encoding="utf-8")
        self.assertEqual(json.loads(re.search(r"^const D = (.*);$", page, re.M).group(1))["synced"], ["c1"])


class Views(unittest.TestCase):
    def test_terminal_views_filter_and_sort(self):
        soon = day(5)
        found = {
            "a": {"id": "a", "title": "PhD in parsing", "org": "Uni A", "country": "Sweden", "url": "u1", "status": "evaluated",
                  "prefilter": 40, "flags": [], "deadline": soon, "fit": 4.1},
            "b": {"id": "b", "title": "PhD in tagging", "org": "Uni B", "country": "Netherlands", "url": "u2", "status": "new",
                  "prefilter": 60, "flags": ["gate-language-dutch"], "deadline": ""},
            "c": {"id": "c", "title": "Old one", "org": "Uni C", "country": "Norway", "url": "u3", "status": "dismissed", "prefilter": 90, "flags": []},
        }
        self.assertEqual([p["id"] for p in tui.positions(found, sort="fit")], ["a", "b"])
        self.assertEqual([p["id"] for p in tui.positions(found, sort="prefilter")], ["b", "a"])
        self.assertEqual([p["id"] for p in tui.positions(found, hide_gated=True)], ["a"])
        self.assertEqual([p["id"] for p in tui.positions(found, query="sweden")], ["a"])
        due = agenda.due_items([], [], [], found)
        self.assertEqual((due[0][0], due[0][1]), (5, "UNTRACKED"))
        self.assertIn("!", tui.position_line(found["b"], 100)[:2])


if __name__ == "__main__":
    unittest.main()
