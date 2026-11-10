"""Checkpointed P1 extraction and LOCAL-ONLY import. Never writes public assets."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
sys.path.insert(0,str(Path(__file__).parent/'pdf_processing'))
import pymupdf
from download_ial_p1 import ROOT, REPORT as DOWNLOADS, save
from ial_p1_extraction import question_regions, mark_regions
from pdf_processing.extract import export_region
from source_quality import source_review_reason, question_review_reason, scan_pdf
from compact_question_display import build_compact_svg, compact_p1
from import_approved_questions import svg_dimensions

OUTPUT=ROOT/'data/output/ial-p1'
REPORT=OUTPUT/'import-report.json'
CLASSIFICATIONS=ROOT/'data/classifications/wma11.json'
VERSION='ial-p1-v1'

def text_for(doc, segments):
    text='\n'.join(doc[s['page']-1].get_text(clip=pymupdf.Rect(s['bbox'])) for s in segments)
    return re.sub(r'[_\.]{5,}','',text)

def export_segments(doc,segments,folder,label):
    for i,segment in enumerate(segments):
        path,_=export_region(doc,segment['page'],segment['bbox'],96,label,folder/f'segment-{i+1:02}')
        segment['files']={kind:str((path/f'crop.{kind}').relative_to(OUTPUT)) for kind in ['svg','png','pdf']}

def asset(source,destination):
    target=OUTPUT/'assets'/destination
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(source,target)
    w,h=svg_dimensions(target)
    return dict(src='/local-p1-assets/'+destination.as_posix(),width=w,height=h)

def extract(pair):
    key=pair['id'];identity=pair['identity'];folder=OUTPUT/'papers'/key
    source=ROOT/pair['documents']['QP']['path']
    quality_reason=source_review_reason(ROOT,pair['documents']['QP']['identity']['sha256'])
    if quality_reason:
        save(OUTPUT/'quality-flags'/f'{key}.json',scan_pdf(source))
        raise ValueError(quality_reason)
    checkpoint=folder/'manifest.json'
    hashes={k:v['identity']['sha256'] for k,v in pair['documents'].items()}
    if checkpoint.exists():
        previous=json.loads(checkpoint.read_text())
        if previous.get('hashes')==hashes and previous.get('version')==VERSION:
            files=[OUTPUT/s['files'][ext] for q in previous['questions'] for s in q['segments']+q['mark_scheme']['segments'] for ext in ['svg','pdf','png']]
            if all(p.is_file() for p in files):return previous
    folder.mkdir(parents=True,exist_ok=True)
    with pymupdf.open(ROOT/pair['documents']['QP']['path']) as qp, pymupdf.open(ROOT/pair['documents']['MS']['path']) as ms:
        questions,pages=question_regions(qp)
        markings=mark_regions(ms,len(questions))
        for q,m in zip(questions,markings):
            if m['number']!=q['number'] or m['totals']!=[q['total_marks']]:raise ValueError(f'Q{q["number"]} MS total/number mismatch: {m["totals"]}')
        manifest={'version':VERSION,'paper':key,'hashes':hashes,'identity':identity,'archive_year':pair['year'],'identity_linkage':pair.get('identity_linkage'), 'questions':questions}
        for q,m in zip(questions,markings):
            q['id']=f'wma11-{pair["year"]}-{identity["session"].lower()}-{identity["variant"].lower()}-q{q["number"]:02}'
            q['text']=text_for(qp,q['segments'])
            q['mark_scheme']={k:v for k,v in m.items() if k!='text'}
            q['mark_scheme']['text']=m['text']
            export_segments(qp,q['segments'],folder/q['id']/'original',pair['documents']['QP']['path'])
            export_segments(ms,m['segments'],folder/q['id']/'mark-scheme',pair['documents']['MS']['path'])
            q['questionSvgs']=[asset(OUTPUT/s['files']['svg'],Path(q['id'])/f'question-{i+1}.svg') for i,s in enumerate(q['segments'])]
            q['markSchemeSvgs']=[asset(OUTPUT/s['files']['svg'],Path(q['id'])/f'mark-scheme-{i+1}.svg') for i,s in enumerate(m['segments'])]
            compact=OUTPUT/'assets'/q['id']/'compact.svg'
            w,h,ratio,leaders,bands,removed=build_compact_svg(OUTPUT,q,compact)
            q['compactQuestionSvgs']=[dict(src='/local-p1-assets/'+q['id']+'/compact.svg',width=w,height=h)]
            q['compact_validation']={'ratio':ratio,'bands':bands,'removed_answer_leaders':leaders,'removed_vertical_space':removed}
            save(folder/'checkpoint.json',{'last_exported_question':q['number'],'hashes':hashes})
        save(checkpoint,manifest)
        return manifest

def validate_classification(record,topics):
    if record['primaryTopicId'] not in topics:raise ValueError('Unknown P1 primary topic')
    secondary=record['secondaryTopicIds']
    if record['primaryTopicId'] in secondary or len(set(secondary))!=len(secondary) or any(x not in topics for x in secondary):raise ValueError('Invalid secondary topics')
    if type(record['difficulty']) is not int or not 1<=record['difficulty']<=5:raise ValueError('Difficulty must be 1–5')

def run():
    pairs=json.loads(DOWNLOADS.read_text())['pairs']
    report=json.loads(REPORT.read_text()) if REPORT.exists() else {'papers':{}}
    for pair in pairs:
        try:
            m=extract(pair)
            report['papers'][pair['id']]={'status':'extracted','questions':len(m['questions']),'manifest':str((OUTPUT/'papers'/pair['id']/'manifest.json').relative_to(ROOT))}
        except Exception as exc:
            report['papers'][pair['id']]={'status':'failed','error':str(exc)}
        save(REPORT,report)
        print(pair['id'],report['papers'][pair['id']],flush=True)
    taxonomy=json.loads((ROOT/'data/taxonomy/wma11.json').read_text())
    topics={t['id'] for a in taxonomy['areas'] for t in a['topics']}
    classifications=json.loads(CLASSIFICATIONS.read_text()) if CLASSIFICATIONS.exists() else {}
    entries=[];pending=[]
    for paper in report['papers'].values():
        if paper['status']=='failed':continue
        m=json.loads((ROOT/paper['manifest']).read_text());meta=m['identity']
        for q in m['questions']:
            if question_review_reason(ROOT,m['hashes']['QP'],q,OUTPUT):
                continue
            c=classifications.get(q['id'])
            if not c:pending.append(q['id']);continue
            validate_classification(c,topics)
            entries.append(dict(id=q['id'],qualificationCode='WMA11',**c,questionNumber=q['number'],marks=q['total_marks'],paperPosition=q['number'],exam={'year':m['archive_year'],'series':meta['session'],'paperCode':'WMA11','variant':meta['variant']},**{k:q[k] for k in ['questionSvgs','compactQuestionSvgs','markSchemeSvgs']}))
        paper['imported']=sum(q['id'] in classifications for q in m['questions'])
        if paper['imported']==paper['questions']:paper['status']='complete'
    if len({q['id'] for q in entries})!=len(entries):raise ValueError('Duplicate question IDs')
    save(OUTPUT/'question-index.json',{'qualificationCode':'WMA11','publicationStatus':'local-only-rights-pending','questionCount':len(entries),'questions':entries})
    # Checkpointed manifests may contain dimensions from an older compactor.
    # Refresh display assets and index metadata without re-extracting originals.
    compact_p1()
    report['totals']={'papers_found':len(pairs),'papers_extracted':sum(p['status']!='failed' for p in report['papers'].values()),'questions_extracted':sum(p.get('questions',0) for p in report['papers'].values()),'questions_classified':len(entries),'questions_imported':len(entries),'pending_classification':len(pending)}
    report['pending_classification']=pending
    save(REPORT,report);print(report['totals'],flush=True)

if __name__=='__main__':run()
