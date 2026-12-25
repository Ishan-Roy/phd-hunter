"""The repository itself: example files, mode files, generated files, and no personal data in git."""
import re
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

from helpers import CFG, ROOT

import extract_docs  # noqa: E402
import sync_agents  # noqa: E402
from boards import BOARDS, universities  # noqa: E402

PERSONAL = ("profile/", "data/", "reports/", "output/", "documents/", "config/", "dashboard.html")
ALLOWED = ("profile/README.md", "documents/README.md")


class AgentFiles(unittest.TestCase):
    def test_generated_instruction_files_are_current(self):
        stale = [rel for rel, content in sync_agents.targets().items()
                 if not (ROOT / rel).exists() or (ROOT / rel).read_text(encoding="utf-8") != content]
        self.assertEqual(stale, [], "run: python3 scripts/sync_agents.py")


class Documents(unittest.TestCase):
    def test_docx_is_read_without_extra_packages(self):
        xml = ('<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
               "<w:p><w:r><w:t>Alex Example</w:t></w:r></w:p>"
               "<w:p><w:r><w:t>MSc thesis</w:t></w:r><w:r><w:tab/><w:t>2026</w:t></w:r></w:p>"
               "</w:body></w:document>")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cv.docx"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("word/document.xml", xml)
            self.assertEqual(extract_docs.docx_text(path), "Alex Example\nMSc thesis\t2026")


class Packaging(unittest.TestCase):
    def test_example_config_is_complete(self):
        for key in ("queries", "candidate_languages", "sources", "role_include", "role_exclude", "weights",
                    "country_bonus", "msca_blocked_countries"):
            self.assertIn(key, CFG)
        for name in set(BOARDS) - set(universities()) | {"universities"}:
            self.assertIn(name, CFG["sources"], f"templates/search.example.json lacks the board '{name}'")
        for tier in ("strong", "medium", "weak", "negative"):
            self.assertTrue(CFG["weights"][tier]["terms"])

    def test_every_mode_has_a_file_and_a_command(self):
        skill = (ROOT / ".claude" / "skills" / "phd-hunter" / "SKILL.md").read_text(encoding="utf-8")
        modes = sorted(p.stem for p in (ROOT / "modes").glob("*.md"))
        self.assertGreaterEqual(len(modes), 13)
        for mode in modes:
            self.assertIn(f"modes/{mode}.md", skill, f"SKILL.md does not route to {mode}")
            self.assertTrue((ROOT / ".claude" / "commands" / f"{mode}.md").exists(), f"no /{mode} command")

    def test_gitignore_covers_personal_files(self):
        """Asks git itself, in an empty repository that has only our .gitignore."""
        private = ["profile/cv.md", "config/search.json", "config/search.backup.json", "data/tracker.csv", "reports/x.md", "output/A001-x/letter.html",
                   "documents/thesis.pdf", "dashboard.html", "dashboard-copy.html", "phd-progress.json", "phd-progress (1).json", "cv.pdf", "docs/letter.docx",
                   "letter.eml", "mail.mbox", "deadlines.ics", "tracker.csv", ".env", ".claude/settings.local.json", "CLAUDE.local.md"]
        public = ["profile/README.md", "documents/README.md", "templates/dashboard-page.html", "templates/cv.example.md", "templates/search.example.json", ".claude/commands/scan.md"]
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / ".gitignore").write_bytes((ROOT / ".gitignore").read_bytes())
            try:
                subprocess.run(["git", "init", "-q", tmp], check=True, capture_output=True, timeout=20)
                out = subprocess.run(["git", "-c", "core.excludesFile=/dev/null", "check-ignore", "--no-index", "--stdin", "-z"], cwd=tmp, timeout=20,
                                     input="\0".join(private + public), capture_output=True, text=True)
            except (OSError, subprocess.SubprocessError):
                self.skipTest("git not available")
        self.assertEqual(sorted(filter(None, out.stdout.split("\0"))), sorted(private))

    def test_no_part_of_the_tool_is_ignored_by_git(self):
        """A file that .gitignore swallows works here and is missing for everybody else."""
        try:
            out = subprocess.run(["git", "ls-files", "--others", "--ignored", "--exclude-standard", "scripts", "templates", "reference", "modes", "batch", "docs", "tests"],
                                 cwd=ROOT, capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            self.skipTest("git not available")
        lost = [f for f in out.stdout.splitlines() if "__pycache__" not in f and not f.endswith((".pyc", ".DS_Store"))]
        self.assertEqual(lost, [])

    def test_no_merge_conflict_is_left_in_a_file(self):
        """The README once showed its visitors both sides of an unfinished merge."""
        marker = re.compile(r"^(?:<{7}|>{7}) ", re.M)
        found = [str(f.relative_to(ROOT)) for d in (".", "modes", "docs", "reference", "templates", "scripts", ".github") for f in (ROOT / d).glob("*.*")
                 if f.suffix in (".md", ".py", ".html", ".yml", ".json", ".cff", ".sh") and marker.search(f.read_text(encoding="utf-8"))]
        self.assertEqual(found, [])

    def test_no_personal_file_is_tracked(self):
        """Fails if someone commits their profile, tracker or drafts."""
        try:
            out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            self.skipTest("git not available")
        if out.returncode != 0:
            self.skipTest("not a git repository")
        ignored = subprocess.run(["git", "ls-files", "--cached", "--ignored", "--exclude-per-directory=.gitignore"], cwd=ROOT, capture_output=True, text=True, timeout=20)
        leaked = sorted({f for f in out.stdout.splitlines() if f.startswith(PERSONAL) and f not in ALLOWED} | set(ignored.stdout.splitlines()))
        self.assertEqual(leaked, [], "personal files are tracked by git: remove them with `git rm --cached`")


if __name__ == "__main__":
    unittest.main()
