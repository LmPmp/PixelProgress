import json
from pathlib import Path
import tempfile
import unittest
import pymupdf
from source_quality import scan_pdf, sha256, question_review_reason, load_registry, checked_hash

class SourceQualityTests(unittest.TestCase):
    def test_scan_flags_annotations_and_flattened_images_without_auto_approval(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'paper.pdf'
            with pymupdf.open() as doc:
                p=doc.new_page();p.insert_text((50,40),'Answer all questions. Candidate surname')
                p.add_ink_annot([[(50,100),(100,130),(140,80)]])
                # Raster ink embedded directly in the content has no annotation object.
                pix=pymupdf.Pixmap(pymupdf.csRGB,pymupdf.IRect(0,0,30,30),False);pix.clear_with(30)
                p.insert_image(pymupdf.Rect(70,200,170,300),stream=pix.tobytes('png'))
                doc.save(path)
            result=scan_pdf(path)
            self.assertEqual(result['status'],'review-required')
            self.assertTrue({'pdf-annotation','body-raster-image'} <= {f['kind'] for f in result['findings']})

    def test_mark_scheme_is_flagged_even_without_pen_marks(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'ms.pdf'
            with pymupdf.open() as doc:
                p=doc.new_page();p.insert_text((50,40),'Mark Scheme: worked solutions');doc.save(path)
            self.assertIn('possible-answer-document',[f['kind'] for f in scan_pdf(path)['findings']])

    def test_import_gate_requires_exact_source_and_extraction_review(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);source=root/'data/input/qp.pdf';source.parent.mkdir(parents=True);source.write_bytes(b'original source')
            run=root/'data/output/run';run.mkdir(parents=True)
            (run/'q.pdf').write_bytes(b'crop');(run/'q.svg').write_bytes(b'<svg/>')
            q={'id':'q1','segments':[{'files':{'pdf':'q.pdf','svg':'q.svg'}}]};digest=sha256(source)
            self.assertIsNotNone(question_review_reason(root,digest,q,run))
            review={'sources':{digest:{'status':'clean','path':'data/input/qp.pdf'}},'questions':{'q1':{'status':'clean','sourceSha256':digest,'extracted':{str(p.relative_to(root)):sha256(p) for p in [run/'q.pdf',run/'q.svg']}}}}
            registry=root/'data/website/source-quality.json';registry.parent.mkdir(parents=True);registry.write_text(json.dumps(review));load_registry.cache_clear()
            self.assertIsNone(question_review_reason(root,digest,q,run))
            (run/'q.svg').write_bytes(b'<svg>answer</svg>');checked_hash.cache_clear()
            self.assertIn('extraction changed',question_review_reason(root,digest,q,run))
            source.write_bytes(b'replacement source');checked_hash.cache_clear()
            self.assertIn('source PDF is missing or changed',question_review_reason(root,digest,q,run))

if __name__=='__main__':unittest.main()
