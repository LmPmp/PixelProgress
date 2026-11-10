#!/usr/bin/env python3
"""Copy only approved 4MA1 question/mark-scheme SVGs into the Next.js site."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
from source_quality import question_review_reason, flag_unreviewed_source


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CLASSIFICATIONS = ROOT / "data/classifications/2023-jan-1h.json"
DEFAULT_TAXONOMY = ROOT / "data/taxonomy/4ma1.json"
INDEX_RELATIVE = Path("data/website/question-index.json")
PUBLIC_RELATIVE = Path("public/question-bank")
MARKER = ".generated-by-4ma1-importer"
BULK_CLASSIFICATIONS = Path("data/classifications/bulk-4ma1")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def topic_map(taxonomy):
    return {
        topic["id"]: {"id": topic["id"], "name": topic["name"], "area": area["name"]}
        for area in taxonomy.get("areas", [])
        for topic in area.get("topics", [])
    }


def is_extraction_approved(question):
    automatic = question.get("automatic_validation") or {}
    if automatic.get("passed") is True and automatic.get("validator") == "bulk-4ma1-v1":
        return True
    # Clean, unflagged single-page records need no manual acknowledgement.
    # Any flagged/diagnostic record must have been explicitly reviewed.
    has_diagnostics = bool(question.get("problems") or question.get("detection_problems"))
    return question.get("needs_review") is False and (not has_diagnostics or question.get("reviewed") is True)


def is_pair_approved(pair):
    if pair and pair.get("verification_status") == "approved_auto_validated":
        automatic = pair.get("automatic_validation") or {}
        return (automatic.get("passed") is True and automatic.get("validator") == "bulk-4ma1-v1"
                and pair.get("identity_verified") is True and pair.get("needs_review") is False
                and not pair.get("problems"))
    if not (pair and pair.get("verification_status", "").startswith("approved")
            and pair.get("identity_verified") is True and pair.get("needs_review") is False):
        return False
    diagnostics = pair.get("problems") or []
    return not diagnostics or (pair.get("approved_diagnostics") == diagnostics
                               and bool(pair.get("approved_question_signature")))


def safe_svg_path(run_folder: Path, relative: str) -> Path:
    candidate = (run_folder / relative).resolve()
    if not candidate.is_relative_to(run_folder.resolve()) or candidate.suffix.lower() != ".svg":
        raise ValueError(f"Unsafe or non-SVG asset path: {relative!r}")
    if not candidate.is_file():
        raise ValueError(f"Missing SVG asset: {candidate}")
    # Validate the source file before copying it into the public tree.
    try:
        root = ET.parse(candidate).getroot()
    except (ET.ParseError, OSError) as exc:
        raise ValueError(f"Invalid SVG asset: {candidate}") from exc
    if root.tag.rsplit("}", 1)[-1] != "svg":
        raise ValueError(f"Asset is not an SVG document: {candidate}")
    return candidate


def svg_dimensions(path: Path):
    root = ET.parse(path).getroot()
    try:
        width = float(re.match(r"^[0-9.]+", root.attrib["width"]).group())
        height = float(re.match(r"^[0-9.]+", root.attrib["height"]).group())
    except (KeyError, AttributeError, ValueError) as exc:
        raise ValueError(f"SVG has no usable intrinsic dimensions: {path}") from exc
    if width <= 0 or height <= 0:
        raise ValueError(f"SVG dimensions must be positive: {path}")
    return max(1, round(width)), max(1, round(height))


def build_question_index(root: Path, manifest: dict, classification_data: dict, taxonomy: dict):
    """Build entries and a source-to-public asset copy plan from approved records."""
    root = Path(root).resolve()
    topic_index = topic_map(taxonomy)
    by_question_id = {}
    for record in classification_data.get("classifications", []):
        qid = record.get("question_id")
        if not qid or qid in by_question_id:
            raise ValueError(f"Missing or duplicate classification question ID: {qid!r}")
        by_question_id[qid] = record

    run_folder = (root / "data/output" / manifest["run"]).resolve()
    output_root = (root / "data/output").resolve()
    if not run_folder.is_relative_to(output_root):
        raise ValueError("Extraction run path escapes data/output.")

    flag_unreviewed_source(root, manifest)
    entries = []
    copy_plan = []
    skipped = []
    seen_ids = set()
    expected = manifest.get("metadata", {}).get("expected_questions")
    for position, question in enumerate(manifest.get("questions", []), start=1):
        qid = question.get("id")
        if not qid or qid in seen_ids:
            raise ValueError(f"Missing or duplicate extraction question ID: {qid!r}")
        seen_ids.add(qid)
        classification = by_question_id.get(qid)
        pair = question.get("mark_scheme")
        reasons = []
        quality_reason = question_review_reason(root, manifest.get("source_sha256"), question, run_folder)
        if quality_reason:
            reasons.append(quality_reason)
        if not is_extraction_approved(question):
            reasons.append("extraction not approved or still flagged")
        if not is_pair_approved(pair):
            reasons.append("mark-scheme pairing not approved")
        classification_auto = (classification or {}).get("automatic_validation") or {}
        classification_is_publishable = bool(
            classification and (
                classification.get("review_status") == "approved"
                or (classification.get("review_status") == "auto_validated"
                    and classification_auto.get("passed") is True
                    and classification_auto.get("validator") == "bulk-4ma1-v1")
            )
        )
        if not classification_is_publishable:
            reasons.append("topic classification not approved")
        if reasons:
            skipped.append({"question_id": qid, "reason": "; ".join(reasons)})
            continue

        primary = classification.get("primary_topic_id")
        secondary = classification.get("secondary_topic_ids")
        difficulty = classification.get("difficulty")
        if primary not in topic_index:
            raise ValueError(f"{qid}: unknown primary topic ID {primary!r}")
        if (not isinstance(secondary, list) or len(secondary) != len(set(secondary))
                or primary in secondary or any(topic not in topic_index for topic in secondary)):
            raise ValueError(f"{qid}: invalid secondary topic assignment")
        if type(difficulty) is not int or not 1 <= difficulty <= 5:
            raise ValueError(f"{qid}: difficulty must be an integer from 1 to 5")
        if type(question.get("number")) is not int or type(question.get("total_marks")) is not int:
            skipped.append({"question_id": qid, "reason": "missing original question number or total marks"})
            continue
        if pair.get("entry_number") != question["number"] or pair.get("total_marks") != question["total_marks"]:
            raise ValueError(f"{qid}: question/mark-scheme number or total marks do not match")
        question_segments = question.get("segments") or []
        mark_segments = pair.get("segments") or []
        if not question_segments or not mark_segments:
            skipped.append({"question_id": qid, "reason": "missing question or mark-scheme segment"})
            continue
        if any(not isinstance(segment.get("page"), int) or not segment.get("files", {}).get("svg")
               for segment in question_segments + mark_segments):
            skipped.append({"question_id": qid, "reason": "incomplete question or mark-scheme SVG segment metadata"})
            continue

        # Keep generated assets segregated from the original extraction files.
        safe_id = re.sub(r"[^A-Za-z0-9_-]", "-", qid)
        question_assets, mark_assets = [], []
        for kind, segments, destination, target in (
            ("question", question_segments, question_assets, "question"),
            ("mark-scheme", mark_segments, mark_assets, "mark-scheme"),
        ):
            for segment_index, segment in enumerate(segments, start=1):
                source = safe_svg_path(run_folder, segment["files"]["svg"])
                public_path = Path("question-bank/assets") / safe_id / f"{target}-{segment_index:02d}.svg"
                width, height = svg_dimensions(source)
                destination.append({"src": "/" + public_path.as_posix(), "width": width, "height": height})
                copy_plan.append((source, public_path))

        entries.append({
            "id": qid,
            "primaryTopicId": primary,
            "secondaryTopicIds": secondary,
            "difficulty": difficulty,
            "questionNumber": question["number"],
            "marks": question["total_marks"],
            "paperPosition": position,
            "exam": {
                "series": manifest.get("metadata", {}).get("series"),
                "year": manifest.get("metadata", {}).get("year"),
                "paperCode": manifest.get("metadata", {}).get("paper_code"),
                "variant": manifest.get("metadata", {}).get("variant"),
            },
            "questionSvgs": question_assets,
            "markSchemeSvgs": mark_assets,
        })

    extra_ids = set(by_question_id) - seen_ids
    if extra_ids:
        raise ValueError(f"Classifications refer to questions absent from the manifest: {sorted(extra_ids)}")
    if expected is not None and len(manifest.get("questions", [])) != expected:
        raise ValueError(f"Manifest expected {expected} questions but contains {len(manifest.get('questions', []))}.")
    index = {
        "schemaVersion": 1,
        "qualificationCode": manifest.get("metadata", {}).get("paper_code", "4MA1"),
        "source": {
            "filename": manifest.get("metadata", {}).get("original_pdf_filename", manifest.get("source_label")),
            "series": manifest.get("metadata", {}).get("series"),
            "year": manifest.get("metadata", {}).get("year"),
            "paperCode": manifest.get("metadata", {}).get("paper_code"),
            "variant": manifest.get("metadata", {}).get("variant"),
            "extractionRun": manifest.get("run"),
        },
        "questionCount": len(entries),
        "questions": entries,
    }
    return index, copy_plan, skipped


def build_combined_question_index(root: Path, sources, taxonomy: dict):
    """Combine separately validated paper manifests without replacing their metadata."""
    entries, copy_plan, skipped, papers = [], [], [], []
    published_keys = set()
    for manifest, classification_data in sources:
        index, plan, local_skipped = build_question_index(root, manifest, classification_data, taxonomy)
        source = index["source"]
        paper_key = (source.get("year"), source.get("series"), source.get("variant"))
        papers.append(source)
        included_ids = set()
        for entry in index["questions"]:
            dedupe_key = (*paper_key, entry["questionNumber"])
            if dedupe_key in published_keys:
                skipped.append({"question_id": entry["id"], "reason": "duplicate examination sitting, variant and question number"})
                continue
            published_keys.add(dedupe_key)
            included_ids.add(re.sub(r"[^A-Za-z0-9_-]", "-", entry["id"]))
            entries.append(entry)
        copy_plan.extend((src, target) for src, target in plan if len(target.parts) > 2 and target.parts[2] in included_ids)
        skipped.extend(local_skipped)
    # Existing approved January rows must always remain present in addition to
    # auto-validated bulk rows. These inputs are sorted by their caller.
    if not entries:
        raise ValueError("No publishable question/mark-scheme/classification records are available.")
    result = {"schemaVersion": 1, "qualificationCode": "4MA1", "source": papers[0],
              "sources": papers, "questionCount": len(entries), "questions": entries}
    return result, copy_plan, skipped


def write_import(root: Path, index: dict, copy_plan):
    root = Path(root).resolve()
    managed = root / PUBLIC_RELATIVE
    managed.mkdir(parents=True, exist_ok=True)
    marker = managed / MARKER
    assets_root = managed / "assets"
    if managed.exists() and any(managed.iterdir()) and not marker.is_file():
        raise ValueError(f"Refusing to replace unmarked public asset directory: {managed}")
    index_path = root / INDEX_RELATIVE
    index_path.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("Generated by scripts/import_approved_questions.py\n", encoding="utf-8")

    with tempfile.TemporaryDirectory(prefix=".staged-assets-", dir=managed) as temp_name:
        staged = Path(temp_name) / "assets"
        for source, relative_target in copy_plan:
            target = staged / relative_target.relative_to("question-bank/assets")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        if assets_root.exists():
            if not marker.is_file():
                raise ValueError("Refusing to replace generated assets without the ownership marker.")
            shutil.rmtree(assets_root)
        os.replace(staged, assets_root)
    temp_index = index_path.with_suffix(".json.tmp")
    temp_index.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp_index.replace(index_path)


def run_import(root=ROOT, classification_path=DEFAULT_CLASSIFICATIONS, taxonomy_path=DEFAULT_TAXONOMY):
    root = Path(root).resolve()
    classifications = read_json(Path(classification_path))
    taxonomy = read_json(Path(taxonomy_path))
    datasets = []
    paths = [(Path(classification_path), classifications)]
    bulk_dir = root / BULK_CLASSIFICATIONS
    if bulk_dir.is_dir():
        paths.extend((path, read_json(path)) for path in sorted(bulk_dir.glob("*.json")))
    for _, dataset in paths:
        manifest_path = (root / dataset["source_manifest"]).resolve()
        if not manifest_path.is_relative_to(root / "data/output"):
            raise ValueError("Classification source_manifest must point inside data/output.")
        datasets.append((read_json(manifest_path), dataset))
    index, plan, skipped = build_combined_question_index(root, datasets, taxonomy)
    if not index["questions"]:
        raise ValueError("No complete, approved question/mark-scheme/classification records are available.")
    write_import(root, index, plan)
    return index, skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--classifications", type=Path, default=DEFAULT_CLASSIFICATIONS)
    parser.add_argument("--taxonomy", type=Path, default=DEFAULT_TAXONOMY)
    args = parser.parse_args()
    index, skipped = run_import(ROOT, args.classifications, args.taxonomy)
    print(f"Imported {index['questionCount']} approved or auto-validated questions to {INDEX_RELATIVE}.")
    if skipped:
        print(f"Skipped {len(skipped)} questions:")
        for item in skipped:
            print(f"  {item['question_id']}: {item['reason']}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Import failed: {exc}")
