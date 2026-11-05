"""Ruled-table mark-scheme detection and document identity evidence."""
import re
from collections import Counter

import pymupdf as fitz

from detection import lines_of, contains, intersects

TOTAL = re.compile(r'\bTotal\s*[:=]?\s*(\d{1,2})\s*marks?\b', re.I)
ALTERNATIVE = re.compile(r'\bALT\b|alternative\s+(?:method|solution)', re.I)
FIELDS = ('qualification', 'variant', 'year', 'series')


def document_identity(doc):
    # Deliberately never reads a filename. QP dates can be absent; a shared QP
    # log number in the MS is then independent evidence linking the documents.
    text = '\n'.join(doc[i].get_text() for i in range(min(3, len(doc))))
    codes = set(re.findall(r'\b4MA1\b', text, re.I))
    variants = set(v.upper() for v in re.findall(r'\b4MA1\s*[/_]\s*([12][HF]R?)\b|\bPaper\s+([12][HF]R?)\b', text, re.I) for v in v if v)
    dates = re.findall(r'\b(January|June|May|November|October)\s+(20\d{2})\b', text, re.I)
    years, series = {int(y) for _,y in dates}, {s.title() for s,_ in dates}
    refs = sorted(set(re.findall(r'\bP\d{5,}[A-Z]{1,3}\b', text)))
    values = {'qualification': {c.upper() for c in codes}, 'variant': variants, 'year': years, 'series': series}
    return {**{k: next(iter(v)) if len(v)==1 else None for k,v in values.items()},
            'conflicting_fields': [k for k,v in values.items() if len(v)>1],
            'question_paper_log_numbers': refs,
            'is_mark_scheme': bool(re.search(r'Mark Scheme\s*\(Results\)', text, re.I)),
            'evidence': [{'page':i+1,'text':doc[i].get_text()[:7000]} for i in range(min(2,len(doc)))]}


def compare_identity(qp, ms, metadata):
    problems = []
    shared = sorted(set(qp['question_paper_log_numbers']) & set(ms['question_paper_log_numbers']))
    if qp['conflicting_fields'] or ms['conflicting_fields']:
        problems.append('conflicting_document_identity_fields')
    if not ms['is_mark_scheme']:
        problems.append('mark_scheme_document_type_unconfirmed')
    for field in ('qualification','variant'):
        if not qp[field] or not ms[field]:
            problems.append(f'identity_unknown: {field}')
        elif qp[field] != ms[field]:
            problems.append(f'identity_mismatch: {field} ({qp[field]} vs {ms[field]})')
    for field in ('year','series'):
        if qp[field] and ms[field]:
            if qp[field] != ms[field]:
                problems.append(f'identity_mismatch: {field} ({qp[field]} vs {ms[field]})')
        elif not (shared and ms[field]):
            problems.append(f'identity_unknown: {field}; no independent document linkage')
        # Existing filename-derived metadata is a secondary consistency check,
        # never the evidence that makes an otherwise uncertain pair automatic.
        if metadata.get(field) and ms[field] and metadata[field] != ms[field]:
            problems.append(f'existing_metadata_conflict: {field}')
    if qp['question_paper_log_numbers'] and ms['question_paper_log_numbers'] and not shared:
        problems.append('question_paper_log_number_mismatch')
    return {'verified': not problems, 'problems': problems, 'shared_question_paper_logs': shared,
            'method': 'Document qualification/variant and date; shared question-paper log bridges a missing QP date. Filenames alone never establish a match.',
            'question_paper': qp, 'mark_scheme': ms}


def table_rules(page):
    horizontal, vertical = [], []
    for drawing in page.get_drawings():
        # Inspect primitive geometry so compound table paths also work.
        for item in drawing['items']:
            if item[0] == 're':
                r = fitz.Rect(item[1])
                if r.height <= 1.5 and r.width >= 8:
                    horizontal.append(list(r))
                elif r.width <= 1.5 and r.height >= 3:
                    vertical.append(list(r))
                elif drawing['type'] in ('s','fs') and r.width > 20 and r.height > 10:
                    horizontal.extend([[r.x0,r.y0,r.x1,r.y0],[r.x0,r.y1,r.x1,r.y1]])
                    vertical.extend([[r.x0,r.y0,r.x0,r.y1],[r.x1,r.y0,r.x1,r.y1]])
            elif item[0] == 'l':
                a,b = item[1:3]
                if abs(a.y-b.y)<.8 and abs(a.x-b.x)>=8:
                    horizontal.append([min(a.x,b.x),min(a.y,b.y),max(a.x,b.x),max(a.y,b.y)])
                elif abs(a.x-b.x)<.8 and abs(a.y-b.y)>=3:
                    vertical.append([min(a.x,b.x),min(a.y,b.y),max(a.x,b.x),max(a.y,b.y)])
    groups = []
    for r in sorted(horizontal,key=lambda r:r[1]):
        if groups and abs(r[1]-groups[-1][0][1])<1.5:
            groups[-1].append(r)
        else:
            groups.append([r])
    rules=[]
    for group in groups:
        # PDF table rows commonly comprise one filled thin rectangle per cell.
        runs=[]
        for r in sorted(group):
            if runs and r[0]<=max(v[2] for v in runs[-1])+2:
                runs[-1].append(r)
            else:
                runs.append([r])
        for run in runs:
            x0,x1=min(r[0] for r in run),max(r[2] for r in run)
            if x1-x0 < page.rect.width*.5:
                continue
            rules.append({'x0':x0,'x1':x1,'y0':min(r[1] for r in run),'y1':max(r[3] for r in run),
                          'dividers':sorted({r[2] for r in run if x0+15<r[2]<x1-15})})
    # Merged Notes cells omit internal horizontal rules. Extend each partial
    # rule to the table's continuous outside vertical edges before row grouping.
    for rule in rules:
        crossing=[v for v in vertical if v[1]-1 <= rule['y0'] <= v[3]+1]
        left=[v[0] for v in crossing if abs(v[0]-rule['x0'])<2]
        right=[v[0] for v in crossing if v[0]>=rule['x1']-2]
        if left:rule['x0']=min(left)
        if right:rule['x1']=max(right)
    return rules,vertical


