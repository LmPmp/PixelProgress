"""Record an explicit visual source/asset review, bound to exact file hashes.

Run only after viewing the source PDF, extracted and compact question assets.
The scan alone cannot approve a source. Never use this to bypass unresolved ink.
"""
import argparse
import json
from pathlib import Path
from source_quality import REGISTRY, sha256, scan_pdf
ROOT=Path(__file__).resolve().parents[1]

def record_review(registry, manifest_path, source_path, note, acknowledge_findings=False):
    manifest_path=manifest_path.resolve();source_path=source_path.resolve()
    if not source_path.is_relative_to(ROOT/'data/input'):raise ValueError('Source must be under data/input')
    m=json.loads(manifest_path.read_text());p1='hashes' in m
    source_hash=m['hashes']['QP'] if p1 else m['source_sha256']
    if sha256(source_path)!=source_hash:raise ValueError('Source differs from extraction manifest')
    scan=scan_pdf(source_path)
    if any(x['kind'] in ['possible-answer-document','question-paper-identity-unconfirmed'] for x in scan['findings']):
        raise ValueError('Question-paper identity check failed; never approve a mark scheme as questions')
    if scan['findings'] and not acknowledge_findings:raise ValueError('Scan findings need explicit visual resolution')
    index_path=ROOT/('data/output/ial-p1/question-index.json' if p1 else 'data/website/question-index.json')
    entries={q['id']:q for q in json.loads(index_path.read_text())['questions']}
    run=ROOT/'data/output/ial-p1' if p1 else manifest_path.parent
    source_review={'status':'clean','path':str(source_path.relative_to(ROOT)),'reviewNote':note,'scanFindingsReviewed':scan['findings']}
    updates={}
    for q in m['questions']:
        if q['id'] not in entries:continue
        entry=entries[q['id']];assets={};extracted={}
        for s in q['segments']:
            for kind in ['pdf','svg']:
                file=(run/s['files'][kind]).resolve()
                if not file.is_relative_to(ROOT/'data/output'):raise ValueError('Unsafe extraction path')
                extracted[str(file.relative_to(ROOT))]=sha256(file)
        for a in entry['questionSvgs']+entry.get('compactQuestionSvgs',[]):
            file=ROOT/('data/output/ial-p1/assets/'+a['src'].removeprefix('/local-p1-assets/') if p1 else 'public'+a['src'])
            if not file.resolve().is_relative_to(ROOT/('data/output/ial-p1/assets' if p1 else 'public/question-bank')):raise ValueError('Unsafe asset path')
            assets[a['src']]={'sha256':sha256(file),'width':a['width'],'height':a['height']}
        updates[q['id']]={'status':'clean','sourceSha256':source_hash,'extracted':extracted,'assets':assets}
    registry.setdefault('sources',{})[source_hash]=source_review
    registry.setdefault('questions',{}).update(updates)
    return len(updates)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,required=True);p.add_argument('--source',type=Path,required=True)
    p.add_argument('--note',required=True);p.add_argument('--approve-reviewed',action='store_true',required=True)
    p.add_argument('--acknowledge-findings',action='store_true')
    a=p.parse_args();target=ROOT/REGISTRY
    registry=json.loads(target.read_text()) if target.exists() else {'schemaVersion':1,'sources':{},'questions':{}}
    count=record_review(registry,a.manifest,a.source,a.note,a.acknowledge_findings)
    target.write_text(json.dumps(registry,indent=2)+'\n');print(f'Recorded {count} reviewed questions')
