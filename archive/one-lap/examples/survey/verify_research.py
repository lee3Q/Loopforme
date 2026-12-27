"""Run from any directory with pypdf available. Synthetic fixtures only."""
import unittest
from pathlib import Path

from research import read_survey

ROOT = Path(__file__).parent


class SurveyTest(unittest.TestCase):
    def test_missing_file_is_not_evidence(self):
        row = read_survey(ROOT / "missing.pdf")
        self.assertEqual(row["error"], "FileNotFoundError")
        self.assertEqual(row["pages_read"], [])
        self.assertIsNone(row["rate_pct"])

    def test_same_pdf_different_page_scope(self):
        source = ROOT / "survey-B.pdf"
        original = read_survey(source, 1)
        candidate = read_survey(source, 2)
        self.assertEqual(original["missing"], ["Responses"])
        self.assertIsNone(original["rate_pct"])
        self.assertEqual(candidate["pages_read"], [1, 2])
        self.assertEqual(candidate["facts"]["Invitations"], {"page": 1, "value": 240})
        self.assertEqual(candidate["facts"]["Responses"], {"page": 2, "value": 180})
        self.assertEqual(candidate["rate_pct"], 75.0)

    def test_held_out_report(self):
        self.assertEqual(read_survey(ROOT / "survey-C.pdf")["rate_pct"], 62.5)


if __name__ == "__main__":
    unittest.main()
