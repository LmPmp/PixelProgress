#!/usr/bin/env python3
"""Validate January 2023 4MA1/1H topic classifications against source data."""

from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CLASSIFICATIONS = ROOT / "data/classifications/2023-jan-1h.json"
TAXONOMY = ROOT / "data/taxonomy/4ma1.json"


def load_json(path: Path):
    if not path.is_file():
        raise ValueError(f"Required file is missing: {path.relative_to(ROOT)}")
    return json.loads(path.read_text(encoding="utf-8"))


def validate() -> int:
    data = load_json(CLASSIFICATIONS)
    taxonomy = load_json(TAXONOMY)
    manifest_rel = data.get("source_manifest")
    if not isinstance(manifest_rel, str):
        raise ValueError("source_manifest must point to the existing extraction manifest")
    manifest_path = (ROOT / manifest_rel).resolve()
    if ROOT.resolve() not in manifest_path.parents:
        raise ValueError("source_manifest must remain inside the project")
    manifest = load_json(manifest_path)

    topic_ids = {
        topic.get("id")
        for area in taxonomy.get("areas", [])
        for topic in area.get("topics", [])
        if isinstance(topic, dict)
    }
    source_questions = manifest.get("questions")
    if not isinstance(source_questions, list):
        raise ValueError("Source manifest has no questions list")

    # A question is eligible when its extraction has no unresolved review flag,
    # and its corresponding mark-scheme pair was explicitly approved. Detected
    # warnings must have been acknowledged in the question review history.
    approved = {}
    for question in source_questions:
        mark_scheme = question.get("mark_scheme") or {}
        resolved_warnings = not question.get("problems") or question.get("reviewed") is True
        if (mark_scheme.get("verification_status", "").startswith("approved")
                and mark_scheme.get("identity_verified") is True
                and question.get("needs_review") is False
                and resolved_warnings):
            approved[question.get("id")] = question
    if len(approved) != 24:
        raise ValueError(f"Expected 24 approved question/mark-scheme pairs in source manifest; found {len(approved)}")

    records = data.get("classifications")
    if not isinstance(records, list) or len(records) != 24:
        raise ValueError("classifications must contain exactly 24 records")
    ids = [row.get("question_id") for row in records if isinstance(row, dict)]
    if len(ids) != 24 or len(set(ids)) != 24:
        raise ValueError("Classifications must reference 24 distinct question IDs")
    if set(ids) != set(approved):
        missing = sorted(set(approved) - set(ids))
        extra = sorted(set(ids) - set(approved))
        raise ValueError(f"Question IDs do not match approved source records; missing={missing}, extra={extra}")

    for index, record in enumerate(records, start=1):
        if not isinstance(record, dict):
            raise ValueError(f"Classification {index} must be an object")
        primary = record.get("primary_topic_id")
        if primary not in topic_ids:
            raise ValueError(f"{record.get('question_id')}: unknown primary topic ID {primary!r}")
        secondary = record.get("secondary_topic_ids")
        if not isinstance(secondary, list):
            raise ValueError(f"{record.get('question_id')}: secondary_topic_ids must be a list")
        if len(secondary) != len(set(secondary)):
            raise ValueError(f"{record.get('question_id')}: duplicate secondary topic IDs")
        if primary in secondary:
            raise ValueError(f"{record.get('question_id')}: primary topic repeated as secondary")
        invalid = [topic for topic in secondary if topic not in topic_ids]
        if invalid:
            raise ValueError(f"{record.get('question_id')}: unknown secondary topic IDs {invalid}")
        difficulty = record.get("difficulty")
        if type(difficulty) is not int or not 1 <= difficulty <= 5:
            raise ValueError(f"{record.get('question_id')}: difficulty must be an integer from 1 to 5")
        if not isinstance(record.get("justification"), str) or not record["justification"].strip():
            raise ValueError(f"{record.get('question_id')}: justification is required")
        if record.get("review_status") not in ("pending", "approved"):
            raise ValueError(f"{record.get('question_id')}: review_status must be 'pending' or 'approved'")
        if any(key in record for key in ("question_number", "marks", "position", "area_id")):
            raise ValueError(f"{record.get('question_id')}: source metadata must remain in the extraction manifest")
    return len(records)


if __name__ == "__main__":
    try:
        count = validate()
        print(f"Validation passed: {count} distinct approved questions; all topic IDs and ratings are valid.")
    except (ValueError, json.JSONDecodeError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
