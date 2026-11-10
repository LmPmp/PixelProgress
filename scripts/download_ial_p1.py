"""Discover actual PMT P1 links; resume validated downloads without guessing URLs."""
import argparse
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, quote, urljoin
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'data/input/ial-p1'
MANIFEST = ROOT / 'data/sources/ial-p1.json'
REPORT = ROOT / 'data/output/ial-p1/downloads.json'
ARCHIVE = 'https://www.physicsandmathstutor.com/a-level-maths-papers/edexcel-maths-ial-papers/'
SPEC = 'https://qualifications.pearson.com/content/dam/pdf/International%20Advanced%20Level/Mathematics/2018/Specification-and-Sample-Assessment/international-a-level-maths-spec.pdf'

def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, indent=2) + '\n')
    tmp.replace(path)

class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.urls = []
    def handle_starttag(self, tag, attrs):
        url = urljoin(ARCHIVE, dict(attrs).get('href', ''))
        if tag == 'a' and re.search(r'/Edexcel-IAL/Pure/P1/(QP|MS)/', url, re.I):
            if url not in self.urls: self.urls.append(url)

def discover(html):
    parser = Links(); parser.feed(html)
    rows = {}
    for url in parser.urls:
        kind = re.search(r'/P1/(QP|MS)/', url)[1]
        label = unquote(url.rsplit('/', 1)[-1]).removesuffix('.pdf')
        label = re.sub(r'\s+(QP|MS)\b', '', label).strip()
        match = re.search(r'(Specimen|January|June|October)\s+(20\d\d)(.*)', label, re.I)
        if not match: raise ValueError(f'Unrecognized archive label: {label}')
        session, year, variant = match.groups()
        key = re.sub(r'[^a-z0-9]+', '-', label.lower()).strip('-')
        row = rows.setdefault(key, dict(id=key, year=int(year), session=session.title(), archive_variant=variant.strip() or 'standard', paper_variant=None, question_paper_url=None, mark_scheme_url=None))
        field = 'question_paper_url' if kind == 'QP' else 'mark_scheme_url'
        if row[field] and row[field] != url: raise ValueError(f'Ambiguous archive pair: {label}')
        row[field] = url
    return dict(qualification='WMA11', archive_url=ARCHIVE, specification_url=SPEC, papers=list(rows.values()))

def identity(path, kind):
    if not path.read_bytes().startswith(b'%PDF-'): raise ValueError('Not a PDF response')
    with pymupdf.open(path) as doc:
        if doc.needs_pass or not len(doc): raise ValueError('Empty or encrypted PDF')
        pages = [page.get_text() for page in doc]
        text = '\n'.join(pages[:3])
        sample_p1 = bool(re.search(r'Pure Mathematics P1 Mark scheme', text) and re.search(r'Sample Assessment Materials', text))
        if (not re.search(r'\bWMA11\b', text, re.I) and not sample_p1) or not re.search(r'Pure Mathematics\s*(?:P1|1)?', text, re.I): raise ValueError('P1/WMA11 qualification not confirmed')
        variant = re.findall(r'WMA11\s*[/_]\s*(01[A-Z]?)\b|WMA11\)\s*Paper\s*(01[A-Z]?)\b', text, re.I)
        variants = {v.upper() for pair in variant for v in pair if v}
        if sample_p1 and not variants: variants = {'01'}
        if len(variants) != 1: raise ValueError(f'Unknown/conflicting variant: {variants}')
        specimen = bool(re.search(r'Sample assessment|Specimen', text, re.I))
        dates = {(int(y), {'May':'June','Summer':'June'}.get(m.title(),m.title())) for m,y in re.findall(r'\b(January|May|June|Summer|October)\s+(20\d\d)', text, re.I)}
        if specimen:
            year, session = None, 'Specimen' # archive year retained separately; never invent a date absent from the PDF
        elif len(dates) == 1: year, session = next(iter(dates))
        elif not dates and kind == 'QP': year, session = None, None
        else: raise ValueError(f'Unknown/conflicting examination date: {dates}')
        is_ms = bool(re.search(r'Mark Scheme|Mark scheme', text))
        if is_ms != (kind == 'MS'): raise ValueError('Wrong document type')
        if kind == 'QP' and not re.search(r'Answer all|Answer ALL|Candidate surname', text): raise ValueError('Question paper instructions absent')
        # Read and render every page to reject truncated or unreadable PDFs.
        for page in doc: page.get_pixmap(matrix=pymupdf.Matrix(.2,.2))
        return dict(year=year, session=session, variant=next(iter(variants)), code='WMA11', kind=kind, logs=sorted(set(re.findall(r'\bP\d{5,}[A-Z]\b', '\n'.join(pages)))), identity_basis='P1 sample assessment title' if sample_p1 else 'WMA11 paper identifier', pages=len(doc), sha256=hashlib.sha256(path.read_bytes()).hexdigest())

