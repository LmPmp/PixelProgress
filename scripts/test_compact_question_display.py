"""Regression coverage for the vector-preserving display compactor."""
from __future__ import annotations

import hashlib
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

import pymupdf

from compact_question_display import _answer_leader_rects, build_compact_svg, content_regions


class CompactQuestionDisplayTests(unittest.TestCase):
    def test_empty_coordinate_grid_is_preserved_as_content(self):
        with pymupdf.open() as doc:
            page = doc.new_page(width=400, height=500)
            for x in range(100, 301, 20):
                page.draw_line((x, 150), (x, 350), width=0.5)
            for y in range(150, 351, 20):
                page.draw_line((100, y), (300, y), width=0.5)
            regions, leaders = content_regions(page)
        self.assertEqual(leaders, [])
        self.assertTrue(any(region.y0 < 160 and region.y1 > 340 for region in regions))

    def test_answer_leader_removal_includes_its_separate_unit_span(self):
        with pymupdf.open() as doc:
            page = doc.new_page(width=400, height=500)
            page.insert_text((24, 100), "......................", fontsize=12)
            page.insert_text((105, 100), "cm", fontsize=12)
            rect = _answer_leader_rects(page)[0]
            unit = page.get_text("dict")["blocks"][0]["lines"][0]["spans"][1]["bbox"]
        self.assertGreater(rect.x1, unit[2] - 1)

    def test_p1_removes_gutter_and_lines_without_losing_question_or_grid(self):
        with pymupdf.open() as doc:
            page = doc.new_page(width=520, height=740)
            page.insert_text((18, 40), "1. Find the shaded area.")
            page.draw_line((487, -20), (487, 760))
            # Out-of-page frame geometry must not mask the whole bitmap via
            # Python's negative slice indices.
            page.draw_line((-1, -20), (521, -20))
            for y in range(300, 700, 20):
                page.insert_text((18, y), "_" * 75, fontsize=12)
            for x in range(80, 281, 20):
                page.draw_line((x, 80), (x, 240))
            for y in range(80, 241, 20):
                page.draw_line((80, y), (280, y))
            regions, _ = content_regions(page, ial_p1=True)
            self.assertLess(regions[0].y0, 40)
            self.assertTrue(any(r.y0 <= 80 and r.y1 >= 240 for r in regions))
            self.assertLess(regions[-1].y1, 260)
            self.assertLess(max(r.x1 for r in regions), 487)

    def test_p1_answer_line_removal_preserves_overlaid_mathematics(self):
        with pymupdf.open() as doc:
            page = doc.new_page(width=520, height=740)
            page.insert_text((18, 40), "1. Find x.")
            page.insert_text((18, 200), "_" * 75, fontsize=12)
            # Vector ink lies inside the leader's text bbox, where a whiteout
            # used to destroy it. Text-only removal must preserve every path.
            page.draw_line((70, 190), (90, 205), width=2)
            page.draw_line((70, 205), (90, 190), width=2)
            before = page.get_drawings()
            regions, _ = content_regions(page, ial_p1=True)
            self.assertNotIn("_____", page.get_text())
            self.assertIn("1. Find x.", page.get_text())
            self.assertEqual([{k: v for k, v in d.items() if k != "seqno"} for d in page.get_drawings()],
                             [{k: v for k, v in d.items() if k != "seqno"} for d in before])
            self.assertTrue(any(r.y0 < 190 and r.y1 > 205 for r in regions))

    def test_p1_blank_continuation_can_be_skipped(self):
        with pymupdf.open() as doc:
            page = doc.new_page(width=520, height=740)
            page.insert_text((18, 30), "Question 1 continued")
            page.draw_line((487, -20), (487, 760))
            for y in range(60, 720, 20):
                page.insert_text((18, y), "_" * 75, fontsize=12)
            regions, _ = content_regions(page, ial_p1=True)
            self.assertEqual(regions, [])

    def make_segment(self, path: Path, top: str, bottom: str) -> None:
        with pymupdf.open() as doc:
            page = doc.new_page(width=400, height=500)
            page.insert_text((24, 45), top, fontsize=14)
            page.draw_rect(pymupdf.Rect(24, 360, 150, 390), width=1)
            page.insert_text((30, 380), bottom, fontsize=12)
            page.insert_text((24, 460), "......................unit", fontsize=12)
            doc.save(path)
            path.with_suffix(".svg").write_text(page.get_svg_image(text_as_path=True), encoding="utf-8")

    def test_content_detection_retains_late_diagram_and_answer_area(self):
        with pymupdf.open() as doc:
            page = doc.new_page(width=400, height=500)
            page.insert_text((24, 45), "Question wording", fontsize=14)
            page.draw_rect(pymupdf.Rect(24, 360, 150, 390), width=1)
            page.insert_text((30, 380), "answer", fontsize=12)
            page.insert_text((24, 460), "......................unit", fontsize=12)
            regions, leaders = content_regions(page)
        self.assertGreaterEqual(len(regions), 2)
        self.assertEqual(len(leaders), 1)
        self.assertLess(regions[0].y0, 50)
        self.assertGreater(regions[-1].y1, 450)

    def test_multipage_segments_are_vector_stacked_and_sources_untouched(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            run = root / "run"
            (run / "segments").mkdir(parents=True)
            files = [run / "segments" / "one.pdf", run / "segments" / "two.pdf"]
            self.make_segment(files[0], "Question", "diagram")
            self.make_segment(files[1], "Continuation", "answer")
            hashes = [hashlib.sha256(path.read_bytes()).hexdigest() for path in files]
            question = {"segments": [
                {"files": {"pdf": "segments/one.pdf", "svg": "segments/one.svg"}},
                {"files": {"pdf": "segments/two.pdf", "svg": "segments/two.svg"}},
            ]}
            output = root / "compact.svg"
            width, height, ratio, leader_count, bands, whitespace_removed = build_compact_svg(run, question, output)
            self.assertTrue(output.is_file())
            self.assertGreater(width, 0)
            self.assertLess(height, 1000)
            self.assertLess(ratio, 0.9)
            self.assertEqual(leader_count, 2)
            self.assertGreater(bands, 2)
            self.assertGreater(whitespace_removed, 0)
            self.assertIn("<svg", output.read_text(encoding="utf-8")[:500])
            self.assertEqual(hashes, [hashlib.sha256(path.read_bytes()).hexdigest() for path in files])
            root_svg = ET.parse(output).getroot()
            segments = list(root_svg)
            self.assertGreaterEqual(len(segments), 2)
            self.assertGreater(len(segments[0]), 1)  # each source retains its defs and vector artwork
            self.assertGreater(len(segments[1]), 1)
            self.assertTrue(all(float(right.attrib["y"]) > float(left.attrib["y"])
                                for left, right in zip(segments, segments[1:])))
            self.assertGreater(sum(1 for element in root_svg.iter() if element.tag.endswith("}rect") and element.attrib.get("fill") == "#ffffff"), 1)


if __name__ == "__main__":
    unittest.main()
