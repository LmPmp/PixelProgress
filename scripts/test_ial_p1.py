"""P1 regressions with synthetic documents, without copyrighted fixtures."""
import tempfile
from pathlib import Path
import unittest
import pymupdf
from download_ial_p1 import discover, identity
from ial_p1_extraction import question_regions, mark_regions
from import_ial_p1 import validate_classification


class P1Tests(unittest.TestCase):
    def test_archive_links_only_and_variants(self):
        html = ''.join(f'<a href="https://pmt.physicsandmathstutor.com/download/Maths/A-level/Papers/Edexcel-IAL/Pure/P1/{kind}/January%202025%20R%20{kind}.pdf">paper</a>' for kind in ['QP','MS','QP'])
        html += '<a href="/Edexcel-IAL/Pure/P2/QP/June%202025%20QP.pdf">other unit</a>'
        rows = discover(html)['papers']
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]['year'],rows[0]['session'],rows[0]['archive_variant']), (2025,'January','R'))
        self.assertIsNotNone(rows[0]['mark_scheme_url'])
        self.assertIsNone(discover(html.split('</a>')[0])['papers'][0]['mark_scheme_url'])

    def test_identity_rejects_html_wrong_unit_and_wrong_document_type(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'file.pdf'
            path.write_text('<html>Download</html>')
            with self.assertRaisesRegex(ValueError, 'Not a PDF'): identity(path,'QP')
            for code in ['WMA12','WMA11']:
                with pymupdf.open() as doc:
                    page = doc.new_page()
                    page.insert_text((50,50), f'Pure Mathematics P1\n{code}/01R\nJanuary 2025\nAnswer all questions')
                    doc.save(path)
                if code == 'WMA12':
                    with self.assertRaisesRegex(ValueError, 'qualification'): identity(path,'QP')
                else:
                    result = identity(path,'QP')
                    self.assertEqual((result['year'],result['session'],result['variant']), (2025,'January','01R'))
                    with self.assertRaisesRegex(ValueError, 'Wrong document type'): identity(path,'MS')

    def test_question_number_period_and_missing_totals_fail_closed(self):
        with pymupdf.open() as doc:
            cover = doc.new_page(); cover.insert_text((60,80),'There are 1 questions')
            page = doc.new_page()
            page.insert_text((60,90),'1.',fontname='hebo')
            page.insert_text((90,90),'Synthetic equation')
            page.insert_text((100,160),'(Total for Question 1 is 75 marks)')
            questions,_ = question_regions(doc)
            self.assertEqual([(q['number'],q['total_marks']) for q in questions],[(1,75)])
        with pymupdf.open() as doc:
            page=doc.new_page();page.insert_text((60,90),'1.',fontname='hebo')
            with self.assertRaisesRegex(ValueError,'missing/ambiguous total'): question_regions(doc)

    def test_mark_notes_continuations_and_numbers(self):
        with pymupdf.open() as doc:
            page=doc.new_page()
            page.insert_text((40,60),'Question')
            page.insert_text((40,90),'1 (a)')
            page.insert_text((100,120),'Synthetic solution\n(75 marks)')
            page=doc.new_page();page.insert_text((40,60),'Notes\nAlternative solution')
            rows=mark_regions(doc,1)
            self.assertEqual(rows[0]['totals'],[75])
            self.assertEqual(len(rows[0]['segments']),2)
            self.assertIn('Alternative solution',rows[0]['text'])
            with self.assertRaisesRegex(ValueError,'MS sequence'): mark_regions(doc,2)

    def test_classification_rejects_igcse_and_bad_difficulty(self):
        valid={'primaryTopicId':'p1-indices','secondaryTopicIds':[],'difficulty':2}
        validate_classification(valid,{'p1-indices'})
        for bad in [{**valid,'primaryTopicId':'igcse-number'}, {**valid,'secondaryTopicIds':['p1-indices']}, {**valid,'difficulty':True}, {**valid,'difficulty':6}]:
            with self.assertRaises(ValueError): validate_classification(bad,{'p1-indices'})

if __name__ == '__main__': unittest.main()
