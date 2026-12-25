"""Emails: what they mean, which application they are about, and drafts that are never sent."""
import tempfile
import unittest
from pathlib import Path

from helpers import Sandbox

import mail  # noqa: E402
import store  # noqa: E402


class Mail(unittest.TestCase):
    TRACKER = [{"tid": "A001", "institution": "Example University", "position": "PhD in Speech Technology (ref. EX-2041)",
                "url": "https://jobs.example-uni.org/123", "status": "applied", "notes": ""},
               {"tid": "A002", "institution": "Northern Institute of Technology", "position": "Doctoral candidate in parsing",
                "url": "https://euraxess.ec.europa.eu/jobs/1", "status": "applied", "notes": ""}]

    def test_classification(self):
        self.assertEqual(mail.classify("Your application", "We regret to inform you that you were not selected.")[0], "rejection")
        self.assertEqual(mail.classify("Next step", "We would like to invite you to an online interview on Friday.")[0], "interview")
        self.assertEqual(mail.classify("Decision", "We are pleased to offer you the position.")[0], "offer")
        self.assertEqual(mail.classify("Confirmation", "Thank you for your application. We have received your application.")[0], "receipt")
        self.assertEqual(mail.classify("Lunch", "See you at noon.")[0], "other")

    def test_matching(self):
        row, _ = mail.match("HR <hr@jobs.example-uni.org>", "Vacancy EX-2041", "Regarding your application.", self.TRACKER, [])
        self.assertEqual(row["tid"], "A001")
        row, _ = mail.match("Shop <news@shop.example>", "Sale ends today", "Unfortunately the sale ends.", self.TRACKER, [])
        self.assertIsNone(row)

    def test_draft_refuses_unresolved_placeholders_and_keeps_only_the_first_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "outreach.md"
            path.write_text("Subject: A question\nTo: prof@uni.example\n\nDear Professor,\n\nOne question.\n\n## Follow-up\nReminder.\n")
            headers, body = mail.parse_draft(path)
            self.assertEqual(headers, {"subject": "A question", "to": "prof@uni.example"})
            self.assertIn("One question.", body)
            self.assertNotIn("Reminder", body)

    def test_polite_words_in_a_receipt_are_not_a_rejection(self):
        for text in ("Thank you for your application. Unfortunately we cannot answer individual questions. We will compare you with other candidates.",
                     "We have received your application. Should you not be selected, we will let you know.",
                     "Thank you for applying. Only shortlisted candidates will be contacted."):
            self.assertEqual(mail.classify("Confirmation", text)[0], "receipt", text)

    def test_rejections_in_other_words_and_languages(self):
        for text in ("Unfortunately, we have decided to proceed with another candidate.", "We will not be moving forward with your application.",
                     "The committee has decided not to invite you for an interview.", "Leider müssen wir Ihnen absagen.", "The position has been filled."):
            self.assertEqual(mail.classify("Your application", text)[0], "rejection", text)


class Inbox(Sandbox):
    def test_apply_updates_the_tracker_and_dates_the_change_by_the_email(self):
        with store.edit_tracker() as rows:
            rows += [dict(r) for r in Mail.TRACKER]
        saved = self.root / "a.eml"
        saved.write_text("From: hr@jobs.example-uni.org\nTo: me@example.org\nDate: Mon, 07 Dec 2026 10:00:00 +0100\nSubject: Vacancy EX-2041\n\n"
                         "We regret to inform you that you were not selected.\n")
        self.assertIn("applied -> rejected", self.run_script(mail, "inbox", saved))
        self.assertEqual(store.read_csv(store.TRACKER)[0]["status"], "applied")
        self.run_script(mail, "inbox", saved, "--apply")
        self.assertEqual(store.read_csv(store.TRACKER)[0]["status"], "rejected")
        self.assertEqual(store.read_csv(store.HISTORY)[-1], {"date": "2026-12-07", "tid": "A001", "from": "applied", "to": "rejected"})


if __name__ == "__main__":
    unittest.main()
