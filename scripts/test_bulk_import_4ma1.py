"""Regression checks for the local bulk archive discovery/resume helpers."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import bulk_import_4ma1 as batch


class BulkArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        input_dir = self.root / "data/input"
        input_dir.mkdir(parents=True)
        self.archive = input_dir / "papers.zip"
        with zipfile.ZipFile(self.archive, "w") as archive:
            for variant in ("1H1", "1HR1", "1F1", "1FR1", "2H1", "2H2"):
                archive.writestr(f"Edexcel_iGCSE-Mathematics-A_paper-{variant}_2024-Jan_QP.pdf", b"question-pdf")
                archive.writestr(f"Edexcel_iGCSE-Mathematics-A_paper-{variant}_2024-Jan_MS.pdf", b"mark-scheme-pdf")
            archive.writestr("__MACOSX/._Edexcel_iGCSE-Mathematics-A_paper-1H1_2024-Jan_QP.pdf", b"resource-fork")

    def tearDown(self):
        self.temp.cleanup()

    def test_discovery_keeps_tiers_and_variants_separate(self):
        with patch.object(batch, "ROOT", self.root):
            archives, groups, ignored = batch.discover()
        self.assertEqual(archives, [self.archive])
        self.assertEqual(set(groups), {"2024-jan-1h1", "2024-jan-1hr1", "2024-jan-1f1", "2024-jan-1fr1", "2024-jan-2h1", "2024-jan-2h2"})
        self.assertTrue(all(set(pair) == {"QP", "MS"} for pair in groups.values()))
        self.assertEqual(ignored, [])

    def test_paper_two_identity_requires_matching_internal_paper_number(self):
        from contextlib import nullcontext
        class Page:
            def get_text(self):
                return "International GCSE Mathematics Higher Tier"
        identity = {"qualification": "4MA1", "variant": "2H", "year": 2024,
                    "series": "January", "question_paper_log_numbers": ["P12345A"],
                    "is_mark_scheme": True, "evidence": []}
        with patch.object(batch, "identity_summary", side_effect=[dict(identity), dict(identity)]), patch.object(batch, "open_source", return_value=nullcontext([Page()])):
            self.assertTrue(batch.pair_identity(None, None, "2024-jan-2h1")["verified"])
        with patch.object(batch, "identity_summary", side_effect=[dict(identity), dict(identity)]), patch.object(batch, "open_source", return_value=nullcontext([Page()])):
            result = batch.pair_identity(None, None, "2024-jan-1h1")
            self.assertFalse(result["verified"])
            self.assertIn("internal paper number conflicts with archive key", result["problems"])

    def test_regional_paper_two_identity_stays_separate(self):
        from contextlib import nullcontext
        class Page:
            def get_text(self):
                return "International GCSE Mathematics Higher Tier"
        identity = {"qualification": "4MA1", "variant": "2HR", "year": 2024,
                    "series": "January", "question_paper_log_numbers": ["P12345A"],
                    "is_mark_scheme": True, "evidence": []}
        with patch.object(batch, "identity_summary", side_effect=[dict(identity), dict(identity)]), patch.object(batch, "open_source", return_value=nullcontext([Page()])):
            self.assertTrue(batch.pair_identity(None, None, "2024-jan-2h2")["verified"])
        standard = dict(identity, variant="2H")
        with patch.object(batch, "identity_summary", side_effect=[standard, dict(identity)]), patch.object(batch, "open_source", return_value=nullcontext([Page()])):
            result = batch.pair_identity(None, None, "2024-jan-2h2")
            self.assertFalse(result["verified"])
            self.assertIn("question paper and mark scheme variants differ", result["problems"])

    def test_incomplete_or_duplicate_sequence_excludes_the_paper(self):
        for numbers in ([1, 3], [1, 2, 2, 3]):
            manifest = {"metadata": {"expected_questions": 3}, "run": "unused",
                        "questions": [{"number": n, "id": str(i)} for i, n in enumerate(numbers)]}
            result = batch.validate_paper(manifest)
            self.assertFalse(result["paper_sequence_passed"])
            self.assertEqual(result["passed_question_ids"], [])
            self.assertTrue(all(any("paper question sequence" in reason for reason in row["reasons"])
                                for row in result["excluded_records"]))

    def test_safe_extraction_preserves_the_archive_and_reuses_identical_files(self):
        extracted_root = self.root / "extracted"
        with patch.object(batch, "ROOT", self.root), patch.object(batch, "EXTRACTED", extracted_root):
            destination = batch.safe_extract(self.archive)
            first = (destination / "Edexcel_iGCSE-Mathematics-A_paper-1H1_2024-Jan_QP.pdf").read_bytes()
            batch.safe_extract(self.archive)
        self.assertEqual(first, b"question-pdf")
        self.assertTrue(self.archive.is_file())
        self.assertEqual((destination / "Edexcel_iGCSE-Mathematics-A_paper-1H1_2024-Jan_QP.pdf").read_bytes(), b"question-pdf")


if __name__ == "__main__":
    unittest.main()
