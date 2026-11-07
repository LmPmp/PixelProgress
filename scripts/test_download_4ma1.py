import json
from pathlib import Path
import tempfile
import unittest
import pymupdf
from download_4ma1 import manifest_documents, validate_pdf, DEFAULT

class DownloadTests(unittest.TestCase):
    def test_manifest_pairs_are_explicit_and_unique(self):
        docs = manifest_documents(DEFAULT)
        self.assertEqual(len(docs), 24)
        self.assertEqual(len({d['id'] for d in docs}),24)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'manifest.json'
            rows=json.loads(DEFAULT.read_text())
            rows.reverse()
            path.write_text(json.dumps(rows))
            self.assertEqual({d['id'] for d in manifest_documents(path)}, {d['id'] for d in docs})
            rows.append(rows[0]);path.write_text(json.dumps(rows))
            with self.assertRaises(ValueError):manifest_documents(path)

    def test_pdf_content_validation_rejects_wrong_identity_and_html(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'paper.pdf'
            path.write_text('<html>share page</html>')
            item=dict(year=2024,series='June',variant='1HR',kind='MS')
            with self.assertRaises(ValueError):validate_pdf(path,item)
            doc=pymupdf.open();page=doc.new_page()
            page.insert_text((40,40),'Mark Scheme (Results)\nSummer 2024\n4MA1/1HR\nPaper 1HR')
            doc.save(path);doc.close()
            self.assertEqual(validate_pdf(path,item)['pages'],1)
            for change in [dict(year=2025),dict(variant='1H'),dict(kind='QP'),dict(series='November')]:
                with self.assertRaises(ValueError):validate_pdf(path,dict(item,**change))

if __name__=='__main__':unittest.main()
