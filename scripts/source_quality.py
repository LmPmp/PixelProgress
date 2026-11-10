"""Fail-closed source/asset reviews; a heuristic scan is never a clean approval."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import pymupdf

REGISTRY = Path('data/website/source-quality.json')

def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def scan_pdf(path):
    """Flag review candidates, including flattened ink; keep printed art intact.

Raster/colour/complex paths are review signals, not handwriting classifications.
A clean result still needs an explicit visual review tied to the exact PDF hash.
"""
    findings=[]
    with pymupdf.open(path) as doc:
        cover='\n'.join(doc[i].get_text() for i in range(min(2,len(doc))))
        if re.search(r'mark\s*scheme|worked\s+(?:answers|solutions)|model\s+answers',cover,re.I):
            findings.append({'kind':'possible-answer-document','page':1})
        if not re.search(r'Answer\s+ALL|Answer\s+all|Candidate\s+surname',cover):
            findings.append({'kind':'question-paper-identity-unconfirmed','page':1})
        for pn,page in enumerate(doc,1):
            for annotation in page.annots() or []:
                findings.append({'kind':'pdf-annotation','page':pn,'type':annotation.type[1]})
            body=pymupdf.Rect(page.rect.width*.06,page.rect.height*.04,page.rect.width*.90,page.rect.height*.94)
            for image in page.get_image_info():
                if (pymupdf.Rect(image['bbox']) & body).get_area()>25:
                    findings.append({'kind':'body-raster-image','page':pn,'bbox':list(image['bbox'])})
            for drawing in page.get_drawings():
                if not drawing['rect'].intersects(body):continue
                if any(c and len(c)==3 and max(c)-min(c)>.15 for c in (drawing.get('color'),drawing.get('fill'))):
                    findings.append({'kind':'coloured-artwork','page':pn});break
            if any(re.search(r'hand|script|comic',f[3],re.I) for f in page.get_fonts()):
                findings.append({'kind':'handwriting-like-font','page':pn})
    return {'sha256':sha256(path),'status':'review-required','findings':findings,
            'limitation':'Flattened black vector handwriting and printed worked answers require visual review. No automatic clean approval.'}

def flag_unreviewed_source(root, manifest):
    root=Path(root).resolve()
    if not source_review_reason(root,manifest.get('source_sha256')):return
    label=manifest.get('source_label','')
    for candidate in [root/label,root/'data/input'/label]:
        candidate=candidate.resolve()
        if candidate.is_relative_to(root/'data/input') and candidate.is_file():
            report=scan_pdf(candidate)
            output=root/'data/output/source-quality-flags'/f"{report['sha256']}.json"
            output.parent.mkdir(parents=True,exist_ok=True)
            output.write_text(json.dumps(report,indent=2)+'\n')
            return


@lru_cache(maxsize=8)
def load_registry(root):
    try:return json.loads((Path(root)/REGISTRY).read_text())
    except (FileNotFoundError,json.JSONDecodeError):return {'sources':{},'questions':{}}

@lru_cache(maxsize=128)
def checked_hash(path,mtime,size):
    return sha256(path)

def current_hash(path):
    st=path.stat()
    return checked_hash(str(path),st.st_mtime_ns,st.st_size)

def source_review_reason(root,source_hash):
    root=Path(root).resolve();review=load_registry(str(root)).get('sources',{}).get(source_hash)
    if not review or review.get('status')!='clean':return 'source quality not reviewed clean (or quarantined)'
    source=(root/review['path']).resolve()
    if not source.is_relative_to(root/'data/input') or not source.is_file() or current_hash(source)!=source_hash:
        return 'reviewed source PDF is missing or changed'
    return None

def question_review_reason(root,source_hash,question,run_folder):
    reason=source_review_reason(root,source_hash)
    if reason:return reason
    root=Path(root).resolve();review=load_registry(str(root)).get('questions',{}).get(question['id'])
    if not review or review.get('status')!='clean' or review.get('sourceSha256')!=source_hash:
        return 'question quality review missing or stale'
    actual={}
    for segment in question.get('segments',[]):
        for kind in ['pdf','svg']:
            path=(Path(run_folder)/segment['files'][kind]).resolve()
            if not path.is_relative_to(root/'data/output') or not path.is_file():return 'question extraction missing or unsafe'
            actual[str(path.relative_to(root))]=current_hash(path)
    if actual!=review.get('extracted'):return 'question extraction changed after quality review'
    return None

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('pdf',type=Path)
    args=parser.parse_args();print(json.dumps(scan_pdf(args.pdf),indent=2))
