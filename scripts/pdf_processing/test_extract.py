"""Regression checks for coordinate mapping and preservation of source content."""
import io
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

import pymupdf as fitz
from PIL import Image, ImageChops, ImageStat

from extract import analyse, export_region, load_page


class ExtractionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.output = Path(self.tmp.name)
        self.doc = fitz.open()
        page = self.doc.new_page(width=400, height=500)
        page.insert_text((50, 80), 'x = 12; angle A = 30', fontsize=14)
        page.draw_line((50, 110), (200, 110), color=(0, 0, 0), dashes='[4 3] 0', width=2)
        page.draw_circle((130, 170), 30, color=(0, 0, 1))
        image = io.BytesIO()
        Image.new('RGB', (20, 20), 'red').save(image, format='PNG')
        page.insert_image(fitz.Rect(220, 70, 260, 110), stream=image.getvalue())

    def tearDown(self):
        self.doc.close()
        self.tmp.cleanup()

    def test_mixed_content_and_output(self):
        folder, report = export_region(self.doc, 1, [40, 40, 280, 240], 300, '<test>', self.output)
        self.assertEqual({p.name for p in folder.iterdir()}, {'crop.pdf', 'crop.png', 'crop.svg', 'comparison.html', 'report.json'})
        a = report['analysis']
        self.assertTrue(a['contains_vector_paths'])
        self.assertTrue(a['contains_raster_images'])
        self.assertTrue(a['contains_text'])
        svg = ET.parse(folder / 'crop.svg')
        ns = {'s': 'http://www.w3.org/2000/svg'}
        self.assertTrue(svg.findall('.//s:path', ns))
        self.assertTrue(svg.findall('.//s:image', ns))
        self.assertFalse(svg.findall('.//s:text', ns))
        self.assertIn('&lt;test&gt;', (folder / 'comparison.html').read_text())
        with fitz.open(folder / 'crop.pdf') as doc:
            self.assertEqual(doc[0].rect, fitz.Rect(0, 0, 240, 200))
            self.assertIn('angle', doc[0].get_text())
        with Image.open(folder / 'crop.png') as png:
            self.assertEqual(png.size, (1000, 834))

    def test_raster_only_and_empty_region(self):
        a = analyse(self.doc[0], fitz.Rect(225, 75, 255, 105))
        self.assertTrue(a['contains_raster_images'])
        self.assertFalse(a['contains_vector_paths'])
        self.assertFalse(a['contains_text'])
        a = analyse(self.doc[0], fitz.Rect(300, 300, 350, 350))
        self.assertFalse(any(a[k] for k in ('contains_raster_images', 'contains_vector_paths', 'contains_text')))

    def test_rotated_and_offset_crop_matches_preview(self):
        for rotation in (0, 90, 180, 270):
            with self.subTest(rotation=rotation), fitz.open(stream=self.doc.tobytes(), filetype='pdf') as doc:
                page = doc[0]
                page.set_cropbox(fitz.Rect(20, 20, 380, 460))
                page.set_rotation(rotation)
                before = page.get_pixmap(alpha=False, annots=False).samples
                page = load_page(doc, 1)
                self.assertEqual(before, page.get_pixmap(alpha=False, annots=False).samples)
                clip = fitz.Rect(10, 10, page.rect.width - 10, page.rect.height - 10)
                expected = page.get_pixmap(clip=clip, dpi=144, alpha=False, annots=False)
                folder, _ = export_region(doc, 1, list(clip), 144, 'rotated', self.output)
                with Image.open(folder / 'crop.png') as actual:
                    reference = Image.frombytes('RGB', (expected.width, expected.height), expected.samples)
                    self.assertEqual(actual.size, reference.size)
                    self.assertLess(max(ImageStat.Stat(ImageChops.difference(actual, reference)).mean), 0.1)

    def test_blank_working_space_can_be_exported(self):
        with fitz.open() as doc:
            doc.new_page(width=200,height=200)
            folder, report = export_region(doc,1,[10,10,190,190],72,'blank',self.output)
            self.assertFalse(report['analysis']['contains_text'])
            self.assertTrue((folder/'crop.svg').exists())
            with Image.open(folder/'crop.png') as png:
                self.assertEqual(png.getextrema(),((255,255),(255,255),(255,255)))

    def test_invalid_regions(self):
        for rect in ([0, 0, 0, 20], [-1, 0, 50, 50], [0, 0, float('nan'), 50], [50, 50, 10, 10]):
            with self.subTest(rect=rect), self.assertRaises(ValueError):
                export_region(self.doc, 1, rect, 300, 'invalid', self.output)
        self.assertEqual(list(self.output.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
