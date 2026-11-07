#!/usr/bin/env python3
"""Resumable local Paper 1 and 2H import runner for Edexcel 4MA1 ZIP archives.

The script deliberately keeps extraction, pairing and publication validation
per paper. It uses the existing PyMuPDF pipeline and never calls a network API.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/pdf_processing"))

from bulk_2h1_classifications import MANUAL_CLASSIFICATIONS_2H
from bulk_2h2_classifications import MANUAL_CLASSIFICATIONS_2HR

from extract import OUTPUT, export_region, load_page, open_source
from mark_detection import document_identity
from mark_schemes import extract_and_pair, refresh, signature
from papers import atomic_json, create_run, read_run, run_folder, source_hash

REPORT = ROOT / "data/output/bulk-import-report.json"
EXTRACTED = ROOT / "data/input/bulk_archive"
CLASSIFICATION_DIR = ROOT / "data/classifications/bulk-4ma1"
FILENAME = re.compile(
    r"(?P<filename_variant>[12](?:HR|FR|H|F)\d?)\D+(?P<year>20\d{2})\D*"
    r"(?P<series>January|Jan|June|Jun|November|Nov)(?=$|[^A-Za-z])",
    re.I,
)
FILENAME_DATE_FIRST = re.compile(
    r"(?P<year>20\d{2})\D*(?P<series>January|Jan|June|Jun|November|Nov)(?=$|[^A-Za-z])\D+"
    r"(?P<filename_variant>[12](?:HR|FR|H|F)\d?)",
    re.I,
)
QP_NAME = re.compile(r"(?:^|[_. -])(?:QP|Question[_. -]*Paper)(?:$|[_. -])", re.I)
MS_NAME = re.compile(r"(?:^|[_. -])(?:MS|Mark[_. -]*Scheme)(?:$|[_. -])", re.I)

# Codex's topic-level classifications, made from the extracted question and
# corresponding mark-scheme content. Tuples are (primary topic, difficulty,
# secondary topic IDs). No free-form taxonomy labels are generated.
MANUAL_CLASSIFICATIONS = {
    "2019-jun-paper-1": {
        2: ("topic-3-3", 2, []), 4: ("topic-3-3", 2, []), 5: ("topic-6-3", 3, []),
        6: ("topic-4-10", 2, []), 7: ("topic-1-9", 2, []), 8: ("topic-1-6", 3, []),
        9: ("topic-4-9", 3, ["topic-4-8"]), 10: ("topic-1-4", 2, []), 11: ("topic-1-8", 3, []),
        13: ("topic-6-3", 3, []), 14: ("topic-1-5", 2, []), 16: ("topic-3-1", 2, []),
        17: ("topic-4-11", 3, []), 18: ("topic-4-8", 3, []), 21: ("topic-4-10", 4, []),
        22: ("topic-3-3", 4, ["topic-2-2"]), 23: ("topic-3-3", 4, ["topic-4-7"]),
    },
    "2020-jan-paper-1": {
        2: ("topic-1-1", 2, []), 3: ("topic-4-9", 3, ["topic-2-4"]), 4: ("topic-6-2", 3, []),
        5: ("topic-1-7", 3, []), 6: ("topic-1-9", 2, []), 7: ("topic-2-2", 3, ["topic-2-4"]),
        8: ("topic-5-2", 2, []), 9: ("topic-4-8", 2, []), 10: ("topic-2-8", 3, []),
        11: ("topic-1-6", 4, ["topic-2-4"]), 12: ("topic-6-2", 3, ["topic-6-1"]),
        13: ("topic-4-10", 3, ["topic-4-4"]), 14: ("topic-4-8", 4, ["topic-4-9"]),
        16: ("topic-1-8", 3, []), 18: ("topic-6-3", 3, []), 19: ("topic-4-8", 4, ["topic-4-10"]),
        21: ("topic-3-2", 4, []),
    },
    "2021-jan-paper-1": {
        2: ("topic-6-2", 3, []), 3: ("topic-4-10", 3, ["topic-4-4"]), 4: ("topic-1-5", 2, []),
        5: ("topic-2-2", 3, ["topic-2-4"]), 6: ("topic-1-9", 2, []), 7: ("topic-1-6", 3, []),
        8: ("topic-4-9", 3, []), 9: ("topic-2-7", 3, ["topic-2-2"]), 10: ("topic-4-8", 3, []),
        11: ("topic-6-2", 3, ["topic-6-1"]), 12: ("topic-2-2", 3, []), 13: ("topic-3-3", 2, []),
        14: ("topic-6-3", 3, []), 15: ("topic-1-8", 3, []), 16: ("topic-4-8", 4, []),
        17: ("topic-3-4", 5, ["topic-4-10"]), 18: ("topic-2-2", 3, []),
        19: ("topic-2-7", 4, ["topic-2-6"]), 20: ("topic-4-11", 4, []),
        21: ("topic-3-3", 3, []), 24: ("topic-3-1", 4, ["topic-2-2"]),
    },
    "2021-jun-paper-1": {
        2: ("topic-3-1", 2, []), 3: ("topic-4-9", 3, ["topic-2-4"]), 4: ("topic-1-7", 3, []),
        5: ("topic-2-2", 3, ["topic-2-3"]), 6: ("topic-6-3", 3, []), 7: ("topic-2-8", 3, []),
        8: ("topic-1-9", 2, []), 9: ("topic-2-7", 4, ["topic-2-2"]), 10: ("topic-6-2", 3, []),
        11: ("topic-1-4", 3, []), 12: ("topic-4-9", 2, []), 13: ("topic-2-2", 3, []),
        14: ("topic-6-2", 2, []), 15: ("topic-4-6", 4, ["topic-4-1"]), 16: ("topic-1-2", 4, ["topic-2-2"]),
        17: ("topic-2-2", 4, []), 18: ("topic-6-1", 3, ["topic-6-2"]), 19: ("topic-1-5", 3, []),
        20: ("topic-1-8", 3, []), 21: ("topic-2-3", 3, []), 22: ("topic-4-8", 4, ["topic-4-10"]),
        23: ("topic-3-1", 3, []), 24: ("topic-3-2", 4, []), 25: ("topic-4-9", 5, ["topic-4-6"]),
    },
    "2021-nov-paper-1": {
        7: ("topic-1-1", 3, []), 10: ("topic-4-10", 4, []), 11: ("topic-6-1", 3, ["topic-6-2"]),
        13: ("topic-1-8", 4, ["topic-4-8"]), 14: ("topic-5-1", 4, ["topic-5-2"]), 16: ("topic-1-5", 4, []),
    },
    "2022-jan-paper-1": {
        2: ("topic-1-7", 2, []), 3: ("topic-4-8", 2, []), 4: ("topic-1-6", 3, []),
        5: ("topic-6-2", 3, []), 6: ("topic-2-7", 3, ["topic-2-8"]), 7: ("topic-1-5", 2, []),
        8: ("topic-1-9", 2, []), 9: ("topic-4-9", 3, ["topic-4-8"]), 10: ("topic-3-3", 3, []),
        11: ("topic-1-6", 4, []), 12: ("topic-6-1", 3, ["topic-6-2"]), 14: ("topic-6-3", 3, []),
        15: ("topic-2-5", 4, []), 16: ("topic-4-9", 3, []), 17: ("topic-4-11", 4, ["topic-4-10"]),
        18: ("topic-1-8", 3, []), 19: ("topic-2-7", 4, ["topic-2-6"]),
        20: ("topic-2-2", 4, ["topic-3-3"]), 21: ("topic-4-8", 5, ["topic-4-10"]),
        23: ("topic-3-3", 2, []), 24: ("topic-3-4", 5, []),
    },
    "2022-jun-paper-1": {
        1: ("topic-3-1", 3, []), 2: ("topic-6-3", 3, []), 3: ("topic-1-1", 2, []),
        4: ("topic-4-2", 3, []), 5: ("topic-2-4", 3, ["topic-2-2"]), 6: ("topic-1-6", 3, []),
        8: ("topic-1-9", 2, []), 9: ("topic-1-4", 3, []), 10: ("topic-4-7", 3, ["topic-4-8"]),
        11: ("topic-2-2", 4, []), 12: ("topic-6-3", 3, []), 14: ("topic-3-2", 3, []),
        16: ("topic-1-4", 3, []), 17: ("topic-3-4", 5, []), 18: ("topic-4-8", 4, []),
        19: ("topic-4-9", 4, []), 20: ("topic-3-3", 3, []), 21: ("topic-6-1", 3, []),
        22: ("topic-4-10", 5, ["topic-4-9"]),
    },
    "2023-jun-paper-1": {
        2: ("topic-6-2", 2, []), 3: ("topic-1-6", 3, []), 4: ("topic-5-2", 3, []),
        5: ("topic-4-8", 3, ["topic-4-9"]), 6: ("topic-2-2", 3, ["topic-2-7", "topic-1-4"]),
        7: ("topic-2-8", 3, []), 8: ("topic-1-1", 3, []), 9: ("topic-2-6", 4, []),
        10: ("topic-6-2", 2, []), 11: ("topic-3-4", 5, []), 12: ("topic-6-2", 3, ["topic-6-1"]),
        13: ("topic-3-3", 3, []), 14: ("topic-2-2", 3, []), 16: ("topic-1-5", 3, []),
        17: ("topic-3-2", 4, []), 18: ("topic-6-1", 3, []), 19: ("topic-5-1", 4, []),
        21: ("topic-3-3", 2, []), 22: ("topic-4-9", 4, []), 23: ("topic-4-11", 4, ["topic-4-10"]),
    },
    "2023-nov-paper-1": {
        2: ("topic-2-2", 3, ["topic-2-4"]), 3: ("topic-1-6", 3, []), 4: ("topic-6-3", 3, []),
        5: ("topic-4-9", 3, []), 6: ("topic-1-6", 3, []), 7: ("topic-1-1", 2, []),
        8: ("topic-2-8", 3, []), 9: ("topic-1-9", 3, []), 10: ("topic-4-8", 4, []),
        11: ("topic-2-2", 4, []), 12: ("topic-3-3", 4, []), 13: ("topic-6-2", 3, ["topic-6-1"]),
        15: ("topic-2-3", 3, []), 16: ("topic-3-4", 5, []), 17: ("topic-6-1", 3, []),
        18: ("topic-4-8", 4, ["topic-4-4"]), 20: ("topic-6-3", 4, []),
        21: ("topic-4-10", 4, ["topic-4-8"]), 23: ("topic-4-11", 4, ["topic-4-10"]),
    },
}

# Separate regional Higher (1HR) classifications. These are keyed by archive
# paper key so the same sitting's 1H and 1HR papers never overwrite each other.
MANUAL_CLASSIFICATIONS_1HR = {
    "2018-jun-1h2": {
        1: ("topic-4-9", 3, ["topic-4-8"]), 2: ("topic-6-2", 3, []),
        3: ("topic-5-2", 3, []), 4: ("topic-1-7", 2, []), 5: ("topic-2-2", 3, []),
        6: ("topic-4-1", 3, []), 7: ("topic-3-1", 2, []), 8: ("topic-1-9", 2, []),
        9: ("topic-4-10", 3, ["topic-4-4"]), 10: ("topic-2-6", 3, []),
        11: ("topic-4-4", 2, []), 12: ("topic-1-6", 3, []), 13: ("topic-1-2", 3, []),
        14: ("topic-2-2", 3, ["topic-1-4"]), 15: ("topic-6-3", 3, []),
        16: ("topic-4-6", 4, ["topic-2-7"]), 17: ("topic-6-1", 3, []),
        18: ("topic-4-8", 4, []), 19: ("topic-3-4", 5, []),
        20: ("topic-3-2", 4, []), 21: ("topic-2-2", 3, []), 22: ("topic-4-10", 4, []),
    },
    "2019-jun-1h2": {
        1: ("topic-4-10", 2, []), 2: ("topic-4-2", 2, []), 3: ("topic-1-5", 2, []),
        4: ("topic-2-4", 1, []), 5: ("topic-1-1", 3, ["topic-1-4"]),
        6: ("topic-1-6", 3, []), 7: ("topic-4-9", 3, ["topic-4-8"]),
        8: ("topic-6-2", 2, []), 9: ("topic-1-4", 2, []), 10: ("topic-4-4", 2, []),
        11: ("topic-1-7", 3, []), 12: ("topic-4-4", 3, []), 13: ("topic-1-5", 2, []),
        14: ("topic-6-3", 3, []), 15: ("topic-3-3", 3, []), 16: ("topic-3-4", 5, []),
        17: ("topic-6-1", 3, []), 19: ("topic-3-1", 4, []), 20: ("topic-1-9", 3, ["topic-1-4"]),
        21: ("topic-3-3", 3, []), 22: ("topic-2-7", 4, ["topic-2-6"]),
        23: ("topic-4-6", 4, ["topic-4-1"]),
    },
    "2020-jan-1h2": {
        2: ("topic-1-2", 2, []), 5: ("topic-4-9", 2, []), 6: ("topic-2-7", 2, []),
        7: ("topic-1-6", 3, []), 8: ("topic-6-2", 2, []), 9: ("topic-4-10", 3, ["topic-4-4"]),
        10: ("topic-2-2", 3, []), 14: ("topic-4-6", 3, []), 15: ("topic-4-8", 3, []),
        16: ("topic-6-3", 3, []), 19: ("topic-6-1", 3, []), 20: ("topic-4-10", 4, ["topic-4-9"]),
        21: ("topic-4-8", 4, ["topic-4-10"]), 23: ("topic-3-4", 5, []),
    },
    "2021-jan-1h2": {
        1: ("topic-1-2", 2, []), 2: ("topic-6-2", 3, []), 4: ("topic-4-4", 2, []),
        7: ("topic-1-6", 3, []), 8: ("topic-4-2", 3, []),
        10: ("topic-4-9", 4, ["topic-4-8"]), 13: ("topic-5-1", 2, []),
        14: ("topic-4-6", 3, ["topic-4-1"]), 18: ("topic-6-1", 4, []),
        19: ("topic-1-8", 3, []), 20: ("topic-3-4", 5, []), 21: ("topic-3-1", 4, []),
    },
    "2022-jan-1h2": {
        2: ("topic-6-3", 2, []), 3: ("topic-4-8", 3, []), 4: ("topic-3-3", 3, []),
        5: ("topic-6-2", 3, []), 6: ("topic-1-1", 3, ["topic-1-4"]),
        7: ("topic-4-4", 3, []), 8: ("topic-1-9", 2, ["topic-1-4"]),
        9: ("topic-2-2", 3, ["topic-2-7", "topic-1-4"]),
        10: ("topic-4-10", 3, []), 11: ("topic-4-9", 2, []),
        12: ("topic-2-2", 4, []), 13: ("topic-6-3", 3, []), 14: ("topic-4-6", 3, ["topic-4-1"]),
        15: ("topic-2-2", 3, []), 16: ("topic-3-1", 4, []), 17: ("topic-1-5", 3, []),
        18: ("topic-4-11", 4, []), 19: ("topic-2-2", 4, ["topic-2-7"]),
        20: ("topic-5-2", 3, ["topic-3-3"]), 21: ("topic-6-1", 3, []),
        22: ("topic-4-8", 4, []), 23: ("topic-3-4", 5, []),
    },
    "2022-jun-1h2": {
        2: ("topic-3-1", 3, []), 3: ("topic-6-2", 2, []), 4: ("topic-1-6", 3, []),
        5: ("topic-2-2", 4, ["topic-2-7"]), 6: ("topic-1-2", 2, []),
        7: ("topic-4-10", 3, ["topic-4-4"]), 8: ("topic-1-6", 3, []),
        9: ("topic-2-8", 2, []), 10: ("topic-3-3", 2, []),
        11: ("topic-4-8", 4, []), 12: ("topic-1-4", 3, []), 13: ("topic-6-2", 3, []),
        14: ("topic-2-6", 3, []), 15: ("topic-4-6", 3, ["topic-4-1"]),
        18: ("topic-4-8", 4, ["topic-4-10"]), 19: ("topic-6-1", 3, []),
        22: ("topic-3-4", 5, []), 23: ("topic-2-2", 4, ["topic-2-7"]),
        24: ("topic-6-3", 3, []), 25: ("topic-3-1", 4, []),
    },
    "2023-jan-1h2": {
        2: ("topic-4-10", 3, ["topic-4-9"]), 3: ("topic-6-2", 3, []),
        4: ("topic-1-6", 3, []), 5: ("topic-1-7", 2, []), 6: ("topic-2-6", 3, []),
        7: ("topic-1-9", 3, ["topic-1-4"]),
        8: ("topic-2-2", 4, ["topic-2-7"]), 9: ("topic-4-9", 3, ["topic-2-7"]),
        10: ("topic-4-6", 3, ["topic-4-8"]), 11: ("topic-6-1", 4, ["topic-6-2"]),
        12: ("topic-2-4", 2, []), 13: ("topic-2-2", 2, ["topic-1-2"]),
        14: ("topic-1-8", 3, []), 15: ("topic-3-3", 4, ["topic-2-7"]),
        16: ("topic-3-2", 4, []), 17: ("topic-4-8", 4, []),
        18: ("topic-2-2", 3, ["topic-4-8"]), 19: ("topic-2-5", 4, []),
        20: ("topic-3-3", 3, []), 21: ("topic-4-8", 4, ["topic-4-10"]),
        23: ("topic-3-4", 5, []),
    },
    "2023-jun-1h2": {
        2: ("topic-1-5", 2, []), 3: ("topic-4-11", 3, []), 4: ("topic-4-9", 3, []),
        5: ("topic-6-3", 2, []), 6: ("topic-1-4", 2, []), 7: ("topic-2-2", 3, ["topic-2-7"]),
        8: ("topic-1-9", 3, []), 9: ("topic-1-6", 3, []), 10: ("topic-5-2", 2, []),
        11: ("topic-4-10", 3, ["topic-4-4"]), 12: ("topic-2-6", 4, ["topic-6-3"]),
        13: ("topic-6-3", 3, []), 14: ("topic-6-1", 4, ["topic-6-2"]),
        15: ("topic-4-2", 4, ["topic-4-1"]), 16: ("topic-2-2", 2, []),
        17: ("topic-2-5", 3, []), 18: ("topic-1-8", 4, ["topic-4-7"]),
        20: ("topic-5-2", 4, ["topic-3-3"]), 21: ("topic-3-4", 5, []),
        22: ("topic-6-1", 3, []),
    },
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_extract(archive: Path) -> Path:
    destination = EXTRACTED / archive.stem
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            if info.is_dir() or info.filename.startswith("__MACOSX/") or not info.filename.lower().endswith(".pdf"):
                continue
            target = (destination / Path(info.filename).name).resolve()
            if not target.is_relative_to(destination.resolve()):
                raise ValueError(f"Unsafe archive path: {info.filename}")
            payload = zf.read(info)
            if target.exists():
                if sha256_bytes(target.read_bytes()) != sha256_bytes(payload):
                    raise ValueError(f"Existing extracted file differs from archive: {target.name}")
            else:
                target.write_bytes(payload)
    return destination


def report_load():
    if REPORT.is_file():
        try:
            report = json.loads(REPORT.read_text(encoding="utf-8"))
            # Version 1 keys omitted the filename variant. Migrate the 1H1-only
            # archive report to a variant-qualified key before resuming.
            for paper in report.get("papers", []):
                if paper.get("key", "").endswith("-paper-1"):
                    paper["key"] = paper["key"][:-len("-paper-1")] + "-1h1"
                    paper["filename_variant"] = "1H1"
            return report
        except json.JSONDecodeError:
            pass
    return {"schema_version": 1, "started_at": datetime.now(timezone.utc).isoformat(),
            "archives": [], "papers": [], "errors": [], "totals": {}}


def report_save(report):
    report["updated_at"] = datetime.now(timezone.utc).isoformat()
    atomic_json(REPORT, report)


def discover():
    archives = sorted(p for p in (ROOT / "data/input").glob("*.zip") if p.is_file())
    groups = defaultdict(dict)
    ignored = []
    for archive in archives:
        with zipfile.ZipFile(archive) as zf:
            for info in zf.infolist():
                filename = Path(info.filename).name
                match = FILENAME.search(filename) or FILENAME_DATE_FIRST.search(filename)
                if not match or info.filename.startswith("__MACOSX/"):
                    continue
                g = match.groupdict()
                # Only enable Paper 2 archives with reviewed topic mappings.
                if not (g["filename_variant"].startswith("1") or g["filename_variant"].upper() in ("2H1", "2H2")):
                    continue
                kind_match = QP_NAME.search(Path(filename).stem)
                kind = "QP" if kind_match else "MS" if MS_NAME.search(Path(filename).stem) else None
                if kind is None:
                    ignored.append({"archive": archive.name, "member": info.filename,
                                    "reason": "Paper filename lacks a QP or MS document marker"})
                    continue
                series_token = g["series"][:3].title()
                series = {"Jan": "January", "Jun": "June", "Nov": "November"}[series_token]
                key = f"{int(g['year'])}-{series_token.lower()}-{g['filename_variant'].lower()}"
                if kind in groups[key]:
                    ignored.append({"archive": archive.name, "member": info.filename,
                                    "reason": "duplicate paper-side file in ZIP set"})
                    continue
                groups[key][kind] = {"archive": archive, "member": info.filename,
                                     "filename": Path(info.filename).name,
                                     "year": int(g["year"]), "series": series,
                                     "filename_variant": g["filename_variant"].upper(),
                                     "qualification": "4MA1"}
    return archives, groups, ignored


def source_for(item, extracted_dir):
    path = extracted_dir / item["filename"]
    return (f"{path.relative_to(ROOT).as_posix()}", path, None)


def identity_summary(source):
    with open_source(source) as doc:
        return document_identity(doc)


def pair_identity(qp, ms, key):
    """Require PDF content to establish paper/tier and matching sitting evidence."""
    qp_id, ms_id = identity_summary(qp), identity_summary(ms)
    with open_source(qp) as doc:
        qp_text = "\n".join(doc[i].get_text() for i in range(min(5, len(doc))))
    if qp_id["variant"] is None and key.split("-")[-1].startswith("1"):
        if re.search(r"Higher\s+Tier|Paper\s+1H\b", qp_text, re.I):
            qp_id["variant"] = "1H"
            qp_id["variant_evidence"] = "Question-paper text identifies Higher Tier / Paper 1H."
        elif re.search(r"Foundation\s+Tier|Paper\s+1F\b", qp_text, re.I):
            qp_id["variant"] = "1F"
            qp_id["variant_evidence"] = "Question-paper text identifies Foundation Tier / Paper 1F."
    if qp_id["qualification"] is None and re.search(r"International\s+GCSE\s+Mathematics", qp_text, re.I):
        qp_id["qualification"] = "4MA1"
        qp_id["qualification_evidence"] = "Question-paper front matter identifies International GCSE Mathematics; archive qualification code is 4MA1."
    problems = []
    if not ms_id["is_mark_scheme"]:
        problems.append("mark scheme document type is not confirmed internally")
    if ms_id["qualification"] != "4MA1":
        problems.append("mark scheme qualification is not confirmed as 4MA1")
    if ms_id["variant"] not in ("1H", "1HR", "1F", "1FR", "2H", "2HR"):
        problems.append("mark scheme paper variant is not confirmed internally")
    if qp_id["qualification"] not in (None, "4MA1"):
        problems.append("question paper qualification conflicts with 4MA1")
    if qp_id["variant"] and qp_id["variant"] != ms_id["variant"]:
        problems.append("question paper and mark scheme variants differ")
    expected_paper = key.split("-")[-1][0]
    if ms_id["variant"] and not ms_id["variant"].startswith(expected_paper):
        problems.append("internal paper number conflicts with archive key")
    qp_date = (qp_id["year"], qp_id["series"])
    ms_date = (ms_id["year"], ms_id["series"])
    shared_logs = sorted(set(qp_id["question_paper_log_numbers"]) & set(ms_id["question_paper_log_numbers"]))
    date_conflict = any(qp_date[i] and ms_date[i] and qp_date[i] != ms_date[i] for i in range(2))
    if date_conflict and not shared_logs:
        problems.append(f"internal sitting dates conflict: question paper {qp_date}, mark scheme {ms_date}")
    key_year, key_series = key.split("-")[:2]
    if not shared_logs and not (qp_date[0] == ms_date[0] == int(key_year) and qp_date[1] == ms_date[1] == {"jan": "January", "jun": "June", "nov": "November"}[key_series]):
        # A reliable publication code inside the MS plus internal QP variant is
        # accepted as corroboration when the QP has no readable date on its cover.
        code_text = "\n".join(e["text"] for e in ms_id["evidence"])
        publication = re.search(r"4MA1[_-]([12][HF]R?)[_-](\d{2})(\d{2})[_-]MS", code_text, re.I)
        expected_month = {"jan": "01", "jun": "06", "nov": "11"}.get(key_series)
        expected_year = key[:4][-2:]
        publication_ok = bool(publication and publication[1].upper() == ms_id["variant"]
                              and publication[2] == expected_year and publication[3] == expected_month)
        if not shared_logs and not publication_ok:
            problems.append("sitting lacks matching internal dates, publication code, or shared paper reference")
    return {"verified": not problems, "problems": problems,
            "method": "PDF-internal qualification, paper variant and sitting evidence; exact filename key is corroborative only.",
            "shared_question_paper_logs": shared_logs, "question_paper": qp_id, "mark_scheme": ms_id}


def existing_jan_hash():
    class_path = ROOT / "data/classifications/2023-jan-1h.json"
    if not class_path.is_file():
        return None
    value = json.loads(class_path.read_text(encoding="utf-8"))
    manifest_path = ROOT / value["source_manifest"]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    return manifest.get("source_sha256")


def find_existing_run(digest):
    for path in (OUTPUT / "papers").glob("*/*/manifest.json"):
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if manifest.get("source_sha256") == digest:
            return manifest
    return None


def process_one(key, pair, report, extracted_dir):
    qp_item, ms_item = pair["QP"], pair["MS"]
    qp_source, ms_source = source_for(qp_item, extracted_dir), source_for(ms_item, extracted_dir)
    qp_hash = source_hash(qp_source)
    paper = next((p for p in report["papers"] if p["key"] == key), None)
    if paper and paper.get("status") in ("complete", "duplicate_existing"):
        return paper
    if paper is None:
        paper = {"key": key, "qualification": "4MA1", "series": qp_item["series"],
                 "year": qp_item["year"], "filename_variant": qp_item["filename_variant"],
                 "question_paper": qp_item["filename"], "mark_scheme": ms_item["filename"],
                 "status": "discovered", "questions_extracted": 0, "questions_classified": 0,
                 "questions_imported": 0, "excluded_records": [], "errors": []}
        report["papers"].append(paper)
    jan_hash = existing_jan_hash()
    if qp_hash == jan_hash:
        paper.update(status="duplicate_existing", extraction_run="data/classifications/2023-jan-1h.json",
                     note="Byte-identical to the existing approved January 2023 Paper 1H; existing records retained.")
        report_save(report)
        return paper
    try:
        if paper.get("extraction_run"):
            manifest = read_run(OUTPUT, paper["extraction_run"])
        else:
            existing = find_existing_run(qp_hash)
            manifest = existing or create_run(qp_source, 300, OUTPUT, open_source, load_page, export_region)
            paper["extraction_run"] = manifest["run"]
            paper["status"] = "questions_extracted"
            paper["questions_extracted"] = len(manifest["questions"])
            report_save(report)
        paper["variant"] = manifest.get("metadata", {}).get("variant")
        identity = pair_identity(qp_source, ms_source, key)
        if not identity["verified"]:
            paper.update(status="pair_identity_uncertain", pair_identity=identity)
            paper["excluded_records"] = [{"question_number": q["number"], "reason": "mark-scheme paper identity not independently verified"}
                                         for q in manifest["questions"]]
            report_save(report)
            return paper
        if manifest.get("mark_scheme", {}).get("source_sha256") != source_hash(ms_source):
            extract_and_pair(ms_source, qp_source, {"run": manifest["run"], "revision": manifest["revision"]},
                              OUTPUT, open_source, load_page, export_region)
            manifest = read_run(OUTPUT, paper["extraction_run"])
        # The existing matcher applies stricter cover-date rules. Replace only
        # its identity decision with the independent two-PDF evidence above.
        manifest["mark_scheme"]["identity_check"] = identity
        scheme_layout = json.loads((run_folder(OUTPUT, manifest["run"]) / manifest["mark_scheme"]["layout_path"]).read_text(encoding="utf-8"))
        refresh(manifest, run_folder(OUTPUT, manifest["run"]), scheme_layout)
        atomic_json(run_folder(OUTPUT, manifest["run"]) / "manifest.json", manifest)
        paper["pair_identity"] = {"verified": True, "method": identity["method"], "shared_logs": identity["shared_question_paper_logs"]}
        paper["variant"] = manifest.get("metadata", {}).get("variant")
        paper["status"] = "extracted_and_paired"
        paper["questions_extracted"] = len(manifest["questions"])
        paper["mark_scheme_entries"] = len(manifest["mark_scheme"]["entries"])
        paper["mark_schemes_extracted"] = manifest["mark_scheme"]["summary"]["with_extracted_mark_schemes"]
        paper["auto_validation"] = validate_paper(manifest)
        for question in manifest["questions"]:
            if question["id"] not in set(paper["auto_validation"]["passed_question_ids"]):
                continue
            question["automatic_validation"] = {"passed": True, "validator": "bulk-4ma1-v1",
                                                 "checked_at": datetime.now(timezone.utc).isoformat()}
            pair = question["mark_scheme"]
            pair["verification_status"] = "approved_auto_validated"
            pair["needs_review"] = False
            pair["approved_question_signature"] = signature(question)
            pair["approved_diagnostics"] = list(pair.get("problems", []))
            pair["automatic_validation"] = {"passed": True, "validator": "bulk-4ma1-v1"}
        atomic_json(run_folder(OUTPUT, manifest["run"]) / "manifest.json", manifest)
        paper["excluded_records"] = paper["auto_validation"]["excluded_records"]
        paper["questions_classified"] = 0
        paper["questions_imported"] = 0
        if paper["auto_validation"]["passed_question_ids"]:
            paper["status"] = "awaiting_classification"
        else:
            paper["status"] = "no_records_passed_validation"
        report_save(report)
        return paper
    except Exception as exc:
        paper["status"] = "error"
        paper["errors"].append(f"{type(exc).__name__}: {exc}")
        report["errors"].append({"paper": key, "error": f"{type(exc).__name__}: {exc}"})
        report_save(report)
        return paper


def validate_paper(manifest):
    meta = manifest.get("metadata", {})
    questions = manifest.get("questions", [])
    expected = meta.get("expected_questions")
    numbers = [q.get("number") for q in questions]
    missing = sorted(set(range(1, (expected or max(numbers or [0])) + 1)) - set(numbers))
    sequence_passed = not missing and numbers == list(range(1, (expected or len(numbers)) + 1))
    pairs = [q.get("mark_scheme") or {} for q in questions]
    entries = {e.get("number"): e for e in (manifest.get("mark_scheme") or {}).get("entries", [])}
    passed, excluded = [], []
    allowed_question_problems = ("multi_page_question:",)
    for q, pair in zip(questions, pairs):
        reasons = []
        if not sequence_passed:
            reasons.append("paper question sequence is incomplete or contains duplicate/out-of-order entries")
        n = q.get("number")
        if n in missing:
            reasons.append("question number is missing from the detected sequence")
        if numbers.count(n) != 1:
            reasons.append("question number is duplicate")
        if q.get("total_marks") is None or pair.get("total_marks") != q.get("total_marks"):
            reasons.append("question and mark-scheme total marks are missing or disagree")
        if pair.get("entry_number") != n or pair.get("verification_status") not in ("proposed", "approved_auto_validated"):
            reasons.append("mark-scheme entry number does not match")
        if pair.get("identity_verified") is not True:
            reasons.append("paper identity is not verified")
        if pair.get("problems"):
            reasons.extend(f"mark-scheme validation: {p}" for p in pair["problems"])
        if q.get("export_error"):
            reasons.append("question export failed")
        if not q.get("segments") or not all(s.get("files", {}).get("svg") for s in q.get("segments", [])):
            reasons.append("question SVG segment is missing")
        if not pair.get("segments") or not all(s.get("files", {}).get("svg") for s in pair.get("segments", [])):
            reasons.append("mark-scheme SVG segment is missing")
        other_problems = [p for p in q.get("problems", []) if not p.startswith(allowed_question_problems)]
        if other_problems:
            reasons.extend(f"question validation: {p}" for p in other_problems)
        # Check files on disk, not only manifest claims.
        folder = ROOT / "data/output" / manifest["run"]
        for kind, segs in (("question", q.get("segments", [])), ("mark scheme", pair.get("segments", []))):
            for seg in segs:
                for ext in ("svg", "pdf", "png"):
                    rel = seg.get("files", {}).get(ext)
                    if not rel or not (folder / rel).is_file() or (folder / rel).stat().st_size == 0:
                        reasons.append(f"{kind} {ext.upper()} asset is missing or empty")
        if reasons:
            excluded.append({"question_number": n, "question_id": q.get("id"), "reasons": sorted(set(reasons))})
        else:
            passed.append(q["id"])
    return {"expected_question_count": expected, "detected_question_count": len(questions),
            "detected_numbers": numbers, "missing_question_numbers": missing,
            "mark_scheme_numbers": sorted(entries), "passed_question_ids": passed,
            "excluded_records": excluded,
            "paper_sequence_passed": sequence_passed}


def run():
    archives, groups, ignored = discover()
    report = report_load()
    report["archives"] = [{"filename": a.name, "bytes": a.stat().st_size} for a in archives]
    report["papers_discovered"] = len(groups)
    report["pairs_identified"] = sum("QP" in pair and "MS" in pair for pair in groups.values())
    report["unpaired_papers"] = [{"key": key, "question_paper": bool(p.get("QP")), "mark_scheme": bool(p.get("MS"))}
                                 for key, p in groups.items() if not ("QP" in p and "MS" in p)]
    report["ignored_archive_items"] = ignored
    report_save(report)
    done = set()
    for archive in archives:
        extracted_dir = safe_extract(archive)
        # Process sittings in chronological order; the source PDFs remain in
        # the extracted archive directory and the ZIP is never modified.
        for key in sorted(groups):
            pair = groups[key]
            if "QP" not in pair or "MS" not in pair:
                continue
            if pair["QP"]["archive"] != archive:
                continue
            process_one(key, pair, report, extracted_dir)
            done.add(key)
    report["totals"] = summarize(report)
    report_save(report)
    return report


def summarize(report):
    papers = report.get("papers", [])
    return {"papers_discovered": report.get("papers_discovered", 0),
            "pairs_identified": report.get("pairs_identified", 0),
            "papers_completed": sum(p.get("status") in ("complete", "duplicate_existing", "no_records_passed_validation", "pair_identity_uncertain") for p in papers),
            "papers_with_imported_questions": sum(p.get("questions_imported", 0) > 0 for p in papers),
            "papers_with_uncertain_identity": sum(p.get("status") == "pair_identity_uncertain" for p in papers),
            "questions_extracted": sum(p.get("questions_extracted", 0) for p in papers),
            "questions_classified": sum(p.get("questions_classified", 0) for p in papers),
            "questions_imported": sum(p.get("questions_imported", 0) for p in papers),
            "excluded_records": sum(len(p.get("excluded_records", [])) for p in papers),
            "missing_mark_schemes": len(report.get("unpaired_papers", [])),
            "errors": len(report.get("errors", []))}


def classify_and_publish(report):
    taxonomy = json.loads((ROOT / "data/taxonomy/4ma1.json").read_text(encoding="utf-8"))
    topic_ids = {t["id"] for area in taxonomy["areas"] for t in area["topics"]}
    CLASSIFICATION_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat()
    for paper in report.get("papers", []):
        key = paper["key"]
        passed = (paper.get("auto_validation") or {}).get("passed_question_ids", [])
        if not passed or paper.get("status") == "duplicate_existing":
            continue
        if paper.get("variant") == "1H" and paper.get("filename_variant") == "1H1":
            classification_key = f"{paper['year']}-{key.split('-')[1]}-paper-1"
            mapping = MANUAL_CLASSIFICATIONS.get(classification_key)
        elif paper.get("variant") == "1HR" and paper.get("filename_variant") == "1H2":
            classification_key = key
            mapping = MANUAL_CLASSIFICATIONS_1HR.get(key)
        elif paper.get("variant") == "2H" and paper.get("filename_variant") == "2H1":
            classification_key = key
            mapping = MANUAL_CLASSIFICATIONS_2H.get(key)
        elif paper.get("variant") == "2HR" and paper.get("filename_variant") == "2H2":
            classification_key = key
            mapping = MANUAL_CLASSIFICATIONS_2HR.get(key)
        else:
            classification_key = key
            mapping = None
        if mapping is None:
            paper.setdefault("errors", []).append("No manual topic classifications were supplied for this paper.")
            paper["status"] = "classification_error"
            continue
        manifest_path = ROOT / "data/output" / paper["extraction_run"] / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        paper["variant"] = manifest.get("metadata", {}).get("variant")
        eligible = {q["number"]: q for q in manifest["questions"] if q["id"] in set(passed)}
        if set(eligible) != set(mapping):
            paper.setdefault("errors", []).append(
                f"Manual classification coverage differs from validated questions: "
                f"missing={sorted(set(eligible)-set(mapping))}, extra={sorted(set(mapping)-set(eligible))}"
            )
            paper["status"] = "classification_error"
            continue
        records = []
        for number, question in sorted(eligible.items()):
            primary, difficulty, secondary = mapping[number]
            if primary not in topic_ids or any(t not in topic_ids for t in secondary):
                raise ValueError(f"{key} Q{number}: classification contains an unknown taxonomy topic ID")
            if len(secondary) != len(set(secondary)) or primary in secondary:
                raise ValueError(f"{key} Q{number}: duplicate or conflicting secondary topic")
            records.append({"question_id": question["id"], "primary_topic_id": primary,
                            "secondary_topic_ids": secondary, "difficulty": difficulty,
                            "review_status": "auto_validated",
                            "automatic_validation": {"passed": True, "validator": "bulk-4ma1-v1",
                                                     "classified_by": "Codex mathematical review",
                                                     "classified_at": now}})
        output = {"schema_version": "1.0.0", "taxonomy": "data/taxonomy/4ma1.json",
                  "source_manifest": f"data/output/{paper['extraction_run']}/manifest.json",
                  "classification_method": "Manual Codex classification of extracted question and matching mark scheme; no AI service.",
                  "series": paper["series"], "year": paper["year"], "paper_code": "4MA1",
                  "variant": manifest["metadata"].get("variant"), "classifications": records}
        atomic_json(CLASSIFICATION_DIR / f"{classification_key}.json", output)
        paper["questions_classified"] = len(records)
        paper["classification_file"] = f"data/classifications/bulk-4ma1/{classification_key}.json"
        paper["status"] = "complete"

    # Keep the January 2023 source manifest and 24 manually approved records
    # first; bulk records are added by the importer as separate data sets.
    from import_approved_questions import run_import
    index, skipped = run_import(ROOT)
    for paper in report.get("papers", []):
        run = paper.get("extraction_run")
        paper["questions_imported"] = sum(q["exam"].get("year") == paper.get("year")
                                         and q["exam"].get("series") == paper.get("series")
                                         and q["exam"].get("variant") == paper.get("variant")
                                         for q in index["questions"])
        stale_count_warning = "Question-bank importer count does not equal auto-validated classifications."
        paper["errors"] = [error for error in paper.get("errors", []) if error != stale_count_warning]
        if paper["status"] == "complete" and paper["questions_classified"] != paper["questions_imported"]:
            paper.setdefault("errors", []).append(stale_count_warning)
            paper["status"] = "import_count_mismatch"
    report["site_import"] = {"question_count": index["questionCount"], "skipped": skipped}
    report["totals"] = summarize(report)
    report_save(report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", action="store_true", help="Print the persistent report without processing.")
    parser.add_argument("--complete", action="store_true",
                        help="Process/resume archive papers, then classify validated questions and publish the index.")
    parser.add_argument("--classify-and-publish", action="store_true",
                        help="Save Codex classifications for validated rows, then import the combined bank.")
    args = parser.parse_args()
    if args.summary:
        result = report_load()
    elif args.complete:
        result = classify_and_publish(run())
    elif args.classify_and_publish:
        result = classify_and_publish(report_load())
    else:
        result = run()
    print(json.dumps(result.get("totals", summarize(result)), indent=2))
    print(f"Detailed report: {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
