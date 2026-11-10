"""Approval filtering, SVG pairing and public asset staging regression tests."""
import tempfile
import json
from source_quality import sha256, load_registry
from pathlib import Path
import unittest

from import_approved_questions import build_question_index, build_combined_question_index, write_import


SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 10 10"><path d="M0 0L10 10"/></svg>'


class ApprovedQuestionImportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.run = "papers/january-2023-1h/run-1"
        self.run_folder = self.root / "data/output" / self.run
        (self.run_folder / "questions").mkdir(parents=True)
        (self.run_folder / "mark-schemes").mkdir()
        self.questions = []
        self.records = []
        for number in range(1, 4):
            qid = f"q-{number}"
            question_svg = f"questions/{qid}.svg"
            mark_svg = f"mark-schemes/{qid}.svg"
            (self.run_folder / question_svg).write_text(SVG)
            (self.run_folder / f"questions/{qid}.pdf").write_bytes(b"synthetic crop")
            (self.run_folder / mark_svg).write_text(SVG.replace("M0 0L10 10", "M0 10L10 0"))
            pair_status = "approved" if number != 3 else "proposed"
            classification_status = "approved" if number != 2 else "pending"
            self.questions.append({
                "id": qid, "number": number, "total_marks": 4, "needs_review": False,
                "problems": [], "segments": [{"page": number, "files": {"svg": question_svg, "pdf": f"questions/{qid}.pdf"}}],
                "mark_scheme": {"verification_status": pair_status, "identity_verified": True,
                                "needs_review": False, "problems": [], "entry_number": number,
                                "total_marks": 4, "segments": [{"page": number + 4, "files": {"svg": mark_svg}}]},
            })
            self.records.append({"question_id": qid, "review_status": classification_status,
                                 "primary_topic_id": "topic-algebra", "secondary_topic_ids": ["topic-number"],
                                 "difficulty": 3})
        self.manifest = {"run": self.run, "source_label": "january-paper.pdf", "metadata": {
            "expected_questions": 3, "series": "January", "year": 2023,
            "paper_code": "4MA1", "variant": "1H", "original_pdf_filename": "january-paper.pdf"},
            "questions": self.questions}
        self.classifications = {"classifications": self.records}
        self.taxonomy = {"areas": [
            {"name": "Algebra", "topics": [{"id": "topic-algebra", "name": "Algebra"}]},
            {"name": "Number", "topics": [{"id": "topic-number", "name": "Number"}]},
        ]}

        source = self.root / "data/input/january-paper.pdf"
        source.parent.mkdir(parents=True)
        source.write_bytes(b"synthetic reviewed question source")
        source_hash = sha256(source)
        self.manifest["source_sha256"] = source_hash
        reviews = {"sources": {source_hash: {"status": "clean", "path": "data/input/january-paper.pdf"}}, "questions": {}}
        for q in self.questions:
            files = [self.run_folder / name for name in q["segments"][0]["files"].values()]
            reviews["questions"][q["id"]] = {"status": "clean", "sourceSha256": source_hash,
                "extracted": {str(p.relative_to(self.root)): sha256(p) for p in files}}
        self.quality_path = self.root / "data/website/source-quality.json"
        self.quality_path.parent.mkdir(parents=True)
        self.quality_path.write_text(json.dumps(reviews))
        load_registry.cache_clear()

    def test_unreviewed_source_is_excluded_even_with_approved_pair_and_classification(self):
        self.quality_path.write_text('{}')
        load_registry.cache_clear()
        # Avoid scanning the deliberately non-PDF fixture; the direct source gate
        # is checked independently from optional source discovery.
        self.manifest["source_label"] = "unavailable.pdf"
        index, _, skipped = build_question_index(self.root, self.manifest, self.classifications, self.taxonomy)
        self.assertEqual(index["questionCount"], 0)
        self.assertTrue(all("source quality" in row["reason"] for row in skipped))

    def tearDown(self):
        self.temp.cleanup()

    def test_only_fully_approved_records_are_imported_and_pair_paths_stay_paired(self):
        index, plan, skipped = build_question_index(self.root, self.manifest, self.classifications, self.taxonomy)
        self.assertEqual(index["questionCount"], 1)
        self.assertEqual([row["question_id"] for row in skipped], ["q-2", "q-3"])
        entry = index["questions"][0]
        self.assertEqual(entry["id"], "q-1")
        self.assertEqual(entry["questionNumber"], 1)
        self.assertEqual(entry["primaryTopicId"], "topic-algebra")
        self.assertEqual(entry["secondaryTopicIds"], ["topic-number"])
        self.assertEqual(len(entry["questionSvgs"]), 1)
        self.assertEqual(len(entry["markSchemeSvgs"]), 1)
        self.assertEqual(len(plan), 2)

        write_import(self.root, index, plan)
        question_path = self.root / "public" / entry["questionSvgs"][0]["src"].lstrip("/")
        mark_path = self.root / "public" / entry["markSchemeSvgs"][0]["src"].lstrip("/")
        self.assertEqual(question_path.read_text(), SVG)
        self.assertIn("M0 10L10 0", mark_path.read_text())
        self.assertTrue((self.root / "data/website/question-index.json").is_file())

    def test_unreviewed_extraction_warning_is_excluded(self):
        self.questions[0]["problems"] = ["crop warning"]
        index, _, skipped = build_question_index(self.root, self.manifest, self.classifications, self.taxonomy)
        self.assertEqual(index["questionCount"], 0)
        self.assertEqual(skipped[0]["question_id"], "q-1")

    def test_automatically_validated_record_is_publishable_without_manual_approval(self):
        question = self.questions[0]
        question["automatic_validation"] = {"passed": True, "validator": "bulk-4ma1-v1"}
        question["mark_scheme"].update({
            "verification_status": "approved_auto_validated",
            "automatic_validation": {"passed": True, "validator": "bulk-4ma1-v1"},
        })
        self.records[0]["review_status"] = "auto_validated"
        self.records[0]["automatic_validation"] = {"passed": True, "validator": "bulk-4ma1-v1"}
        index, plan, skipped = build_question_index(self.root, self.manifest, self.classifications, self.taxonomy)
        self.assertEqual([row["id"] for row in index["questions"]], ["q-1"])
        self.assertEqual(len(plan), 2)
        self.assertEqual([row["question_id"] for row in skipped], ["q-2", "q-3"])

    def test_combined_import_deduplicates_same_exam_paper_and_question_number(self):
        self.questions[1]["automatic_validation"] = {"passed": True, "validator": "bulk-4ma1-v1"}
        self.questions[1]["mark_scheme"].update({"verification_status": "approved_auto_validated", "automatic_validation": {"passed": True, "validator": "bulk-4ma1-v1"}})
        self.records[1].update({"review_status": "auto_validated", "automatic_validation": {"passed": True, "validator": "bulk-4ma1-v1"}})
        first, _, _ = build_question_index(self.root, self.manifest, self.classifications, self.taxonomy)
        combined, _, skipped = build_combined_question_index(self.root, [(self.manifest,self.classifications),(self.manifest,self.classifications)], self.taxonomy)
        self.assertEqual(combined["questionCount"], first["questionCount"])
        duplicates = [x for x in skipped if "duplicate examination sitting" in x["reason"]]
        self.assertEqual(len(duplicates), first["questionCount"])


if __name__ == "__main__":
    unittest.main()
