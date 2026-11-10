#!/usr/bin/env python3
"""Build compact website SVGs without changing the archival question assets.

For every imported question, this renders each extracted PDF segment to an
analysis bitmap, identifies content bands and answer-only dotted leaders, then
clips and vertically reflows the original vector SVG artwork. The bitmap is
never used as a published asset and the source SVGs are never modified.
Use --ial-p1 for the separate local-only P1 index. P1 display SVGs are exported
from in-memory copies of the original PDFs after text-only answer-line removal;
this preserves vector artwork and any handwriting overlaid on the writing lines.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import numpy as np
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "data/website/question-index.json"
OUTPUT = ROOT / "public/question-bank/compact"
REPORT = ROOT / "data/website/compact-display-report.json"
INK_THRESHOLD = 220
EDGE_IGNORE_PX = 2
REGION_PADDING_POINTS = 2
REGION_GAP_POINTS = 7
COMPRESS_GAPS_OVER_POINTS = 18
ANSWER_LEADER_DOT_MIN = 6


def _answer_leader_rects(page: pymupdf.Page) -> list[pymupdf.Rect]:
    """Locate dot leaders intended for written answers, retaining adjacent labels."""
    leaders: list[pymupdf.Rect] = []
    raw = page.get_text("rawdict", flags=pymupdf.TEXTFLAGS_RAWDICT & ~pymupdf.TEXT_PRESERVE_IMAGES)
    for block in raw.get("blocks", []):
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                chars = span.get("chars", [])
                cursor = 0
                while cursor < len(chars) and chars[cursor].get("c", "").isspace():
                    cursor += 1
                leader_chars = []
                dots = 0
                while cursor < len(chars):
                    char = chars[cursor]
                    value = char.get("c", "")
                    if value in {".", "·", "…", "_"}:
                        leader_chars.append(char)
                        dots += 1
                    elif value.isspace() and leader_chars:
                        leader_chars.append(char)
                    else:
                        break
                    cursor += 1
                if dots < ANSWER_LEADER_DOT_MIN:
                    continue
                rect = pymupdf.Rect()
                for char in leader_chars:
                    rect |= pymupdf.Rect(char["bbox"])
                suffix = "".join(char.get("c", "") for char in chars[cursor:]).strip()
                unit_pattern = r"(?:cm|mm|km|m|cm2|cm3|m2|m3|kg|mg|g|l|ml|°|%|m/s|km/h)[.]?"
                if re.fullmatch(unit_pattern, suffix, re.IGNORECASE):
                    for char in chars[cursor:]:
                        rect |= pymupdf.Rect(char["bbox"])
                # PDF extraction often puts the unit in a separate text span.
                # Remove a nearby unit suffix with its answer leader so no
                # detached "cm" or "%" remains in reading mode.
                for sibling in line.get("spans", []):
                    sibling_chars = sibling.get("chars", [])
                    sibling_text = "".join(c.get("c", "") for c in sibling_chars).strip()
                    if sibling_chars and re.fullmatch(unit_pattern, sibling_text, re.IGNORECASE):
                        unit_rect = pymupdf.Rect(sibling["bbox"])
                        vertical_overlap = min(rect.y1, unit_rect.y1) - max(rect.y0, unit_rect.y0)
                        if 0 <= unit_rect.x0 - rect.x1 <= 14 and vertical_overlap > 0:
                            rect |= unit_rect
                if not rect.is_empty:
                    leaders.append(rect)
    return leaders


def p1_cleanup_rects(page: pymupdf.Page) -> list[pymupdf.Rect]:
    """Mask exam furniture using text and page-frame geometry, never grid density."""
    rects = []
    w, h = page.rect.width, page.rect.height
    for block in page.get_text("dict").get("blocks", []):
        for line in block.get("lines", []):
            text = "".join(span["text"] for span in line["spans"]).strip()
            if re.fullmatch(r"(?:blank|Question \d+ continued|Question \d+ continues on the next page|Answer ALL questions\.\s+Write your answers in the spaces provided\.)", text, re.I):
                rects.append(pymupdf.Rect(line["bbox"]))
    for drawing in page.get_drawings():
        for item in drawing["items"]:
            if item[0] != "l":
                continue
            a, b = item[1:]
            # The examiner's gutter is outside the question body, bounded by
            # a near-full-height rule. A coordinate grid is never treated as it.
            if abs(a.x - b.x) < .1 and .9 * w < a.x < w and abs(a.y - b.y) > .7 * h:
                rects.append(pymupdf.Rect(a.x - 1.5, 0, w, h))
            if abs(a.y - b.y) < .1 and abs(a.x - b.x) > .8 * w and (a.y < 4 or a.y > h - 8):
                rects.append(pymupdf.Rect(0, a.y - 2, w, a.y + 2))
    return rects


def content_regions(page: pymupdf.Page, *, ial_p1: bool = False) -> tuple[list[pymupdf.Rect], list[pymupdf.Rect]]:
    """Detect printed-content runs and large internal gaps from rendered pixels."""
    if ial_p1:
        # Delete only the answer-line text in this in-memory PDF. Rectangle
        # whiteouts would erase overlaid handwriting, diagrams or scanned ink.
        for rect in _answer_leader_rects(page):
            page.add_redact_annot(rect, fill=False)
        if page.first_annot:
            page.apply_redactions(images=0, graphics=0, text=0)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(1, 1), alpha=False, annots=False)
    channels = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    grey = np.min(channels[:, :, :3], axis=2)
    mask = grey < INK_THRESHOLD
    leaders = _answer_leader_rects(page)
    if ial_p1:
        leaders += p1_cleanup_rects(page)
    sx, sy = pix.width / page.rect.width, pix.height / page.rect.height
    for rect in leaders:
        # Remove only the printed leader glyphs from the analysis mask. Adjacent
        # suffixes such as "cm" are outside this rectangle and remain visible.
        x0 = max(0, int(math.floor(rect.x0 * sx - 1)))
        x1 = min(pix.width, int(math.ceil(rect.x1 * sx + 1)))
        y0 = max(0, int(math.floor(rect.y0 * sy - 1)))
        y1 = min(pix.height, int(math.ceil(rect.y1 * sy + 1)))
        if x1 > x0 and y1 > y0:
            mask[y0:y1, x0:x1] = False

    # Ignore the crop renderer's faint outer shadow. The surrounding SVG clip
    # still gets a small safety margin around detected artwork.
    edge = min(4 if ial_p1 else EDGE_IGNORE_PX, max(0, min(pix.width, pix.height) // 8))
    mask[:edge, :] = False
    mask[-edge:, :] = False
    mask[:, :edge] = False
    mask[:, -edge:] = False
    # Keep the full vertical extent of mathematical vector artwork, including
    # empty grids, tables and separated parts of a diagram.
    protected = []
    if ial_p1:
        for drawing in page.get_drawings():
            rect = drawing["rect"] & page.rect
            if rect.is_empty or rect.width > page.rect.width * .95 or rect.height > page.rect.height * .95:
                continue
            if any(removed.contains(rect) for removed in leaders):
                continue
            if rect.height > 18:
                protected.append(rect)
    row_counts = mask.sum(axis=1)
    for rect in protected:
        row_counts[max(edge, int(rect.y0 * sy)):min(pix.height - edge, math.ceil(rect.y1 * sy))] = 1
    active = np.flatnonzero(row_counts > 0)
    if not len(active):
        return [], leaders

    runs: list[list[int]] = []
    start = previous = int(active[0])
    for row in active[1:]:
        row = int(row)
        if row > previous + 1:
            runs.append([start, previous + 1])
            start = row
        previous = row
    runs.append([start, previous + 1])

    scale_y = page.rect.height / pix.height
    regions: list[pymupdf.Rect] = []
    start, end = runs[0]
    for next_start, next_end in runs[1:]:
        gap_points = (next_start - end) * scale_y
        if gap_points <= COMPRESS_GAPS_OVER_POINTS:
            end = next_end
            continue
        regions.append(pymupdf.Rect(
            page.rect.x0,
            max(page.rect.y0, start * scale_y - REGION_PADDING_POINTS),
            page.rect.x1,
            min(page.rect.y1, end * scale_y + REGION_PADDING_POINTS),
        ))
        start, end = next_start, next_end
    regions.append(pymupdf.Rect(
        page.rect.x0,
        max(page.rect.y0, start * scale_y - REGION_PADDING_POINTS),
        page.rect.x1,
        min(page.rect.y1, end * scale_y + REGION_PADDING_POINTS),
    ))
    if ial_p1:
        columns = np.flatnonzero(mask.any(axis=0))
        if len(columns):
            x0 = max(0, columns[0] / sx - REGION_PADDING_POINTS)
            x1 = min(page.rect.width, (columns[-1] + 1) / sx + REGION_PADDING_POINTS)
            regions = [pymupdf.Rect(x0, r.y0, x1, r.y1) for r in regions]
    return regions, leaders


def svg_asset_dimensions(path: Path) -> tuple[int, int]:
    root = ET.parse(path).getroot()
    viewbox = root.attrib.get("viewBox", "").split()
    if len(viewbox) == 4:
        width, height = float(viewbox[2]), float(viewbox[3])
    else:
        def number(name: str) -> float:
            match = re.match(r"^[0-9.]+", root.attrib[name])
            if not match:
                raise ValueError(f"SVG {path} has no usable {name}")
            return float(match.group())
        width, height = number("width"), number("height")
    if not math.isfinite(width + height) or min(width, height) <= 0:
        raise ValueError(f"Invalid SVG dimensions: {path}")
    return max(1, round(width)), max(1, round(height))


def build_compact_svg(run_dir: Path, question: dict, output: Path) -> tuple[int, int, float, int, int, float]:
    segments = question.get("segments") or []
    if not segments:
        raise ValueError("question has no extracted segments")
    ial_p1 = question.get("id", "").startswith("wma11-")
    sources = []
    cleaned_svgs = {}
    original_height = 0.0
    width = 0.0
    for segment in segments:
        files = segment.get("files", {})
        pdf_relative, svg_relative = files.get("pdf"), files.get("svg")
        if not pdf_relative or not svg_relative:
            raise ValueError("segment is missing its extracted PDF or SVG")
        pdf_path, svg_path = (run_dir / pdf_relative).resolve(), (run_dir / svg_relative).resolve()
        if any(not p.is_relative_to(run_dir.resolve()) or not p.is_file() for p in (pdf_path, svg_path)):
            raise ValueError(f"missing or unsafe extracted source: {pdf_relative} / {svg_relative}")
        with pymupdf.open(pdf_path) as document:
            if len(document) != 1:
                raise ValueError(f"expected one-page segment PDF: {pdf_relative}")
            page = document[0]
            regions, leaders = content_regions(page, ial_p1=ial_p1)
            if not regions and not ial_p1:
                raise ValueError(f"no visible content detected in {pdf_relative}")
            page_width, page_height = page.rect.width, page.rect.height
            if ial_p1:
                cleaned_svgs[svg_path] = ET.fromstring(page.get_svg_image(text_as_path=True))
        svg_root = ET.parse(svg_path).getroot()
        viewbox = [float(n) for n in svg_root.attrib.get("viewBox", "").split()]
        if len(viewbox) != 4:
            raise ValueError(f"extracted SVG has no usable viewBox: {svg_relative}")
        svg_width, svg_height = viewbox[2], viewbox[3]
        # PDFs and their SVG exports share the same point coordinate system;
        # reject mismatches rather than risk scaling or clipping notation.
        if abs(svg_width - page_width) > 1 or abs(svg_height - page_height) > 1:
            raise ValueError(f"PDF/SVG dimensions disagree for {pdf_relative}")
        scale_x, scale_y = svg_width / page_width, svg_height / page_height
        regions = [pymupdf.Rect(r.x0 * scale_x, r.y0 * scale_y, r.x1 * scale_x, r.y1 * scale_y)
                   for r in regions]
        leaders = [pymupdf.Rect(r.x0 * scale_x, r.y0 * scale_y, r.x1 * scale_x, r.y1 * scale_y)
                   for r in leaders]
        sources.append((svg_path, svg_width, svg_height, regions, leaders))
        width = max(width, svg_width)
        original_height += svg_height

    if ial_p1:
        all_regions = [r for _, _, _, regions, _ in sources for r in regions]
        if not all_regions:
            raise ValueError("no question content remains after P1 cleanup")
        left, right = min(r.x0 for r in all_regions), max(r.x1 for r in all_regions)
        width = right - left
        for _, _, _, regions, _ in sources:
            for region in regions:
                region.x0, region.x1 = left, right

    band_count = sum(len(regions) for _, _, _, regions, _ in sources)
    compact_height = sum(r.height for _, _, _, regions, _ in sources for r in regions)
    compact_height += REGION_GAP_POINTS * max(0, band_count - 1)
    leader_count = sum(len(leaders) for _, _, _, _, leaders in sources)

    namespace = "http://www.w3.org/2000/svg"
    ET.register_namespace("", namespace)
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    root = ET.Element(f"{{{namespace}}}svg", {
        "version": "1.1", "width": f"{width:.3f}", "height": f"{compact_height:.3f}",
        "viewBox": f"0 0 {width:.3f} {compact_height:.3f}",
    })
    y = 0.0
    for segment_index, (source_path, source_width, _source_height, regions, leaders) in enumerate(sources, start=1):
        source_root = cleaned_svgs[source_path] if ial_p1 else ET.parse(source_path).getroot()
        for region_index, region in enumerate(regions, start=1):
            if ial_p1:
                child = ET.SubElement(root, f"{{{namespace}}}g", {
                    "transform": f"translate({-region.x0:.3f} {y - region.y0:.3f})",
                })
            else:
                child = ET.SubElement(root, f"{{{namespace}}}svg", {
                    "x": "0", "y": f"{y:.3f}", "width": f"{width:.3f}",
                    "height": f"{region.height:.3f}",
                    "viewBox": f"{region.x0:.3f} {region.y0:.3f} {width:.3f} {region.height:.3f}",
                    "preserveAspectRatio": "none",
                })
            cloned_root = copy.deepcopy(source_root)
            identifiers = {element.attrib["id"] for element in cloned_root.iter() if "id" in element.attrib}
            prefix = f"s{segment_index}b{region_index}_"
            for element in cloned_root.iter():
                if "id" in element.attrib:
                    element.attrib["id"] = prefix + element.attrib["id"]
                for name, value in list(element.attrib.items()):
                    value = re.sub(r"url\(#([^)]+)\)", lambda match: f"url(#{prefix}{match.group(1)})", value)
                    if value.startswith("#") and value[1:] in identifiers:
                        value = "#" + prefix + value[1:]
                    element.attrib[name] = value
                if element.text:
                    element.text = re.sub(r"url\(#([^)]+)\)", lambda match: f"url(#{prefix}{match.group(1)})", element.text)
            # Explicit clipping is needed: original exports can contain artwork
            # outside their viewBox, and nested SVG viewport clipping varies by renderer.
            clip_id = prefix + "content_clip"
            defs = ET.SubElement(child, f"{{{namespace}}}defs")
            clip = ET.SubElement(defs, f"{{{namespace}}}clipPath", {"id": clip_id})
            ET.SubElement(clip, f"{{{namespace}}}rect", {
                "x": f"{region.x0:.3f}", "y": f"{region.y0:.3f}",
                "width": f"{width:.3f}", "height": f"{region.height:.3f}",
            })
            artwork = ET.SubElement(child, f"{{{namespace}}}g", {"clip-path": f"url(#{clip_id})"})
            for node in list(cloned_root):
                artwork.append(node)
            # White out only detected answer-leader glyphs that intersect this
            # band. The source SVG remains untouched and mathematical artwork
            # outside each precise glyph box stays vector-faithful.
            for rect in leaders:
                if rect.y0 <= region.y1 and rect.y1 >= region.y0:
                    x0 = max(0.0, rect.x0 - 0.35)
                    x1 = min(source_width, rect.x1 + 0.35)
                    y0 = max(region.y0, rect.y0 - 0.35)
                    y1 = min(region.y1, rect.y1 + 0.35)
                    ET.SubElement(child, f"{{{namespace}}}rect", {
                        "x": f"{x0:.3f}", "y": f"{y0:.3f}",
                        "width": f"{max(0.1, x1 - x0):.3f}",
                        "height": f"{max(0.1, y1 - y0):.3f}",
                        "fill": "#ffffff",
                    })
            y += region.height + REGION_GAP_POINTS
    output.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(output, encoding="utf-8", xml_declaration=True)
    out_width, out_height = svg_asset_dimensions(output)
    return (out_width, out_height, compact_height / original_height, leader_count, band_count,
            max(0.0, original_height - compact_height))


def load_manifests(index: dict) -> dict[str, tuple[Path, dict]]:
    result: dict[str, tuple[Path, dict]] = {}
    for source in index.get("sources", []):
        relative = source.get("extractionRun")
        if not relative:
            continue
        run_dir = (ROOT / "data/output" / relative).resolve()
        manifest_path = run_dir / "manifest.json"
        if not run_dir.is_relative_to((ROOT / "data/output").resolve()) or not manifest_path.is_file():
            continue
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for question in manifest.get("questions", []):
            qid = question.get("id")
            if qid:
                result[qid] = (run_dir, question)
    return result


def compact_p1() -> int:
    """Rebuild only local P1 display assets from existing extraction checkpoints."""
    base = ROOT / "data/output/ial-p1"
    index_path = base / "question-index.json"
    index = json.loads(index_path.read_text())
    sources = {}
    for path in sorted((base / "papers").glob("*/manifest.json")):
        for question in json.loads(path.read_text())["questions"]:
            if question["id"] in sources:
                raise ValueError("duplicate P1 source ID")
            sources[question["id"]] = question
    compacted, retained = [], []
    for record in index["questions"]:
        qid = record["id"]
        if not re.fullmatch(r"wma11-[a-z0-9-]+", qid):
            raise ValueError("unexpected P1 question ID")
        target = base / "assets" / qid / "compact.svg"
        try:
            width, height, ratio, removed, bands, whitespace = build_compact_svg(base, sources[qid], target)
            record["compactQuestionSvgs"] = [{"src": f"/local-p1-assets/{qid}/compact.svg", "width": width, "height": height}]
            compacted.append({"id": qid, "width": width, "height": height, "height_ratio": round(ratio, 4), "content_bands": bands, "removed_regions": removed})
        except Exception as exc:
            record.pop("compactQuestionSvgs", None)
            retained.append({"id": qid, "reason": str(exc)})
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n")
    report = {"questions_compacted": len(compacted), "questions_retained_original": len(retained), "compacted": compacted, "retained": retained}
    (base / "compact-display-report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("questions_compacted", "questions_retained_original")}))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ial-p1", action="store_true", help="Rebuild only the local P1 bank; never writes public assets")
    parser.add_argument("--index", type=Path, default=INDEX)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--report", type=Path, default=REPORT)
    args = parser.parse_args()
    if args.ial_p1:
        return compact_p1()
    index = json.loads(args.index.read_text(encoding="utf-8"))
    question_ids = [record.get("id") for record in index.get("questions", [])]
    if not all(question_ids) or len(question_ids) != len(set(question_ids)):
        raise ValueError("Question index contains missing or duplicate question IDs.")
    sources = load_manifests(index)
    compacted, retained = [], []
    for record in index.get("questions", []):
        qid = record["id"]
        source = sources.get(qid)
        if source is None:
            record.pop("compactQuestionSvgs", None)
            retained.append({"id": qid, "reason": "extraction manifest unavailable"})
            continue
        run_dir, question = source
        safe_id = re.sub(r"[^A-Za-z0-9_-]", "-", qid)
        target = args.output / safe_id / "question.svg"
        try:
            width, height, ratio, removed_leaders, bands, whitespace_removed = build_compact_svg(run_dir, question, target)
            record["compactQuestionSvgs"] = [{
                "src": "/" + target.relative_to(ROOT / "public").as_posix(),
                "width": width,
                "height": height,
            }]
            compacted.append({
                "id": qid,
                "segments": len(question.get("segments", [])),
                "content_bands": bands,
                "answer_leaders_removed": removed_leaders,
                "vertical_whitespace_removed_points": round(whitespace_removed, 1),
                "height_ratio": round(ratio, 4),
            })
        except Exception as exc:
            record.pop("compactQuestionSvgs", None)
            retained.append({"id": qid, "reason": str(exc)})

    index["questionCount"] = len(index.get("questions", []))
    args.index.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report = {
        "schemaVersion": 1,
        "question_count": len(index.get("questions", [])),
        "unique_question_ids": len(question_ids),
        "method": "visible-pixel content bands at 72 dpi; answer-only dot leaders masked; original SVG viewBoxes stacked in reading order",
        "threshold": INK_THRESHOLD,
        "questions_compacted": len(compacted),
        "questions_retained_original": len(retained),
        "vertical_whitespace_removed_points": round(sum(item["vertical_whitespace_removed_points"] for item in compacted), 1),
        "vertical_whitespace_removed_css_px": round(sum(item["vertical_whitespace_removed_points"] for item in compacted) * 96 / 72, 1),
        "answer_leaders_removed": sum(item["answer_leaders_removed"] for item in compacted),
        "compacted": compacted,
        "retained": retained,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("questions_compacted", "questions_retained_original")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
