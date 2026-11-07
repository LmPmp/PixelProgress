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