def fetch(url, path):
    tmp = path.with_suffix('.download')
    subprocess.run(['curl','-L','--fail','--retry','2','--max-time','90','--silent','--show-error',quote(url, safe=':/%?=&'),'-o',str(tmp)],check=True)
    tmp.replace(path)

def run(refresh=False):
    INPUT.mkdir(parents=True,exist_ok=True)
    if refresh or not (INPUT/'archive.html').exists(): fetch(ARCHIVE, INPUT/'archive.html')
    manifest = discover((INPUT/'archive.html').read_text())
    save(MANIFEST,manifest)
    report = json.loads(REPORT.read_text()) if REPORT.exists() else {'documents':{}}
    hashes = {}
    for row in manifest['papers']:
        for kind,field in [('QP','question_paper_url'),('MS','mark_scheme_url')]:
            if not row[field]: continue
            key = f'{row["id"]}-{kind.lower()}'
            previous = report.get('documents', {}).get(key, {})
            # Preserve a reviewed official replacement instead of reverting to
            # the archive's known annotated specimen on a later download run.
            if previous.get('source_replacement'):
                replacement_path = ROOT / previous['path']
                if replacement_path.is_file() and hashlib.sha256(replacement_path.read_bytes()).hexdigest() == previous['identity']['sha256']:
                    hashes[previous['identity']['sha256']] = key
                    continue
                raise ValueError('Official replacement is missing or changed; review before download')
            path = INPUT/f'{key}.pdf'
            record = dict(url=row[field],path=str(path.relative_to(ROOT)))
            try:
                if not path.exists(): fetch(row[field],path)
                info = identity(path,kind)
                if info['session'] and (info['session'] != row['session'] or (info['year'] is not None and info['year'] != row['year'])): record['archive_identity_difference'] = True
                record.update(status='validated',identity=info)
                if info['sha256'] in hashes: record['duplicate_of']=hashes[info['sha256']]
                else: hashes[info['sha256']]=key
                row['paper_variant']=info['variant']
            except Exception as exc: record.update(status='failed',error=str(exc))
            report['documents'][key]=record
            save(REPORT,report)
            print(key,record['status'],record.get('error',''),flush=True)
    review_path = ROOT / 'data/sources/ial-p1-pairing-reviews.json'
    reviews = json.loads(review_path.read_text()) if review_path.exists() else {}
    report['pairs']=[];report['problems']=[]
    for row in manifest['papers']:
        pair=[report['documents'].get(f'{row["id"]}-{k}',{}) for k in ['qp','ms']]
        if all(p.get('status')=='validated' for p in pair):
            ids=[{k:p['identity'][k] for k in ['year','session','variant','code']} for p in pair]
            shared = sorted(set(pair[0]['identity']['logs']) & set(pair[1]['identity']['logs']))
            if ids[0]['session'] is None and shared and ids[0]['variant']==ids[1]['variant']:
                ids[0] = ids[1].copy()
                row['identity_linkage'] = {'method':'shared PDF print reference', 'references':shared}
            review = reviews.get(row['id'], {})
            if review.get('question_sha256')==pair[0]['identity']['sha256'] and review.get('mark_scheme_sha256')==pair[1]['identity']['sha256'] and review.get('assessment_identity')==ids[1]:
                ids[0] = ids[1].copy()
                row['identity_linkage'] = {'method': review['method'], 'review_file': str(review_path.relative_to(ROOT))}
            if ids[0]==ids[1]: report['pairs'].append({**row,'identity':ids[0],'documents':{k:p for k,p in zip(['QP','MS'],pair)}});continue
        report['problems'].append(row['id'])
    report['totals']={'papers_found':len(manifest['papers']),'complete_pairs':len(report['pairs']),'failed_documents':sum(d['status']=='failed' for d in report['documents'].values())}
    save(REPORT,report);save(MANIFEST,manifest)
    print(report['totals'])

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--refresh',action='store_true');args=parser.parse_args();run(args.refresh)
