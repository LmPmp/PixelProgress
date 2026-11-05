"""Layout, review operations, incremental exports and real-paper regressions."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

import pymupdf as fitz

from detection import detect, validate
from extract import export_region, load_page, open_source, sources
from papers import create_run, edit_run, read_run


def label(page, text, y, x=42):
    page.insert_text((x,y), text, fontname='hebo', fontsize=12)


def total(page, n, marks, y):
    label(page, f'(Total for Question {n} is {marks} marks)', y, 300)


def fixture(path):
    with fitz.open() as doc:
        p=doc.new_page(width=595,height=842)
        label(p,'4MA1/1HR',100,200)
        label(p,'The total mark for this paper is 12.',150,100)
        p=doc.new_page(width=595,height=842)
        label(p,'Answer ALL THREE questions.',45,180)
        label(p,'1',90);p.insert_text((62,90),'Find the value of x.')
        label(p,'17',120,200)  # Bold mathematical operand, not a question.
        p.insert_text((62,145),'(1) A numbered subpart and 3 + 7 = 10')
        p.draw_circle((180,190),35)
        total(p,1,3,300)
        label(p,'2',380);p.insert_text((62,380),'Use the diagram to answer the question.')
        p.draw_line((80,420),(350,450))
        p=doc.new_page(width=595,height=842)
        p.insert_text((62,80),'(b) Continue working here.')
        total(p,2,4,300)
        label(p,'3',390);p.insert_text((62,390),'This question continues onto the next page.')
        p=doc.new_page(width=595,height=842)
        p.draw_rect(fitz.Rect(80,90,400,280))
        p.insert_text((62,320),'Explain your answer.')
        total(p,3,5,500)
        for i,p in enumerate(doc):
            label(p,str(i+1),810,50)
            p.insert_text((480,825),'Turn over')
        doc.save(path)


class QuestionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.path=self.root/'4MA1_1HR_2023-Jan_QP.pdf';fixture(self.path)
        self.source=(self.path.name,self.path,None)

    def tearDown(self):
        self.temp.cleanup()

    def detected(self):
        with open_source(self.source) as doc:
            return detect(doc,self.path.name,load_page)

    def run_paper(self):
        return create_run(self.source,72,self.root,open_source,load_page,export_region)

    def edit(self,m,action,**args):
        return edit_run(self.source,{'run':m['run'],'revision':m['revision'],'id':m['questions'][0]['id'],'action':action,**args},self.root,open_source,export_region)

    def test_detect_layout_and_continuations(self):
        r=self.detected();validate(r,r['pages'])
        self.assertEqual([q['number'] for q in r['questions']],[1,2,3])
        self.assertEqual([q['original_pages'] for q in r['questions']],[[2],[2,3],[3,4]])
        self.assertEqual([q['total_marks'] for q in r['questions']],[3,4,5])
        self.assertEqual(r['metadata']['variant'],'1HR')
        self.assertEqual(r['metadata']['expected_questions'],3)
        self.assertTrue(r['questions'][1]['needs_review'])
        self.assertFalse(any('header_or_footer' in p for q in r['questions'] for p in q['problems']))

    def test_missing_duplicate_and_missing_total(self):
        r=self.detected();r['questions'][1]['number']=3
        validate(r,r['pages'])
        self.assertEqual(r['validation']['missing_numbers'],[2])
        self.assertIn('duplicate_question_number',r['questions'][1]['problems'])
        with open_source(self.source) as doc:
            p=doc[1]
            for rect in p.search_for('(Total for Question 1 is 3 marks)'):
                p.add_redact_annot(rect)
            p.apply_redactions()
            result=detect(doc,self.path.name,load_page)
            self.assertTrue(result['questions'][0]['detection_problems'])
            self.assertIsNone(result['questions'][0]['total_marks'])

    def test_overlap_empty_clipping_and_exclusion(self):
        r=self.detected();q=r['questions'][0]
        q['segments'][0]['bbox'][3]=400  # Enters Q2's region.
        q['segments'].append({'page':2,'bbox':[20,20,25,25]})
        q['segments'].append({'page':2,'bbox':[40,795,80,835]})
        validate(r,r['pages'])
        self.assertTrue(any(p.startswith('overlap') for p in q['problems']))
        self.assertTrue(any(p.startswith('empty_region') for p in q['problems']))
        self.assertTrue(any(p.startswith('header_or_footer') for p in q['problems']))
        r=self.detected();r['questions'][0]['segments'][0]['bbox'][3]=180
        validate(r,r['pages'])
        self.assertTrue(r['validation']['uncovered_content'])
        self.assertTrue(any('content_crosses' in p for p in r['questions'][0]['problems']))

    def test_export_and_incremental_save_split_merge(self):
        m=self.run_paper();self.assertEqual(m['summary']['successfully_extracted'],3)
        untouched=deepcopy(m['questions'][2]['segments'])
        folder=self.root/m['run']
        for q in m['questions']:
            for s in q['segments']:
                for path in s['files'].values():self.assertTrue((folder/path).is_file())
        q=m['questions'][0];segments=deepcopy(q['segments']);segments[0]['bbox'][0]+=1
        m=self.edit(m,'save',number=1,segments=segments)
        self.assertEqual(m['questions'][2]['segments'],untouched)
        self.assertTrue((folder/'history/revision-0001.json').exists())
        m=self.edit(m,'split',number=4,segment_index=0,y=230)
        self.assertEqual(len(m['questions']),4)
        other=m['questions'][-1]['id']
        m=self.edit(m,'merge',other_id=other)
        self.assertEqual(len(m['questions']),3)
        self.assertEqual(len(m['questions'][0]['segments']),2)
        self.assertEqual(read_run(self.root,m['run'])['revision'],4)

    def test_multi_page_split_add_review_and_stale_edits(self):
        m=self.run_paper();qid=m['questions'][1]['id']
        m=self.edit(m,'split',id=qid,number=4,segment_index=1)
        self.assertEqual(m['questions'][1]['original_pages'],[2])
        self.assertEqual(m['questions'][-1]['original_pages'],[3])
        with self.assertRaisesRegex(ValueError,'another tab'):
            self.edit({**m,'revision':1},'review',reviewed=True)
        m=self.edit(m,'review',reviewed=True)
        self.assertTrue(m['questions'][0]['reviewed'])
        m=self.edit(m,'add',number=5,segments=[{'page':4,'bbox':[40,50,450,530]}])
        self.assertEqual(len(m['questions']),5)
        before=read_run(self.root,m['run'])
        with self.assertRaises(ValueError):
            self.edit(m,'save',number=1,segments=[{'page':99,'bbox':[0,0,10,10]}])
        self.assertEqual(read_run(self.root,m['run']),before)

    def test_changed_source_is_rejected(self):
        m=self.run_paper()
        with self.path.open('ab') as stream:
            stream.write(b'\n% changed source\n')
        with self.assertRaisesRegex(ValueError,'Source PDF has changed'):
            self.edit(m,'review',reviewed=True)
        self.assertEqual(read_run(self.root,m['run'])['revision'],1)

    def test_no_text_is_flagged(self):
        with fitz.open() as doc:
            doc.new_page().draw_rect(fitz.Rect(50,50,200,200))
            r=detect(doc,'scan.pdf',load_page);validate(r,r['pages'])
            self.assertEqual(r['questions'],[])
            self.assertTrue(any('no_questions' in p for p in r['validation']['problems']))


class January2023Tests(unittest.TestCase):
    def test_actual_paper_question_map_and_exports(self):
        source=next((s for s in sources() if '2023-Jan_QP' in s[0] and '1H1' in s[0]),None)
        if not source:self.skipTest('Local January 2023 1H paper not installed')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            m=create_run(source,72,root,open_source,load_page,export_region)
            self.assertEqual([q['number'] for q in m['questions']],list(range(1,25)))
            self.assertEqual(m['metadata']['expected_questions'],24)
            self.assertEqual(sum(q['total_marks'] for q in m['questions']),100)
            self.assertEqual(m['summary']['successfully_extracted'],24)
            expected={8:[10,11],15:[16,17],16:[18,19],20:[22,23],21:[24,25],22:[26,27],23:[28,29],24:[30,31]}
            actual={q['number']:q['original_pages'] for q in m['questions'] if len(q['original_pages'])>1}
            self.assertEqual(actual,expected)
            self.assertEqual(m['summary']['flagged_for_review'],8)
            for q in m['questions']:
                for s in q['segments']:
                    with fitz.open(root/m['run']/s['files']['pdf']) as crop:
                        self.assertNotIn('Turn over',crop[0].get_text(clip=crop[0].rect))
                        self.assertEqual(len(crop),1)
            # Fractions/superscripts above the number baseline must be included.
            self.assertLess(m['questions'][11]['segments'][0]['bbox'][1],62)
            self.assertLess(m['questions'][13]['segments'][0]['bbox'][1],62)


if __name__=='__main__':unittest.main()
