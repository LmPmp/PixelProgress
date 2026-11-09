"""Layout-based Edexcel question detection. No OCR, reconstruction or network calls."""
from collections import Counter
import re
import statistics

import pymupdf as fitz

TOTAL = re.compile(r'Total\s+for\s+Question\s+(\d+)\s+is\s+(\d+)\s+marks?', re.I)
FURNITURE = re.compile(r'Turn over|DO NOT WRITE|BLANK PAGE|©|Pearson Education|TOTAL FOR PAPER|TOTAL MARKS|\*P\d', re.I)
NUMBER_WORDS = dict(zip('ONE TWO THREE FOUR FIVE SIX SEVEN EIGHT NINE TEN ELEVEN TWELVE THIRTEEN FOURTEEN FIFTEEN SIXTEEN SEVENTEEN EIGHTEEN NINETEEN'.split(), range(1, 20)))
NUMBER_WORDS.update(TWENTY=20, THIRTY=30, FORTY=40, FIFTY=50)


def lines_of(page):
    return [{'text': ''.join(s['text'] for s in line['spans']).strip(),
             'bbox': list(line['bbox']), 'spans': line['spans']}
            for block in page.get_text('dict', flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks']
            for line in block.get('lines', []) if any(s['text'].strip() for s in line['spans'])]


def metadata(filename, pages):
    cover = '\n'.join(l['text'] for l in pages[0]['lines']) if pages else ''
    code = re.search(r'4MA1\s*[/_-]\s*([12][HF]R?)', cover, re.I)
    if not code:
        code = re.search(r'(?:paper[-_ ]*)?([12][HF]R?)(?=[^A-Za-z]|$)', filename, re.I)
    date = re.search(r'(20\d{2})[-_ ]+(Jan(?:uary)?|Jun(?:e)?|May|Nov(?:ember)?|Oct(?:ober)?)', filename, re.I)
    if not date:
        reverse = re.search(r'(January|June|May|November|October)\s+(20\d{2})', cover, re.I)
        year, month = (int(reverse[2]), reverse[1]) if reverse else (None, None)
    else:
        year, month = int(date[1]), date[2]
    month = {'jan': 'January', 'jun': 'June', 'may': 'May', 'nov': 'November', 'oct': 'October'}.get((month or '')[:3].lower())
    text = ' '.join(l['text'] for p in pages[:4] for l in p['lines'])
    expected = re.search(r'Answer\s+ALL\s+([A-Z\s-]+?|\d+)\s+questions', text, re.I)
    count = None
    if expected:
        value = expected[1].strip().upper()
        words = value.replace('-', ' ').split()
        if value.isdigit():
            count = int(value)
        elif all(w in NUMBER_WORDS for w in words):
            count = sum(NUMBER_WORDS[w] for w in words)
    marks = re.search(r'total mark[s]? for this paper is\s+(\d+)', cover, re.I)
    return {'original_pdf_filename': filename.split(' / ')[-1], 'series': month, 'year': year,
            'paper_code': '4MA1' if '4MA1' in cover or code else None,
            'variant': code[1].upper() if code else None, 'expected_questions': count,
            'expected_total_marks': int(marks[1]) if marks else None,
            'metadata_evidence': 'Cover text and source filename; unknown fields remain null.'}


def page_layouts(doc, load_page):
    pages = []
    for number in range(1, len(doc) + 1):
        page = load_page(doc, number)
        lines = lines_of(page)
        w, h = page.rect.width, page.rect.height
        # Conservative Edexcel body, widened to include answers and diagrams.
        body = [w * .05, h * .045, w * .95, h * .94]
        furniture = []
        for line in lines:
            box = line['bbox']
            barcode = any('barcode' in s['font'].lower() for s in line['spans'])
            if FURNITURE.search(line['text']) or barcode or (box[1] > h * .94 and line['text'].isdigit()):
                furniture.append(line)
                if box[1] > h * .9:
                    body[3] = min(body[3], box[1] - 3)
        raw_drawings = page.get_drawings()
        frames = [d for d in raw_drawings if d['type'] == 's'
                  and d['rect'].x0 < w*.08 and d['rect'].x1 > w*.92
                  and d['rect'].y0 < h*.07 and d['rect'].y1 > h*.92]
        for frame in frames:
            r, inset = frame['rect'], (frame.get('width') or 1)/2 + 1
            body = [max(body[0],r.x0+inset), max(body[1],r.y0+inset),
                    min(body[2],r.x1-inset), min(body[3],r.y1-inset)]
        drawings = []
        for drawing in raw_drawings:
            r = drawing['rect']
            # Discard page frames and printing furniture, not question geometry.
            if drawing in frames or r.x1 < body[0] or r.x0 > body[2] or r.y1 < body[1] or r.y0 > body[3]:
                continue
            pad = max(.3, (drawing.get('width') or 0) / 2)
            drawings.append([r.x0-pad, r.y0-pad, r.x1+pad, r.y1+pad])
        images = [list(i['bbox']) for i in page.get_image_info()]
        pages.append({'page': number, 'width': w, 'height': h, 'body': body, 'lines': lines,
                      'furniture': furniture, 'drawings': drawings, 'images': images})
    # Repeated text at the top/bottom of >=3 pages is another furniture cue.
    repeats = Counter(l['text'] for p in pages for l in p['lines']
                      if l['bbox'][3] < p['height'] * .07 or l['bbox'][1] > p['height'] * .94)
    for p in pages:
        for l in p['lines']:
            if repeats[l['text']] >= 3 and l['bbox'][3] < p['height'] * .07:
                p['furniture'].append(l)
                p['body'][1] = max(p['body'][1], l['bbox'][3] + 3)
    return pages


def detect(doc, filename, load_page):
    pages = page_layouts(doc, load_page)
    info = metadata(filename, pages)
    totals, candidates = [], []
    for p in pages:
        for line in p['lines']:
            match = TOTAL.search(line['text'])
            if match:
                totals.append({'number': int(match[1]), 'marks': int(match[2]), 'page': p['page'], 'bbox': line['bbox']})
    for p in pages:
        for line in p['lines']:
            # A question number is the first substantive span, near the left
            # margin, with body-sized bold type. A regex alone is insufficient.
            spans = [s for s in line['spans'] if s['text'].strip()]
            first = spans[0]
            match = re.match(r'^(\d{1,2})(?:\s|[.)](?:\s|$)|$)', first['text'].strip())
            if not match or line in p['furniture']:
                continue
            x, y, _, bottom = first['bbox']
            if not (p['width'] * .035 <= x <= p['width'] * .14 and p['body'][1] <= y < p['body'][3]):
                continue
            bold = bool(first['flags'] & 16) or 'bold' in first['font'].lower()
            if not (9 <= first['size'] <= 16):
                continue
            # Non-bold markers are retained only as uncertain candidates when
            # supported by a matching total and a text-bearing line.
            if not bold and not (len(line['text']) > 8 and any(t['number'] == int(match[1]) for t in totals)):
                continue
            candidates.append({'number': int(match[1]), 'page': p['page'], 'x': x,
                               'y': min(y, line['bbox'][1]), 'bold': bold, 'bbox': first['bbox']})
    # Learn the question-number gutter from candidates with matching totals.
    supported = [c['x'] for c in candidates if any(t['number'] == c['number'] and t['page'] >= c['page'] for t in totals)]
    gutter = statistics.median(supported or [c['x'] for c in candidates] or [42.5])
    anchors = [c for c in candidates if abs(c['x'] - gutter) <= 5]
    anchors.sort(key=lambda a: (a['page'], a['y']))
    questions = []
    for index, anchor in enumerate(anchors):
        start = (anchor['page'], anchor['y'])
        next_start = (anchors[index+1]['page'], anchors[index+1]['y']) if index+1 < len(anchors) else (len(pages)+1, 0)
        endings = [t for t in totals if t['number'] == anchor['number'] and start < (t['page'], t['bbox'][1]) < next_start]
        ending = endings[0] if len(endings) == 1 else None
        problems = []
        if not ending:
            problems.append('missing_or_ambiguous_total: end inferred from next question or page body')
        if not anchor['bold']:
            problems.append('weak_number_typography')
        end_page = ending['page'] if ending else min(next_start[0], len(pages))
        segments = []
        for number in range(anchor['page'], end_page + 1):
            p = pages[number-1]
            x0, y0, x1, y1 = p['body']
            if number == anchor['page']:
                y0 = max(y0, anchor['y'] - 4)
                # Superscripts and stacked fractions may sit above the number's
                # baseline. Include nearby small glyphs without clipping the
                # preceding full-width paper instructions into Q1.
                above = [l['bbox'][1] for l in p['lines']
                         if anchor['y']-18 <= l['bbox'][1] < anchor['y']
                         and l['bbox'][2]-l['bbox'][0] < 70 and l['bbox'][3]-l['bbox'][1] < 28]
                if above:
                    y0 = max(p['body'][1], min(y0, min(above)-3))
            if ending and number == end_page:
                y1 = min(y1, ending['bbox'][3] + 5)
            elif number == next_start[0]:
                y1 = min(y1, next_start[1] - 12)
            if y1 > y0 + 1:
                segments.append({'page': number, 'bbox': [round(v, 3) for v in (x0,y0,x1,y1)]})
        questions.append({'number': anchor['number'], 'segments': segments,
                          'total_marks': ending['marks'] if ending else None,
                          'detection_problems': problems, 'detection_evidence': {'start': anchor, 'end': ending},
                          'reviewed': False, 'edited': False})
    return {'metadata': info, 'questions': questions, 'pages': pages,
            'unmatched_totals': [t for t in totals if not any(q['number'] == t['number'] for q in questions)],
            'rejected_candidates': [c for c in candidates if c not in anchors]}


def intersects(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def contains(outer, inner, tolerance=1):
    return all((inner[0] >= outer[0]-tolerance, inner[1] >= outer[1]-tolerance,
                inner[2] <= outer[2]+tolerance, inner[3] <= outer[3]+tolerance))


def validate(manifest, pages):
    """Recompute diagnostics from current segments, including after manual edits."""
    questions = manifest['questions']
    numbers = [q['number'] for q in questions]
    expected = manifest['metadata'].get('expected_questions')
    missing = sorted(set(range(1, (expected or max(numbers, default=0))+1)) - set(numbers))
    paper_problems = []
    if not questions:
        paper_problems.append('no_questions_detected: scanned or unsupported layout; use manual review to add regions')
    if manifest.get('unmatched_totals'):
        paper_problems.append('unmatched_question_totals: question starts may have been missed; see manifest evidence')
    if missing:
        paper_problems.append(f'missing_question_numbers: {missing}')
    if expected and len(questions) != expected:
        paper_problems.append(f'question_count_mismatch: expected {expected}, found {len(questions)}')
    if numbers != sorted(numbers):
        paper_problems.append('question_numbers_out_of_order')
    for q in questions:
        q['problems'] = list(q.get('detection_problems', [])) if not q.get('edited') else []
        if any(abs(q['number']-n) == 1 for n in missing):
            q['problems'].append('adjacent_question_number_missing')
        if numbers.count(q['number']) > 1:
            q['problems'].append('duplicate_question_number')
        if len({s['page'] for s in q['segments']}) > 1:
            q['problems'].append('multi_page_question: inspect continuation and segment order')
        if q['segments'] != sorted(q['segments'], key=lambda s: (s['page'], s['bbox'][1])):
            q['problems'].append('segments_out_of_reading_order')
        marks = []
        for s in q['segments']:
            p, box = pages[s['page']-1], s['bbox']
            text = [l for l in p['lines'] if intersects(l['bbox'], box)]
            if not text and not any(intersects(b, box) for b in p['drawings'] + p['images']):
                q['problems'].append(f"empty_region: page {s['page']}")
            if any(intersects(l['bbox'], box) for l in p['furniture']):
                q['problems'].append(f"header_or_footer_included: page {s['page']}")
            for line in text:
                match = TOTAL.search(line['text'])
                if match:
                    if int(match[1]) == q['number']:
                        marks.append(int(match[2]))
                    else:
                        q['problems'].append(f"another_question_total_included: Q{match[1]}")
            content = [l['bbox'] for l in text if l not in p['furniture']] + [b for b in p['drawings']+p['images'] if intersects(b,box)]
            if any(not contains(box, b) for b in content):
                q['problems'].append(f"content_crosses_crop_boundary: page {s['page']}")
        q['total_marks'] = marks[0] if len(marks) == 1 else None
        if q['total_marks'] is None:
            q['problems'].append('total_marks_unconfirmed')
        if q.get('export_error'):
            q['problems'].append('export_failed: ' + q['export_error'])
    all_segments = [(q, s) for q in questions for s in q['segments']]
    for i, (q, s) in enumerate(all_segments):
        for other, t in all_segments[i+1:]:
            if s['page'] == t['page'] and intersects(s['bbox'], t['bbox']):
                q['problems'].append(f"overlap: Q{other['number']} page {s['page']}")
                other['problems'].append(f"overlap: Q{q['number']} page {s['page']}")
    # Audit unassigned body content from first detected question to last. Store
    # evidence boxes for the review UI, not just a reassuring aggregate score.
    uncovered = []
    if all_segments:
        first_page = min(s['page'] for _,s in all_segments)
        last_page = max(s['page'] for _,s in all_segments)
        for p in pages[first_page-1:last_page]:
            regions = [s['bbox'] for _,s in all_segments if s['page'] == p['page']]
            objects = [('text', l['bbox'], l['text']) for l in p['lines'] if l not in p['furniture']]
            objects += [('graphic', b, '') for b in p['drawings'] + p['images']]
            for kind, b, text in objects:
                if not contains(p['body'], b) or any(contains(r, b) for r in regions):
                    continue
                # General instructions before the first question are shared
                # paper instructions, retained separately in the manifest.
                if p['page'] == first_page and regions and b[3] <= min(r[1] for r in regions):
                    continue
                uncovered.append({'page': p['page'], 'bbox': b, 'kind': kind, 'text': text[:160]})
        if uncovered:
            paper_problems.append(f'unassigned_or_partially_excluded_content: {len(uncovered)} objects (see evidence)')
            affected = {u['page'] for u in uncovered}
            for q in questions:
                if affected.intersection(s['page'] for s in q['segments']):
                    q['problems'].append('unassigned_content_on_question_page')
    expected_marks = manifest['metadata'].get('expected_total_marks')
    if expected_marks and (any(q['total_marks'] is None for q in questions) or sum(q['total_marks'] or 0 for q in questions) != expected_marks):
        paper_problems.append('paper_total_marks_mismatch_or_unknown')
    for q in questions:
        q['problems'] = sorted(set(q['problems']))
        q['confidence'] = round(max(.2, .95 - .12 * len(q['problems'])), 2)
        q['confidence_method'] = 'Heuristic evidence score, not a calibrated probability or fidelity guarantee.'
        q['needs_review'] = bool(q['problems']) and not q.get('reviewed', False)
        q['original_pages'] = sorted({s['page'] for s in q['segments']})
    manifest['validation'] = {'problems': paper_problems, 'missing_numbers': missing, 'uncovered_content': uncovered}
    manifest['summary'] = {'detected': manifest.get('detected_count', len(questions)), 'current_questions': len(questions),
                           'successfully_extracted': sum(bool(q['segments']) and all('files' in s for s in q['segments']) and not q.get('export_error') for q in questions),
                           'flagged_for_review': sum(q['needs_review'] for q in questions),
                           'multi_page_questions': sum(len(q['original_pages']) > 1 for q in questions)}
