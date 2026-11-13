import unittest
import pymupdf
from prepare_paper_assets import clean_scheme, clean_question, classify

class PaperAssetTests(unittest.TestCase):
    def test_scheme_removes_table_anchor_but_not_matching_mathematical_numbers(self):
        doc=pymupdf.open(); page=doc.new_page()
        page.insert_text((50,30),'Question',fontsize=12)
        page.insert_text((50,44),'Number',fontsize=12)
        page.insert_text((60,68),'4 (a)',fontsize=12)
        page.insert_text((65,320),'4',fontsize=12)
        page.insert_text((65,350),'4 (b)',fontsize=12)
        before=page.get_text()
        removed=clean_scheme(page,4)
        self.assertEqual(len(removed),1)
        after=page.get_text()
        self.assertIn('(a)',after)
        self.assertIn('4 (b)',after)
        self.assertEqual(before.count('4')-after.count('4'),1)
        doc.close()

    def test_no_header_means_no_guessing_at_formula_numbers(self):
        doc=pymupdf.open();page=doc.new_page()
        page.insert_text((60,60),'4',fontsize=12)
        self.assertEqual(clean_scheme(page,4),[])
        self.assertIn('4',page.get_text());doc.close()

    def test_question_number_removal_preserves_parts_and_equations(self):
        doc=pymupdf.open();page=doc.new_page()
        page.insert_text((25,55),'7. ',fontname='hebo',fontsize=12)
        page.insert_text((60,55),'(a) Find x when 7x = 14.',fontsize=12)
        page.insert_text((60,90),'(b) Hence find 7x + 1.',fontsize=12)
        removed=clean_question(page,7)
        self.assertEqual(len(removed),1)
        self.assertNotIn('7.',page.get_text())
        self.assertIn('(a) Find x when 7x = 14.',page.get_text())
        self.assertIn('(b) Hence find 7x + 1.',page.get_text());doc.close()

    def test_complexity_ignores_marks_and_original_position(self):
        q={'text':'(a) Find x. (b) Hence show that the minimum area is A.'}
        meta={'secondaryTopicIds':['p1-quadratics'],'marks':3,'paperPosition':1}
        self.assertEqual(classify(q,meta),classify(q,{**meta,'marks':15,'paperPosition':12}))
        self.assertEqual(classify({'text':'Simplify the following expression.'},{'secondaryTopicIds':[]})['tier'],'easy')
        self.assertEqual(classify(q,meta)['tier'],'hard')

if __name__=='__main__':unittest.main()
