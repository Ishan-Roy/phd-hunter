"""Nothing that was found or written down may get lost."""
import json
import subprocess
import sys
import threading

from helpers import ROOT, Sandbox, day, make, online

import import_postings  # noqa: E402
import ops  # noqa: E402
import scan  # noqa: E402
import store  # noqa: E402


class Writes(Sandbox):
    def test_a_failed_change_leaves_the_file_as_it_was(self):
        self.put(make("PhD in parsing"))
        before = store.POSTINGS.read_text()
        with self.assertRaises(RuntimeError):
            with store.edit_postings() as postings:
                postings.clear()
                raise RuntimeError("crash halfway")
        self.assertEqual(store.POSTINGS.read_text(), before)
        self.assertFalse((store.DATA / ".lock").exists())

    def test_two_processes_writing_at_once_lose_nothing(self):
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import store; store.use(sys.argv[2])\n"
                "for i in range(15):\n"
                "    with store.edit_postings() as p: p[f'{sys.argv[3]}{i}'] = {'id': i}\n")
        running = [subprocess.Popen([sys.executable, "-c", code, str(ROOT / "scripts"), str(self.root), name]) for name in "abc"]
        self.assertEqual([p.wait(timeout=60) for p in running], [0, 0, 0])
        self.assertEqual(len(store.load_postings()), 45)

    def test_threads_wait_for_each_other(self):
        def add(name):
            for i in range(10):
                with store.edit_csv(store.CONTACTS, store.C_FIELDS) as rows:
                    rows.append({"name": f"{name}{i}"})
        threads = [threading.Thread(target=add, args=(n,)) for n in "abcd"]
        [t.start() for t in threads], [t.join() for t in threads]
        self.assertEqual(len(store.read_csv(store.CONTACTS)), 40)

    def test_columns_the_user_added_survive(self):
        store.write_atomic(store.TRACKER, "tid,institution,position,status,my own column\nA001,Uni,PhD,applied,keep me\n")
        with store.edit_tracker() as rows:
            rows[0]["status"] = "interview"
        self.assertEqual(store.read_csv(store.TRACKER)[0]["my own column"], "keep me")

    def test_damaged_store_stops_instead_of_starting_over(self):
        store.write_atomic(store.POSTINGS, '{"half": ')
        with self.assertRaises(SystemExit):
            store.load_postings()
        self.assertEqual(store.POSTINGS.read_text(), '{"half": ')


class ImportDuringScan(Sandbox):
    def test_postings_imported_while_a_scan_is_on_the_network_survive(self):
        """The scan used to load the store first and overwrite it at the end."""
        page = "<table><tr>\n<td class=\"job-title\"><a href=\"/lediga-jobb/1\">Doctoral student in speech technology</a></td><td>Stockholm</td><td>" + day(20) + "</td></tr></table>"
        listing = self.root / "found.txt"
        listing.write_text(f"uni/2026/phd-parsing/1|PhD in multilingual parsing|Uni B|Ghent|Belgium|{day(25)}|Parsing\n")

        real = scan.run_board

        def slow_board(*args):
            self.run_script(import_postings, listing)  # another program writes in the meantime
            return real(*args)

        scan.run_board, back = slow_board, scan.run_board
        self.addCleanup(setattr, scan, "run_board", back)
        with online({"kth.se/lediga-jobb": page}):
            self.run_script(scan, "--source", "kth")
        self.assertEqual({p["source"] for p in store.load_postings().values()}, {"kth", "academicpositions"})


class Scans(Sandbox):
    def scan(self, *posts, complete=True, name="test"):
        cfg = store.load_config()
        with store.edit_postings() as postings:
            out = scan.absorb(postings, [dict(p) for p in posts], cfg)
            scan.mark_gone(postings, {name: scan.Result([dict(p) for p in posts], len(posts), [], [], complete)})
            scan.rescore(postings, cfg)
        return out

    def test_moved_deadline_is_noticed_and_reopens_a_closed_posting(self):
        old = make("PhD in dialogue systems", deadline=day(5))
        self.scan(old)
        with store.edit_postings() as postings:
            postings[old["id"]]["status"] = "expired"
        _, changed, _ = self.scan(dict(old, deadline=day(40)))
        p = store.load_postings()[old["id"]]
        self.assertEqual((p["deadline"], p["status"]), (day(40), "new"))
        self.assertIn("deadline-extended", p["flags"])
        self.assertIn("deadline moved", changed[0][1][0])

    def test_posting_that_left_a_fully_read_board_is_marked(self):
        a, b = make("PhD in parsing"), make("PhD in tagging of rare languages")
        self.scan(a, b)
        self.scan(a, complete=False)
        self.assertNotIn("left_board", store.load_postings()[b["id"]])
        self.scan(a)
        self.assertIn("left-board", store.load_postings()[b["id"]]["flags"])
        self.scan(a, b)
        self.assertNotIn("left_board", store.load_postings()[b["id"]])

    def test_posts_outside_europe_are_left_out_unless_asked_for(self):
        far = make("PhD in natural language processing", country="Japan")
        new, _, outside = self.scan(far)
        self.assertEqual((new, dict(outside)), ([], {"Japan": 1}))
        store.write_atomic(store.CONFIG, json.dumps({**store.load_config(), "extra_countries": ["Japan"]}))
        self.assertEqual(len(self.scan(far)[0]), 1)

    def test_a_crashing_parser_does_not_stop_the_others(self):
        broken = scan.BOARDS["kth"]._replace(search=lambda *a: 1 / 0)
        scan.BOARDS["kth"], back = broken, scan.BOARDS["kth"]
        self.addCleanup(scan.BOARDS.__setitem__, "kth", back)
        with online({"jobs.tum.de": "<html></html>"}):
            results = scan.collect(["kth", "tum"], [], store.load_config())
        notes = " ".join(scan.health(results, []))
        self.assertIn("kth: the parser stopped with an error", notes)
        self.assertIn("tum: nothing found", notes)

    def test_a_site_that_is_down_is_not_called_a_broken_parser(self):
        with online({}):
            results = scan.collect(["kth"], [], store.load_config())
        self.assertIn("did not answer", scan.health(results, [{"date": "2026-01-01", "counts": {"kth": 30}}])[0])

    def test_prune_keeps_history_and_drops_stale(self):
        old = day(-90)
        postings = {
            "stale": {"status": "expired", "deadline": old, "flags": ["expired"]},
            "scored": {"status": "evaluated", "deadline": old, "flags": ["expired"], "fit": 3.9},
            "postdoc": {"status": "new", "deadline": "", "flags": ["not-phd-role"]},
            "live": {"status": "new", "deadline": day(9), "flags": []},
        }
        self.assertEqual(scan.prune(postings), 2)
        self.assertEqual(sorted(postings), ["live", "scored"])


class NewSinceLastLook(Sandbox):
    def test_each_posting_is_new_once(self):
        self.put(dict(make("PhD in computational linguistics"), status="new"),
                 dict(make("PhD in speech recognition", signals=["lang-required:Dutch"]), status="new"))
        first = self.run_script(ops, "new")
        self.assertIn("New and promising (1)", first)
        self.assertIn("a gate probably blocks you: check before dropping (1)", first)
        self.assertIn("New and promising (0)", self.run_script(ops, "new"))
