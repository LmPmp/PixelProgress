"""Local JSON persistence for the topic classification review page."""
from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CLASSIFICATIONS = ROOT / "data/classifications/2023-jan-1h.json"
DEFAULT_TAXONOMY = ROOT / "data/taxonomy/4ma1.json"


def _read(path: Path):
    if not path.is_file():
        raise ValueError(f"Required file not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _write_atomic(path: Path, value):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def _source_manifest(classification_data, override=None):
    path = Path(override) if override else (ROOT / classification_data["source_manifest"])
    path = path.resolve()
    if ROOT.resolve() not in path.parents:
        raise ValueError("The source manifest must be inside the project.")
    return path


def _approved_questions(manifest):
    """Return question records with approved, identity-verified mark schemes."""
    approved = {}
    for question in manifest.get("questions", []):
        mark_scheme = question.get("mark_scheme") or {}
        warnings_resolved = not question.get("problems") or question.get("reviewed") is True
        if (mark_scheme.get("verification_status", "").startswith("approved")
                and mark_scheme.get("identity_verified") is True
                and question.get("needs_review") is False and warnings_resolved):
            approved[question.get("id")] = question
    return approved


def read_state(classification_path=DEFAULT_CLASSIFICATIONS,
               taxonomy_path=DEFAULT_TAXONOMY, manifest_path=None):
    classification_path = Path(classification_path)
    data = _read(classification_path)
    taxonomy = _read(Path(taxonomy_path))
    source_manifest = _source_manifest(data, manifest_path)
    manifest = _read(source_manifest)
    topics = {
        topic["id"]: {"id": topic["id"], "name": topic["name"], "area": area["name"]}
        for area in taxonomy.get("areas", [])
        for topic in area.get("topics", [])
    }
    approved = _approved_questions(manifest)
    records = data.get("classifications", [])
    if len(records) != 24 or len({r.get("question_id") for r in records}) != 24:
        raise ValueError("Classification file must contain 24 distinct question records.")
    if set(approved) != {r.get("question_id") for r in records}:
        raise ValueError("Classification records do not match the approved source questions.")
    for record in records:
        if record.get("primary_topic_id") not in topics:
            raise ValueError(f"Unknown topic ID: {record.get('primary_topic_id')!r}")
        secondaries = record.get("secondary_topic_ids")
        if not isinstance(secondaries, list) or len(secondaries) != len(set(secondaries)):
            raise ValueError(f"Invalid secondary topic list for {record.get('question_id')}.")
        if record["primary_topic_id"] in secondaries or any(t not in topics for t in secondaries):
            raise ValueError(f"Invalid topic assignment for {record.get('question_id')}.")
        difficulty = record.get("difficulty")
        if type(difficulty) is not int or not 1 <= difficulty <= 5:
            raise ValueError(f"Invalid difficulty for {record.get('question_id')}.")
        if record.get("review_status") not in ("pending", "approved"):
            raise ValueError(f"Invalid review status for {record.get('question_id')}.")
    return {"classification": data, "taxonomy": taxonomy, "manifest": manifest,
            "topics": topics, "question_count": len(approved)}


def update_classification(question_id, updates, classification_path=DEFAULT_CLASSIFICATIONS,
                          taxonomy_path=DEFAULT_TAXONOMY, manifest_path=None):
    if not isinstance(updates, dict):
        raise ValueError("Classification edits must be an object.")
    allowed = {"primary_topic_id", "secondary_topic_ids", "difficulty", "justification"}
    if set(updates) != allowed:
        raise ValueError("Edits must include primary_topic_id, secondary_topic_ids, difficulty and justification.")
    state = read_state(classification_path, taxonomy_path, manifest_path)
    topics = state["topics"]
    primary = updates["primary_topic_id"]
    secondaries = updates["secondary_topic_ids"]
    difficulty = updates["difficulty"]
    justification = updates["justification"]
    if primary not in topics:
        raise ValueError(f"Unknown primary topic ID: {primary!r}")
    if not isinstance(secondaries, list) or any(not isinstance(t, str) or t not in topics for t in secondaries):
        raise ValueError("One or more secondary topic IDs are unknown.")
    if len(secondaries) != len(set(secondaries)):
        raise ValueError("Secondary topics must not contain duplicates.")
    if primary in secondaries:
        raise ValueError("The primary topic cannot also be a secondary topic.")
    if type(difficulty) is not int or not 1 <= difficulty <= 5:
        raise ValueError("Difficulty must be an integer from 1 to 5.")
    if not isinstance(justification, str) or not justification.strip() or len(justification) > 5000:
        raise ValueError("Justification must contain 1 to 5000 characters.")
    data = state["classification"]
    record = next((r for r in data["classifications"] if r["question_id"] == question_id), None)
    if record is None:
        raise ValueError("Unknown question ID.")
    record.update({"primary_topic_id": primary, "secondary_topic_ids": secondaries,
                   "difficulty": difficulty, "justification": justification.strip(),
                   "review_status": "pending"})
    _write_atomic(Path(classification_path), data)
    return read_state(classification_path, taxonomy_path, manifest_path)


def approve_classification(question_id, classification_path=DEFAULT_CLASSIFICATIONS,
                            taxonomy_path=DEFAULT_TAXONOMY, manifest_path=None):
    state = read_state(classification_path, taxonomy_path, manifest_path)
    data = state["classification"]
    record = next((r for r in data["classifications"] if r["question_id"] == question_id), None)
    if record is None:
        raise ValueError("Unknown question ID.")
    record["review_status"] = "approved"
    _write_atomic(Path(classification_path), data)
    return read_state(classification_path, taxonomy_path, manifest_path)
