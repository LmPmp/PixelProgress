"""Persistence and validation tests for topic classification reviews."""
import json
from pathlib import Path
import tempfile
import unittest

import classification_review as review


class ClassificationReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=review.ROOT, prefix=".classification-review-test-")
        self.root = Path(self.temp.name)
        self.classifications = self.root / "classifications.json"
        self.taxonomy = self.root / "taxonomy.json"
        self.manifest = self.root / "manifest.json"
        topics = [{"id": "topic-a", "name": "Topic A"}, {"id": "topic-b", "name": "Topic B"}]
        self.taxonomy.write_text(json.dumps({"areas": [{"id": "area-a", "name": "Area A", "topics": topics}]}))
        questions = []
        records = []
        for number in range(1, 25):
            question_id = f"question-{number:02d}"
            questions.append({"id": question_id, "number": number, "needs_review": False, "problems": [],
                              "mark_scheme": {"verification_status": "approved", "identity_verified": True}})
            records.append({"question_id": question_id, "primary_topic_id": "topic-a", "secondary_topic_ids": [],
                            "difficulty": 2, "justification": "Initial classification.", "review_status": "pending"})
        self.manifest.write_text(json.dumps({"questions": questions}))
        self.classifications.write_text(json.dumps({"source_manifest": "unused", "classifications": records}))

    def tearDown(self):
        self.temp.cleanup()

    def call(self, function, *args):
        return function(*args, self.classifications, self.taxonomy, self.manifest)

    def updates(self, **changes):
        result = {"primary_topic_id": "topic-a", "secondary_topic_ids": [], "difficulty": 4,
                  "justification": "Updated after reviewing the working."}
        result.update(changes)
        return result

    def test_editing_an_approved_record_resets_it_to_pending(self):
        self.call(review.approve_classification, "question-01")
        state = self.call(review.update_classification, "question-01", self.updates(secondary_topic_ids=["topic-b"]))
        record = state["classification"]["classifications"][0]
        self.assertEqual(record["review_status"], "pending")
        self.assertEqual(record["secondary_topic_ids"], ["topic-b"])
        self.assertEqual(record["difficulty"], 4)

    def test_approval_is_persisted(self):
        self.call(review.approve_classification, "question-02")
        state = self.call(review.read_state)
        record = state["classification"]["classifications"][1]
        self.assertEqual(record["review_status"], "approved")

    def test_edit_persists_to_json(self):
        self.call(review.update_classification, "question-03", self.updates(primary_topic_id="topic-b"))
        saved = json.loads(self.classifications.read_text())["classifications"][2]
        self.assertEqual(saved["primary_topic_id"], "topic-b")
        self.assertEqual(saved["justification"], "Updated after reviewing the working.")
        self.assertEqual(saved["review_status"], "pending")

    def test_unknown_topic_id_is_rejected_without_writing(self):
        original = self.classifications.read_bytes()
        with self.assertRaisesRegex(ValueError, "Unknown primary topic"):
            self.call(review.update_classification, "question-04", self.updates(primary_topic_id="topic-unknown"))
        self.assertEqual(self.classifications.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