def table_layout(page, number):
    lines=lines_of(page)
    words=[list(w[:5]) for w in page.get_text('words')]
    rules,vertical=table_rules(page)
    rows=[]
    for top,bottom in zip(rules,rules[1:]):
        if abs(top['x0']-bottom['x0'])>3 or abs(top['x1']-bottom['x1'])>3:
            continue
        mid=(top['y1']+bottom['y0'])/2
        sides=[v for v in vertical if v[1]-1<=mid<=v[3]+1]
        if not any(abs(v[0]-top['x0'])<2 for v in sides) or not any(abs(v[0]-top['x1'])<2 for v in sides):
            continue  # Gap between separate tables is not a row.
        dividers=top['dividers']+[v[0] for v in sides if v[0]>top['x0']+15]
        qright=min(dividers,default=top['x0']+45)
        box=[top['x0'],top['y0'],top['x1'],bottom['y1']]
        rowlines=[l for l in lines if box[0]-1<=l['bbox'][0]<=box[2] and box[1]-1<=(l['bbox'][1]+l['bbox'][3])/2<=box[3]+1]
        qwords=[w for w in words if box[0]<=w[0] and w[2]<=qright+1 and box[1]<=(w[1]+w[3])/2<=box[3]]
        numbers=[int(w[4]) for w in qwords if re.fullmatch(r'\d{1,2}',w[4])]
        header=any(w[4].lower() in ('q','question') for w in qwords) and any(re.search(r'\b(?:Answer|Mark|Working|Notes)\b',l['text'],re.I) for l in rowlines)
        rows.append({'bbox':box,'qright':qright,'number':numbers[0] if len(numbers)==1 else None,
                     'number_candidates':numbers,'header':header,'text':'\n'.join(l['text'] for l in rowlines),
                     'lines':rowlines})
    # Avoid treating introductory prose with incidental rules as question data.
    table_evidence=any(r['header'] or TOTAL.search(r['text']) or re.search(r'\b[ MAB][123]\b',r['text']) for r in rows)
    graphics=[]
    for d in page.get_drawings():
        r=d['rect'];pad=max(.25,(d.get('width') or 0)/2)
        graphics.append([r.x0-pad,r.y0-pad,r.x1+pad,r.y1+pad])
    graphics.extend(list(i['bbox']) for i in page.get_image_info())
    return {'page':number,'width':page.rect.width,'height':page.rect.height,'lines':lines,'graphics':graphics,
            'rows':rows if table_evidence else [],'table_evidence':table_evidence}


def parts_from_texts(texts):
    parts=set();parent=None
    for text in texts:
        text=re.sub(r'^\d{1,2}\s+','',text.strip())
        labels=re.match(r'^(?:\([a-z]+\)\s*)+',text,re.I)
        if not labels:
            continue
        for label in re.findall(r'\(([a-z]+)\)',labels[0].lower()):
            if label in ('i','ii','iii','iv','v','vi') and parent:
                parts.add(parent+'.'+label)
            else:
                parent=label;parts.add(label)
    return sorted(parts)


