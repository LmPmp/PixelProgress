"""Prepare immutable IAL print artwork from reviewed extraction PDFs."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from collections import Counter
import pymupdf
from compact_question_display import content_regions, p1_cleanup_rects

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'public/paper-assets/v1'
DPI = 216


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def classify(q, meta):
    text = re.sub(r'\s+', ' ', q['text']).lower()
    evidence = {}
    patterns = {
        'justification': r'show that|prove|justify|explain|give a reason',
        'dependency': r'hence|using your answer|using the result',
        'modelling': r'model|maximum|minimum|cost|volume|perimeter|area of|rate of change',
        'parameters': r'constant|constants|in terms of|possible values|range of values',
        'interpretation': r'sketch|transformation|intersection|deduce|discriminant',
    }
    for key, pattern in patterns.items():
        matches = re.findall(pattern, text)
        if matches: evidence[key] = sorted(set(matches))
    parts = set(re.findall(r'\(([a-h])\)', text))
    # Independent observable signals; original position and maximum marks are not inputs.
    score = (min(2, len(evidence.get('justification', []))) +
             min(2, len(evidence.get('dependency', []))) +
             bool(evidence.get('modelling')) + bool(evidence.get('parameters')) +
             bool(evidence.get('interpretation')) +
             min(2, len(meta['secondaryTopicIds'])) + (len(parts) >= 3))
    evidence['parts'] = len(parts)
    evidence['linkedTopics'] = meta['secondaryTopicIds']
    return {'version': 'complexity-v1', 'tier': 'easy' if score <= 1 else 'normal' if score <= 3 else 'hard',
            'score': score, 'evidence': evidence, 'status': 'heuristic-estimate'}


def redact(page, rect):
    page.add_redact_annot(rect, fill=False)


def clean_question(page, number):
    anchors = []
    for block in page.get_text('rawdict')['blocks']:
        for line in block.get('lines', []):
            for span in line['spans']:
                chars = span.get('chars', [])
                text = ''.join(c['c'] for c in chars)
                match = re.match(r'^\s*' + str(number) + r'\.(?=\s|$)', text)
                if match and span['bbox'][0] < 65 and ('bold' in span['font'].lower() or span['flags'] & 16):
                    rect = pymupdf.Rect()
                    for char in chars[:match.end()]:
                        if not char['c'].isspace(): rect |= pymupdf.Rect(char['bbox'])
                    anchors.append(list(rect)); redact(page, rect)
    for block in page.get_text('dict')['blocks']:
        for line in block.get('lines', []):
            text = ''.join(s['text'] for s in line['spans']).strip()
            if re.fullmatch(r'Q\s*' + str(number), text) or re.search(r'\(Total.*marks?\)', text, re.I):
                redact(page, pymupdf.Rect(line['bbox']))
    for rect in p1_cleanup_rects(page):
        redact(page, rect)
    if page.first_annot: page.apply_redactions(images=0, graphics=0, text=0)
    return anchors


def clean_scheme(page, number, *, pretrimmed=False, first_segment=False):
    removed = []
    lines = [line for block in page.get_text('dict')['blocks'] for line in block.get('lines', [])]
    header_pattern = r'Question(?: Number)?|Number|Qu\.?\s*(?:No\.?)?' if pretrimmed else r'Question(?: Number)?|Number'
    headers = [pymupdf.Rect(line['bbox']) for line in lines
               if re.fullmatch(header_pattern, ''.join(s['text'] for s in line['spans']).strip(), re.I)
               and line['bbox'][0] < 120]
    # Locate the actual table header first. Never redact numeric formula spans
    # merely because they happen to lie near the left margin of examiner notes.
    candidates = []
    for block in page.get_text('rawdict')['blocks']:
        for line in block.get('lines', []):
            for span in line['spans']:
                chars = span.get('chars', [])
                text = ''.join(c['c'] for c in chars)
                match = re.match(r'^\s*' + str(number) + r'(?:\.|(?=\s*\([a-ziv]+\))|(?=[a-h]\s*$)|(?=\s*$))', text)
                under_header = any(h.x0-8 <= span['bbox'][0] < h.x1+3 and h.y1 <= span['bbox'][1] <= h.y1+90 for h in headers)
                # Some approved S1 extracts start at the first table row. In
                # that layout the number and part are at x=70, above y=24.
                in_first_row = (pretrimmed and first_segment and not headers
                                and 68 <= span['bbox'][0] <= 72 and span['bbox'][1] < 24
                                and re.match(r'^\s*' + str(number) + r'\.\s*\(a\)', text))
                if match and (under_header or in_first_row):
                    candidates.append((span['bbox'][1], chars, match.end()))
    if candidates:
        # A single question anchor at the start of this question's table.
        _, chars, end = min(candidates, key=lambda c: c[0])
        rect = pymupdf.Rect()
        for c in chars[:end]:
            if not c['c'].isspace(): rect |= pymupdf.Rect(c['bbox'])
        if not rect.is_empty: redact(page, rect); removed.append(list(rect))
    for line in lines:
        text = ''.join(s['text'] for s in line['spans']).strip()
        rect = pymupdf.Rect(line['bbox'])
        if re.fullmatch(r'Question\s+' + str(number) + r'\s+(?:notes\s+)?continued', text, re.I):
            redact(page, rect)
        if not pretrimmed and re.fullmatch(r'\d+', text) and rect.y0 > page.rect.height - 50:
            # Source page-number furniture (including specimen black squares/rules).
            page.add_redact_annot(pymupdf.Rect(0, rect.y0 - 10, page.rect.width, page.rect.height), fill=(1, 1, 1))
        if ((not pretrimmed and re.fullmatch(r'\d+', text) and 250 < rect.x0 < 330 and (rect.y0 < 18 or rect.y0 > page.rect.height - 80)) or
            re.match(r'^(Pearson|©|PMT|Pure Mathematics – Sample)', text)):
            redact(page, rect)
    if page.first_annot: page.apply_redactions(images=0, graphics=0, text=0)
    return removed


def image(page, rect, rendered):
    pix = page.get_pixmap(matrix=pymupdf.Matrix(3, 3), clip=rect, colorspace=pymupdf.csGRAY, alpha=False)
    content = pix.tobytes('png')
    sha = hashlib.sha256(content).hexdigest()
    filename = f'{sha}.png'
    rendered[filename] = content
    return {'src': '/paper-assets/v1/' + filename, 'sha256': sha, 'width': pix.width / 3, 'height': pix.height / 3}


def prepare(q, meta, review, manifest, extraction_root=None):
    if extraction_root is None:
        extraction_root = ROOT / 'data/output/ial-p1'
    is_s1 = manifest.get('qualificationCode') == 'WST01'
    if q['mark_scheme']['totals'] != [meta['marks']]: raise ValueError('mark scheme total mismatch')
    body = re.sub(r'Question \d+ continues on the next page', '', q['text'], flags=re.I)
    if re.search(r'on\s+(?:the\s+)?(?:next page|page\s*\d+)', body, re.I):
        raise ValueError('source-page reference requires manual layout adaptation')
    references = re.findall(r'Question\s+(\d+)', q['mark_scheme']['text'], re.I)
    if any(int(n) != q['number'] for n in references): raise ValueError('mark scheme references another question; manual linkage review required')
    assets = []; schemes = []; removals = {'question': [], 'scheme': []}; source_pdfs = {}; labels_before = []; labels_after = []
    rendered = {}
    for seg in q['segments']:
        path = extraction_root / seg['files']['pdf']
        relative = path.relative_to(ROOT).as_posix()
        if review['extracted'].get(relative) != digest(path): raise ValueError('unreviewed extraction PDF')
        source_pdfs[relative] = digest(path)
        with pymupdf.open(path) as doc:
            page = doc[0]
            labels_before.extend(re.findall(r'\([a-hiv]+\)', page.get_text()))
            removals['question'].extend(clean_question(page, q['number']))
            regions, _ = content_regions(page, ial_p1=True)
            labels_after.extend(re.findall(r'\([a-hiv]+\)', page.get_text()))
            for rect in regions:
                if rect.height > (840 if is_s1 else 640): raise ValueError('unbreakable question diagram/content too tall')
                assets.append(image(page, rect, rendered))
    if len(removals['question']) != 1: raise ValueError('ambiguous/missing original question anchor')
    if labels_before != labels_after: raise ValueError('multipart labels changed')
    scheme = q['mark_scheme']
    scheme_sources = [dict(src=a['src'], sha256=digest(ROOT / 'public' / a['src'].lstrip('/'))) for a in meta['markSchemeSvgs']]
    if is_s1 and (
        scheme.get('verification_status') != 'approved' or not scheme.get('identity_verified')
        or scheme.get('entry_number') != q['number']
        or scheme.get('reviewed_source_sha256') != manifest['mark_scheme_sha256']
        or [a['sha256'] for a in scheme_sources] != scheme.get('reviewed_svg_sha256')
        or [digest(extraction_root / seg['files']['svg']) for seg in scheme['segments']] != scheme.get('reviewed_svg_sha256')
    ):
        raise ValueError('scheme does not match the reviewed extraction')
    for i, seg in enumerate(scheme['segments']):
        path = extraction_root / seg['files']['pdf']
        source_pdfs[path.relative_to(ROOT).as_posix()] = digest(path)
        with pymupdf.open(path) as doc:
            page = doc[0]
            before = re.findall(r'\([a-hiv]+\)', page.get_text())
            removals['scheme'].extend(clean_scheme(page, q['number'], pretrimmed=is_s1, first_segment=i == 0))
            if before != re.findall(r'\([a-hiv]+\)', page.get_text()): raise ValueError('scheme multipart labels changed')
            # Full-width table, notes and alternatives stay intact on one image per source segment.
            pix = page.get_pixmap(colorspace=pymupdf.csGRAY)
            import numpy as np
            mask = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width) < 220
            ys, xs = np.where(mask)
            if not len(xs): continue
            rect = pymupdf.Rect(max(0, min(xs)-3), max(0, min(ys)-3), min(page.rect.width, max(xs)+4), min(page.rect.height, max(ys)+4))
            schemes.append(image(page, rect, rendered))
    if not removals['scheme']: raise ValueError('missing scheme number anchor')
    if not assets or not schemes: raise ValueError('empty artwork')
    for filename, content in rendered.items():
        file = OUT / filename
        if not file.exists(): file.write_bytes(content)
    return dict(id=meta['id'], marks=meta['marks'], originalNumber=meta['questionNumber'],
                topic=meta['primaryTopicId'], secondaryTopics=meta['secondaryTopicIds'], sourcePaper=manifest['paper'],
                sourceSha256=review['sourceSha256'], sourceAssets=review['assets'],
                schemeSources=scheme_sources,
                complexity=classify(q, meta), questionAssets=assets, schemeAssets=schemes,
                preparation={'version': 1, 'sourcePdfs': source_pdfs, 'removedLabels': removals, 'multipartLabels': labels_after})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--unit', choices=['p1', 's1'], default='p1')
    unit = parser.parse_args().unit
    module = 'wst01' if unit == 's1' else 'wma11'
    extraction_root = ROOT / 'data/output' / f'ial-{unit}'
    manifests = [json.loads(file.read_text()) for file in sorted((extraction_root / 'papers').glob('*/manifest.json'))]
    OUT.mkdir(parents=True, exist_ok=True)
    registry=json.loads((ROOT/'data/website/source-quality.json').read_text())
    published=json.loads((ROOT / 'data/website' / f'{unit}-question-index.json').read_text())['questions']
    lookup={q['id']:(q,m) for m in manifests for q in m['questions']}
    questions=[]; excluded=[]
    for meta in published:
        try:
            q,m=lookup[meta['id']]; review=registry['questions'][meta['id']]
            if review['status']!='clean' or registry['sources'][review['sourceSha256']]['status']!='clean': raise ValueError('source not approved')
            for a in [*meta['questionSvgs'],*meta.get('compactQuestionSvgs',[])]:
                approved=review['assets'].get(a['src'],{})
                if any(approved.get(k)!=a[k] for k in ['width','height']) or approved.get('sha256')!=digest(ROOT/'public'/a['src'].lstrip('/')): raise ValueError('source asset changed')
            questions.append(prepare(q,meta,review,m,extraction_root))
        except (ValueError, KeyError, FileNotFoundError) as e: excluded.append({'id':meta['id'],'reason':str(e)})
    areas=json.loads((ROOT / 'data/taxonomy' / f'{module}.json').read_text())['areas']
    topics={t['id']:a['id'] for a in areas for t in a['topics']}
    # Calibrate to complete 75-mark exams, not the distribution of a filtered pool.
    full=[m for m in manifests if sum(q['total_marks'] for q in m['questions'])==75]
    meta_by_id={q['id']:q for q in published}; empirical=Counter(); area_marks=Counter(); count=0
    for m in full:
        if not all(q['id'] in meta_by_id for q in m['questions']): continue
        for q in m['questions']:
            meta=meta_by_id[q['id']]; empirical[classify(q,meta)['tier']]+=1; area_marks[topics[meta['primaryTopicId']]]+=meta['marks']; count+=1
    catalog={'version':1,'module':module,'targetMarks':75,'minQuestions':6 if unit == 's1' else 8,'maxQuestions':10 if unit == 's1' else 13,'markTolerance':3,
             'historyThreshold':{'attempts':20,'topics':6,'areas':4},'areaByTopic':topics,
             'normalDistribution':{k:v/count for k,v in empirical.items()},
             'areaWeights':{k:v/sum(area_marks.values()) for k,v in area_marks.items()},
             'calibration':{'completePapers':sum(all(q['id'] in meta_by_id for q in m['questions']) for m in full),'questions':count},
             'questions':questions,'excluded':excluded}
    if unit == 's1':
        catalog.update(minAreas=5, minTopics=5, preferredQuestions=7)
    (ROOT / 'data/papers' / f'{unit}-v1.json').write_text(json.dumps(catalog,indent=2)+'\n')
    print('Prepared',len(questions),'excluded',len(excluded),'difficulty',Counter(q['complexity']['tier'] for q in questions),flush=True)
    print('Exclusions:',excluded,flush=True)

if __name__=='__main__': main()
