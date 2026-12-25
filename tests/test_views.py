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
        self.assertEqual(len(targets), 6)
        for name in targets:
            self.assertEqual(page.count(f'id="{name}"'), 1, name)

    def test_empty_folder_gives_a_page_too(self):
        self.assertIn("PhD pipeline", self.page())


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