def detect_mark_scheme(doc, load_page):
    identity=document_identity(doc)
    pages=[table_layout(load_page(doc,n),n) for n in range(1,len(doc)+1)]
    entries=[];active=None;pending_header=None;ignored=[]
    for page in pages:
        for row in page['rows']:
            if row['header']:
                pending_header=(page['page'],row['bbox'][1]);continue
            n=row['number']
            if n is not None:
                alt=bool(ALTERNATIVE.search(row['text']))
                if active is None or active['number']!=n:
                    active={'number':n,'segments':[],'detection_problems':[],'occurrences':[]}
                    entries.append(active)
                elif active['occurrences']:
                    active['detection_problems'].append('repeated_question_number: alternative or continuation; inspect grouping')
                    # Without ALT/continuation cues, a repeated completed entry
                    # is ambiguous even though it remains reviewable together.
                    if active.get('ended') and not alt and not re.search(r'continu',row['text'],re.I):
                        active['detection_problems'].append('possible_duplicate_entry')
                active['occurrences'].append({'page':page['page'],'bbox':row['bbox'],'alternative':alt})
                active['ended']=False
            if active is None:
                ignored.append({'page':page['page'],'text':row['text']});continue
            if not row['text'].strip():
                continue
            row['is_guidance']=True
            box=row['bbox'][:]
            pending_header=None
            # Keep each contiguous page region, including all working/notes and
            # alternatives, rather than stopping at the first Total row.
            segments=active['segments']
            if segments and segments[-1]['page']==page['page'] and box[1]-segments[-1]['bbox'][3]<45:
                previous=segments[-1]['bbox'];previous[:]=[min(previous[0],box[0]),min(previous[1],box[1]),max(previous[2],box[2]),max(previous[3],box[3])]
            else:
                segments.append({'page':page['page'],'bbox':box})
            if TOTAL.search(row['text']):active['ended']=True
    for entry in entries:
        entry.pop('ended',None)
        for s in entry['segments']:
            p=pages[s['page']-1]
            # Include table strokes, not just the interior. Keep <1pt padding so
            # neighbouring table rows remain separate.
            b=s['bbox']
            inside=[l['bbox'] for l in p['lines'] if b[0]<=(l['bbox'][0]+l['bbox'][2])/2<=b[2]
                    and b[1]<=(l['bbox'][1]+l['bbox'][3])/2<=b[3]]
            if inside:
                b=[min(b[0],min(r[0] for r in inside)),min(b[1],min(r[1] for r in inside)-.5),
                   max(b[2],max(r[2] for r in inside)),max(b[3],max(r[3] for r in inside)+.5)]
            s['bbox']=[max(0,b[0]-.7),max(0,b[1]-.7),min(p['width'],b[2]+.7),min(p['height'],b[3]+.7)]
    return {'identity':identity,'entries':entries,'pages':pages,'general_table_instructions':ignored,
            'limitations':['Ruled tables with readable text only; no OCR.', 'Totals come only from explicit Total N marks rows; repeated equal alternative totals are not added.']}


def inspect_entry(entry,pages):
    texts=[];part_texts=[];problems=list(entry.get('detection_problems',[]))
    totals=[];uncovered=[]
    for s in entry['segments']:
        p=pages[s['page']-1];box=s['bbox']
        lines=[l for l in p['lines'] if intersects(l['bbox'],box)]
        texts.extend(l['text'] for l in lines)
        if not lines:problems.append(f'empty_entry_segment: page {s["page"]}')
        if any(not contains(box,l['bbox'],.8) for l in lines):
            problems.append(f'marking_text_crosses_boundary: page {s["page"]}')
        # Ignore table strokes that extend beyond a horizontal cut; inspect other
        # graphics and record any cut through text, diagrams or raster objects.
        for b in p['graphics']:
            if min(b[2],box[2])-max(b[0],box[0])>1 and min(b[3],box[3])-max(b[1],box[1])>1 and b[2]-b[0]>3 and b[3]-b[1]>3 and not contains(box,b,1):
                problems.append(f'graphic_crosses_boundary: page {s["page"]}')
        for row in p['rows']:
            if min(row['bbox'][3],box[3])-max(row['bbox'][1],box[1])<3:continue
            for l in row['lines']:
                if not intersects(l['bbox'],box):
                    uncovered.append({'page':s['page'],'bbox':l['bbox'],'text':l['text'][:120]})
                # Parts occur in the narrow cell just to the right of Q; don't
                # mistake parenthetical references in examiner notes for parts.
                if l['bbox'][0]<row['qright']+65 and intersects(l['bbox'],box):
                    part_texts.append(l['text'])
            if row['number'] is not None and row['number']!=entry['number']:
                problems.append(f'other_question_in_region: {row["number"]}')
        if box[1]<p['height']*.025 or box[3]>p['height']*.92:
            problems.append(f'near_page_boundary: page {s["page"]}; inspect guidance and furniture')
    totals=[int(m[1]) for t in texts for m in TOTAL.finditer(t)]
    distinct=set(totals)
    if len(distinct)!=1:problems.append('total_marks_unknown' if not distinct else 'conflicting_explicit_totals')
    if uncovered:problems.append('table_row_content_excluded')
    if len({s['page'] for s in entry['segments']})>1:problems.append('multi_page_mark_scheme')
    if any(ALTERNATIVE.search(t) for t in texts):problems.append('alternative_solution: inspect all alternatives')
    if entry.get('export_error'):problems.append('export_failed: '+entry['export_error'])
    entry.update(total_marks=next(iter(distinct)) if len(distinct)==1 else None,
                 explicit_totals=totals,parts=parts_from_texts(part_texts),problems=sorted(set(problems)),
                 uncovered_content=uncovered,original_pages=sorted({s['page'] for s in entry['segments']}))


def question_parts(question,layout):
    texts=[]
    for s in question['segments']:
        for l in layout[s['page']-1]['lines']:
            if intersects(l['bbox'],s['bbox']) and l['bbox'][0] <= layout[s['page']-1]['width']*.2:
                texts.append(l['text'])
    return parts_from_texts(texts)
