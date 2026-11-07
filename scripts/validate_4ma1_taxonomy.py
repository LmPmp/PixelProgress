#!/usr/bin/env python3
"""Validate the 4MA1 taxonomy and its references against Pearson's local PDF."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

try:
    import pymupdf
except ImportError as exc:  # pragma: no cover - actionable environment error
    raise SystemExit("PyMuPDF is required. Run this with the project Python environment.") from exc


ROOT = Path(__file__).resolve().parents[1]
TAXONOMY_PATH = ROOT / "data/taxonomy/4ma1.json"
PDF_PATH = ROOT / "data/taxonomy/international-gcse-in-mathematics-spec-a.pdf"
VALID_TIERS = {"Foundation", "Higher"}
REF_RE = re.compile(r"^(\d+\.\d+)([A-M])$")
SECTION_RE = re.compile(r"^\s*(\d+\.\d+)\s*$")
LETTER_RE = re.compile(r"^\s*([A-M])(?:\s+|$)")


def specification_references() -> set[str]:
    """Read actual section/letter labels from the Foundation and Higher tables."""
    if not PDF_PATH.is_file():
        raise ValueError(f"Official specification PDF not found: {PDF_PATH}")
    doc = pymupdf.open(PDF_PATH)
    # These are the syllabus pages (printed pages 11–25 and 29–39); exclude
    # contents/index material so references are validated against the syllabus.
    pages = list(range(16, min(31, len(doc)))) + list(range(34, min(45, len(doc))))
    current = None
    found: set[str] = set()
    taxonomy = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    section_names = {
        topic["specification_section"]: topic["name"].casefold()
        for area in taxonomy.get("areas", [])
        for topic in area.get("topics", [])
    }
    for page_index in pages:
        lines = doc[page_index].get_text("text").splitlines()
        for line_index, line in enumerate(lines):
            section = SECTION_RE.match(line)
            if section and section.group(1) in section_names:
                # Section number is followed by the official topic heading;
                # this avoids interpreting formulae/page artefacts as refs.
                following = next((v.strip().casefold() for v in lines[line_index + 1:] if v.strip()), "")
                expected = section_names[section.group(1)]
                if following.startswith(expected[:8]) or expected.startswith(following[:8]):
                    current = section.group(1)
                continue
            letter = LETTER_RE.match(line)
            if current and letter:
                found.add(current + letter.group(1))
    doc.close()
    return found


def validate() -> tuple[int, int, int]:
    if not TAXONOMY_PATH.is_file():
        raise ValueError(f"Taxonomy JSON not found: {TAXONOMY_PATH}")
    data = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("qualification_code") != "4MA1":
        raise ValueError("Root must be an object with qualification_code '4MA1'.")
    areas = data.get("areas")
    if not isinstance(areas, list) or not areas:
        raise ValueError("'areas' must be a non-empty list.")

    errors: list[str] = []
    actual_refs = specification_references()
    ids: set[str] = set()
    area_ids: set[str] = set()
    topic_ids: set[str] = set()
    topics_count = skills_count = 0
    for ai, area in enumerate(areas):
        if (not isinstance(area, dict) or not isinstance(area.get("id"), str)
                or not area["id"].strip() or not isinstance(area.get("name"), str)
                or not area["name"].strip()):
            errors.append(f"areas[{ai}] needs non-empty id and name")
            continue
        if area["id"] in area_ids:
            errors.append(f"duplicate area id: {area['id']}")
        area_ids.add(area["id"])
        topics = area.get("topics")
        if not isinstance(topics, list) or not topics:
            errors.append(f"area {area['id']} needs a non-empty topics list")
            continue
        for ti, topic in enumerate(topics):
            topics_count += 1
            if (not isinstance(topic, dict) or not isinstance(topic.get("id"), str)
                    or not topic["id"].strip() or not isinstance(topic.get("name"), str)
                    or not topic["name"].strip()):
                errors.append(f"area {area['id']} topics[{ti}] needs id and name")
                continue
            if topic["id"] in topic_ids:
                errors.append(f"duplicate topic id: {topic['id']}")
            topic_ids.add(topic["id"])
            section = topic.get("specification_section")
            if not isinstance(section, str) or not re.fullmatch(r"\d+\.\d+", section):
                errors.append(f"topic {topic['id']} has malformed specification_section")
            skills = topic.get("skills")
            if not isinstance(skills, list) or not skills:
                errors.append(f"topic {topic['id']} needs a non-empty skills list")
                continue
            for si, skill in enumerate(skills):
                skills_count += 1
                where = f"{area['id']}/{topic['id']}/skills[{si}]"
                if not isinstance(skill, dict):
                    errors.append(f"{where} must be an object")
                    continue
                sid = skill.get("id")
                if not isinstance(sid, str) or not re.fullmatch(r"4ma1-[a-z0-9-]+", sid):
                    errors.append(f"{where} has malformed skill id {sid!r}")
                elif sid in ids:
                    errors.append(f"duplicate skill id: {sid}")
                else:
                    ids.add(sid)
                if not isinstance(skill.get("name"), str) or not skill["name"].strip():
                    errors.append(f"{where} has no skill name")
                refs = skill.get("specification_references")
                if not isinstance(refs, list) or not refs:
                    errors.append(f"{where} needs specification_references")
                else:
                    for ref in refs:
                        if not isinstance(ref, str) or not REF_RE.fullmatch(ref):
                            errors.append(f"{where} has malformed specification reference {ref!r}")
                        elif ref not in actual_refs:
                            errors.append(f"{where} reference {ref} is not present in the syllabus tables")
                        elif isinstance(section, str) and not ref.startswith(section):
                            errors.append(f"{where} reference {ref} does not belong to topic section {section}")
                tiers = skill.get("tiers")
                if not isinstance(tiers, list) or not tiers or not set(tiers) <= VALID_TIERS:
                    errors.append(f"{where} tiers must be a non-empty list drawn from {sorted(VALID_TIERS)}")
                if not isinstance(skill.get("specification_statement"), str) or not skill["specification_statement"].strip():
                    errors.append(f"{where} needs a specification_statement")
    if errors:
        raise ValueError("Taxonomy validation failed:\n- " + "\n- ".join(errors))
    return len(areas), topics_count, skills_count


if __name__ == "__main__":
    try:
        a, t, s = validate()
        print(f"Validation passed: {a} areas, {t} topics, {s} skills.")
        print(f"Validated references against: {PDF_PATH.relative_to(ROOT)}")
    except (ValueError, json.JSONDecodeError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
