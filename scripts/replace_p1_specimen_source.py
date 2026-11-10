"""Replace only the annotated P1 specimen using Pearson's verified blank SAM pages.

The official compilation must already exist locally. Retains contaminated sources
and old extraction files as audit evidence; never downloads or publishes assets.
"""
import copy
import hashlib
import json
from pathlib import Path
import re
import pymupdf
from download_ial_p1 import ROOT, identity, save
from ial_p1_extraction import question_regions
from import_ial_p1 import OUTPUT, export_segments, asset, text_for
from compact_question_display import build_compact_svg

OFFICIAL_URL = 'https://qualifications.pearson.com/content/dam/pdf/International%20Advanced%20Level/Mathematics/2018/Specification-and-Sample-Assessment/International-A-Level-Maths-SAMs1.pdf'

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def normalize(text):
    return re.sub(r'\s+', '', text.replace('PhysicsAndMathsTutor.com', '').replace('PMT', '').replace('‑', '-').replace('ƍ', '′'))

def run():
    source = ROOT / 'data/input/ial-p1/official-sams-2018.pdf'
    clean = ROOT / 'data/input/ial-p1/specimen-2018-qp-clean-official.pdf'
    contaminated = ROOT / 'data/input/ial-p1/specimen-2018-qp.pdf'
    audit = ROOT / 'data/output/source-quality-audit'
    manifest_path = OUTPUT / 'papers/specimen-2018/manifest.json'
    manifest = json.loads(manifest_path.read_text())
    if manifest.get('source_replacement'):
        raise ValueError('Specimen already replaced; do not reprocess clean assets')
    with pymupdf.open(source) as official, pymupdf.open() as doc:
        # PDF pages 11–36 are P1 QP. Page 37 starts its separate mark scheme.
        assert 'Pure Mathematics P1 Mark scheme' in official[36].get_text()
        doc.insert_pdf(official, from_page=10, to_page=35)
        with pymupdf.open(contaminated) as old:
            assert len(old) == len(doc) == 26
            assert all(normalize(a.get_text()) == normalize(b.get_text()) for a,b in zip(old,doc)), 'Printed question content differs'
        assert not any(list(p.annots() or []) for p in doc)
        doc.save(clean)
    info = identity(clean, 'QP')
    assert info['code'] == 'WMA11' and info['session'] == 'Specimen'
    # Keep complete pre-repair metadata for rollback/provenance.
    audit.mkdir(parents=True, exist_ok=True)
    for path in [manifest_path, OUTPUT/'question-index.json', OUTPUT/'downloads.json']:
        (audit / ('before-replacement-' + path.name)).write_bytes(path.read_bytes())
    index = json.loads((OUTPUT/'question-index.json').read_text())
    byid = {q['id']: q for q in index['questions']}
    replacements=[]
    with pymupdf.open(clean) as doc:
        questions, _ = question_regions(doc)
        assert len(questions) == len(manifest['questions']) == 10
        for old, new in zip(manifest['questions'], questions):
            assert (old['number'],old['total_marks']) == (new['number'],new['total_marks'])
            pair_before = copy.deepcopy(old['mark_scheme'])
            old['segments'] = new['segments']
            old['text'] = text_for(doc, new['segments'])
            folder = OUTPUT/'papers/specimen-2018'/old['id']/'clean-official'
            export_segments(doc, old['segments'], folder, str(clean.relative_to(ROOT)))
            old['questionSvgs'] = [asset(OUTPUT/s['files']['svg'], Path(old['id'])/f'question-{i+1}.svg') for i,s in enumerate(old['segments'])]
            w,h,ratio,leaders,bands,removed = build_compact_svg(OUTPUT,old,OUTPUT/'assets'/old['id']/'compact.svg')
            old['compactQuestionSvgs']=[dict(src=f'/local-p1-assets/{old["id"]}/compact.svg',width=w,height=h)]
            old['compact_validation']=dict(ratio=ratio,bands=bands,removed_answer_leaders=leaders,removed_vertical_space=removed)
            for key in ['questionSvgs','compactQuestionSvgs']:
                byid[old['id']][key]=old[key]
            assert old['mark_scheme']==pair_before
            replacements.append(old['id'])
    provenance={'url':OFFICIAL_URL,'compilation_path':str(source.relative_to(ROOT)),'compilation_sha256':digest(source),'pdf_pages':[11,36],'old_source_sha256':digest(contaminated),'clean_source_path':str(clean.relative_to(ROOT)),'clean_source_sha256':digest(clean),'questions':replacements,'verification':'Same 26 QP pages and printed text, ignoring distributor watermark and equivalent typography; 10 matching question numbers/marks, total 75; visual review; mark scheme starts after selected pages.'}
    manifest['hashes']['QP']=digest(clean)
    manifest['source_replacement']=provenance
    downloads=json.loads((OUTPUT/'downloads.json').read_text())
    replacement={'url':OFFICIAL_URL,'path':str(clean.relative_to(ROOT)),'status':'validated','identity':info,'source_replacement':provenance}
    downloads['documents']['specimen-2018-qp']=replacement
    next(p for p in downloads['pairs'] if p['id']=='specimen-2018')['documents']['QP']=replacement
    save(manifest_path,manifest)
    save(OUTPUT/'question-index.json',index)
    save(OUTPUT/'downloads.json',downloads)
    save(audit/'replacement-provenance.json',provenance)
    print(json.dumps({'replaced':len(replacements),'questions':replacements},indent=2))

if __name__=='__main__':run()
