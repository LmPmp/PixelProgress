"""Table detection, identity matching, alternatives, continuation and pair history."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

import pymupdf as fitz

from extract import open_source, load_page, export_region, sources
from mark_detection import detect_mark_scheme, inspect_entry, document_identity, compare_identity
from mark_schemes import extract_and_pair, edit_pair
from papers import create_run, edit_run, read_run
from test_questions import fixture


def table(page, ys, rows):
    xs=[50,95,150,470,540,790]
    for x in xs:page.draw_line((x,ys[0]),(x,ys[-1]),width=.5)
    for y in ys:page.draw_line((xs[0],y),(xs[-1],y),width=.5)
    for y,values in zip(ys,rows):
        for x,text in values:
            page.insert_text((x,y+16),text,fontsize=11)


def ms_fixture(path,variant='1HR',year=2023):
    with fitz.open() as doc:
        p=doc.new_page();p.insert_text((50,100),'Mark Scheme (Results)')
        p.insert_text((50,140),f'January {year}\nMathematics A (4MA1) Paper {variant}\nQuestion Paper Log Number P12345RA')
        p=doc.new_page();p.insert_text((50,100),'General Marking Guidance\n1 This is not a question entry.')
        p=doc.new_page(width=842,height=595)
        table(p,[75,100,170,195,260,285],[
            [(65,'Q'),(200,'Working'),(480,'Mark'),(560,'Notes')],
            [(65,'1'),(160,'Find x = 10'),(480,'3'),(550,'M1 A1 A1')],
            [(650,'Total 3 marks')],
            [(65,'1'),(100,'ALT'),(160,'Alternative solution'),(550,'M1 M1 A1 A1')],
            [(650,'Total 3 marks')]])
        table(p,[320,390,450],[[(65,'2'),(100,'(a)'),(160,'Start working'),(550,'M1')],[(160,'Continue onto next page'),(550,'A1')]])
        p=doc.new_page(width=842,height=595)
        table(p,[75,100,180,210,270,300],[
            [(65,'Q'),(200,'Working'),(480,'Mark'),(560,'Notes')],
            [(65,'2'),(100,'(b)'),(160,'continued'),(550,'B2')],
            [(650,'Total 4 marks')],
            [(65,'3'),(160,'A complete answer'),(550,'M1 M1 A1 A1 B1')],
            [(650,'Total 5 marks')]])
        doc.save(path)


class MarkSchemeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        qp=self.root/'4MA1_1HR_2023-Jan_QP.pdf';fixture(qp)
        with fitz.open(qp) as d:
            d[0].insert_text((100,210),'P12345RA')
            d[1].insert_text((62,400),'(a) Complete the first part.')
            d.saveIncr()
        ms=self.root/'4MA1_1HR_2023-Jan_MS.pdf';ms_fixture(ms)
        self.qp=(qp.name,qp,None);self.ms=(ms.name,ms,None)
        self.m=create_run(self.qp,72,self.root,open_source,load_page,export_region)

    def tearDown(self):self.temp.cleanup()

    def pair(self):
        self.m=extract_and_pair(self.ms,self.qp,{'run':self.m['run'],'revision':self.m['revision']},self.root,open_source,load_page,export_region)
        return self.m

    def edit(self,action,**values):
        self.m=edit_pair(self.ms,self.qp,{'run':self.m['run'],'revision':self.m['revision'],'id':self.m['questions'][0]['id'],'action':action,**values},self.root,open_source,export_region)
        return self.m

    def test_table_rows_alternatives_and_repeated_continuation(self):
        with open_source(self.ms) as doc:
            r=detect_mark_scheme(doc,load_page)
        self.assertEqual([e['number'] for e in r['entries']],[1,2,3])
        for e in r['entries']:inspect_entry(e,r['pages'])
        first,second,third=r['entries']
        self.assertEqual(first['explicit_totals'],[3,3])
        self.assertEqual(first['total_marks'],3)
        self.assertEqual(second['original_pages'],[3,4])
        self.assertEqual(second['parts'],['a','b'])
        self.assertEqual(third['total_marks'],5)
        self.assertTrue(any('alternative_solution' in p for p in first['problems']))
        self.assertTrue(all(s['page']>=3 for e in r['entries'] for s in e['segments']))

    def test_matching_uses_document_identity_not_name(self):
        m=self.pair();self.assertTrue(m['mark_scheme']['identity_check']['verified'])
        self.assertEqual(m['mark_scheme']['summary']['automatically_matched'],3)
        self.assertEqual(m['mark_scheme']['summary']['pending_approval'],3)
        with open_source(self.qp) as doc:qp=document_identity(doc)
        with open_source(self.ms) as doc:ms=document_identity(doc)
        ms['variant']='2HR'
        self.assertFalse(compare_identity(qp,ms,m['metadata'])['verified'])
        ms['variant']='1HR';ms['question_paper_log_numbers']=[]
        self.assertFalse(compare_identity(qp,ms,m['metadata'])['verified'])
        ms['question_paper_log_numbers']=['P12345RA'];ms['year']=2022
        self.assertFalse(compare_identity(qp,ms,m['metadata'])['verified'])

    def test_incremental_exports_assignment_and_approval(self):
        before=deepcopy(self.m['questions']);m=self.pair()
        for old,q in zip(before,m['questions']):self.assertEqual(old['segments'],q['segments'])
        untouched=deepcopy(m['questions'][2]['mark_scheme']['segments'])
        self.edit('approve',note='Visually checked both alternative methods')
        self.assertEqual(self.m['questions'][0]['mark_scheme']['verification_status'],'approved')
        segments=deepcopy(self.m['questions'][0]['mark_scheme']['segments']);segments[0]['bbox'][0]-=1
        self.edit('save',number=1,segments=segments)
        self.assertEqual(self.m['questions'][0]['mark_scheme']['verification_status'],'proposed')
        self.assertEqual(self.m['questions'][2]['mark_scheme']['segments'],untouched)
        self.assertEqual(self.m['questions'][0]['segments'],before[0]['segments'])
        target=self.m['mark_scheme']['entries'][1]['id']
        self.edit('assign',entry_id=target)
        issues=self.m['questions'][0]['mark_scheme']['problems']
        self.assertTrue(any('question_number_mismatch' in p for p in issues))
        self.assertTrue(any('mark_total_discrepancy' in p for p in issues))
        self.assertIn('entry_assigned_to_multiple_questions',issues)
        with self.assertRaisesRegex(ValueError,'verification note'):self.edit('approve')
        folder=self.root/self.m['run'];self.assertTrue((folder/'history/revision-0001.json').exists())

    def test_question_edits_invalidate_pair_approval(self):
        self.pair();self.edit('approve')
        q=self.m['questions'][0];segments=deepcopy(q['segments']);segments[0]['bbox'][0]+=1
        m=edit_run(self.qp,{'run':self.m['run'],'revision':self.m['revision'],'id':q['id'],'action':'save','number':1,'segments':segments},self.root,open_source,export_region)
        self.assertEqual(m['questions'][0]['mark_scheme']['verification_status'],'proposed')
        self.assertIn('approval_invalidated',m['questions'][0]['mark_scheme'])

    def test_missing_parts_overlap_and_cut_guidance(self):
        self.pair();q=self.m['questions'][1];e=next(e for e in self.m['mark_scheme']['entries'] if e['number']==2)
        # Drop the first page: (a) is missing, and its text remains audit evidence.
        self.edit('save',id=q['id'],number=2,segments=[e['segments'][1]])
        link=self.m['questions'][1]['mark_scheme']
        self.assertNotIn('a',link['parts'])
        self.assertTrue(any('missing_subparts: a' in p for p in link['problems']))
        self.assertTrue(self.m['mark_scheme']['validation']['uncovered_guidance'])
        # Q3 region assigned additionally to Q1 should be both overlapping and mismatched.
        region=self.m['questions'][2]['mark_scheme']['segments']
        self.edit('save',number=1,segments=region)
        self.assertIn('overlapping_mark_scheme_regions',self.m['questions'][0]['mark_scheme']['problems'])
        self.edit('assign',entry_id=None)
        self.assertEqual(self.m['mark_scheme']['summary']['missing_entries'],1)

    def test_unlabelled_duplicate_and_unknown_totals_are_flagged(self):
        with open_source(self.ms) as doc:
            page=doc[2]
            for term in ('ALT','Alternative solution','Total 3 marks'):
                for rect in page.search_for(term):page.add_redact_annot(rect)
            page.apply_redactions()
            # Restore just one explicit total before the repeated entry. The
            # second unlabelled number now follows a completed entry.
            page.insert_text((650,186),'Total 3 marks',fontsize=11)
            result=detect_mark_scheme(doc,load_page)
            self.assertIn('possible_duplicate_entry',result['entries'][0]['detection_problems'])
            for rect in page.search_for('Total 3 marks'):page.add_redact_annot(rect)
            page.apply_redactions()
            result=detect_mark_scheme(doc,load_page)
            inspect_entry(result['entries'][0],result['pages'])
            self.assertIsNone(result['entries'][0]['total_marks'])
            self.assertIn('total_marks_unknown',result['entries'][0]['problems'])

    def test_stale_invalid_and_source_changed_edits_leave_manifest_unchanged(self):
        self.pair();old=deepcopy(self.m)
        with self.assertRaises(ValueError):self.edit('save',number=1,segments=[{'page':999,'bbox':[0,0,20,20]}])
        self.assertEqual(read_run(self.root,self.m['run']),old)
        with self.assertRaisesRegex(ValueError,'another tab'):
            self.edit('approve',revision=1)
        with self.ms[1].open('ab') as stream:stream.write(b'\n% changed\n')
        with self.assertRaisesRegex(ValueError,'source changed'):self.edit('approve')
        self.assertEqual(read_run(self.root,self.m['run']),old)


class JanuaryMarkSchemeTests(unittest.TestCase):
    def test_actual_24_pairs_and_alternative_totals(self):
        qp=next((s for s in sources() if s[0].endswith('1H1_2023-Jan_QP.pdf')),None)
        ms=next((s for s in sources() if s[0].endswith('1H1_2023-Jan_MS.pdf')),None)
        if not qp or not ms:self.skipTest('Local January 2023 inputs unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);m=create_run(qp,72,root,open_source,load_page,export_region)
            before=deepcopy(m['questions'])
            m=extract_and_pair(ms,qp,{'run':m['run'],'revision':m['revision']},root,open_source,load_page,export_region)
            b=m['mark_scheme'];s=b['summary']
            self.assertEqual(s['with_extracted_mark_schemes'],24)
            self.assertEqual(s['automatically_matched'],24)
            self.assertEqual(s['mark_discrepancies'],0)
            self.assertEqual(s['missing_entries'],0)
            self.assertEqual(s['requiring_manual_review'],3)
            self.assertEqual(s['pending_approval'],24)
            self.assertEqual(b['validation']['uncovered_guidance'],[])
            self.assertEqual(sum(e['total_marks'] for e in b['entries']),100)
            self.assertEqual([e['number'] for e in b['entries']],list(range(1,25)))
            self.assertEqual(b['entries'][6]['explicit_totals'],[4,4])
            self.assertEqual(b['entries'][23]['explicit_totals'],[5,5])
            self.assertEqual(b['entries'][14]['original_pages'],[15,16])
            self.assertEqual(b['entries'][23]['original_pages'],[23,24])
            for prior,q in zip(before,m['questions']):
                self.assertEqual(prior['segments'],q['segments'])
                self.assertEqual(q['mark_scheme']['verification_status'],'proposed')
                for segment in q['mark_scheme']['segments']:
                    for path in segment['files'].values():self.assertTrue((root/m['run']/path).is_file())
                    with fitz.open(root/m['run']/segment['files']['pdf']) as pdf:
                        self.assertEqual(len(pdf),1)
                        self.assertNotIn('General Marking Guidance',pdf[0].get_text(clip=pdf[0].rect))


if __name__=='__main__':unittest.main()
