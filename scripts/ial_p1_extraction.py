"""P1 layout adapters using the existing PDF geometry/export pipeline."""
import re
from collections import defaultdict
from pdf_processing.detection import page_layouts, lines_of, TOTAL
from pdf_processing.extract import load_page


def question_regions(doc):
    pages=page_layouts(doc,load_page)
    anchors=[]
    for p in pages:
        for line in p['lines']:
            first=next(s for s in line['spans'] if s['text'].strip())
            match=re.match(r'^(\d{1,2})\.(?:\s|$)',first['text'].strip())
            if match and .035*p['width'] <= first['bbox'][0] <= .15*p['width'] and 9<=first['size']<=16 and ('bold' in first['font'].lower() or first['flags'] & 16) and p['body'][1]<=line['bbox'][1]<p['body'][3]:
                anchors.append({'number':int(match[1]),'page':p['page'],'y':line['bbox'][1]})
    anchors.sort(key=lambda a:(a['page'],a['y']))
    cover=doc[0].get_text()
    expected=re.search(r'There are\s+(\d+)\s+questions',cover,re.I)
    expected=int(expected[1]) if expected else max((a['number'] for a in anchors),default=0)
    if [a['number'] for a in anchors]!=list(range(1,expected+1)):raise ValueError(f'Question sequence: {anchors}')
    questions=[]
    for i,a in enumerate(anchors):
        nxt=anchors[i+1] if i+1<len(anchors) else {'page':len(pages)+1,'y':0}
        totals=[]
        for p in pages[a['page']-1:nxt['page']]:
            for line in p['lines']:
                pos=(p['page'],line['bbox'][1])
                if (a['page'],a['y'])<=pos<(nxt['page'],nxt['y']):
                    full=TOTAL.search(line['text'])
                    short=re.search(r'\(Total\s+(\d+)\s+marks?\)',line['text'],re.I)
                    if full and int(full[1])==a['number']:totals.append((int(full[2]),p['page'],line['bbox'][3]))
                    elif short:totals.append((int(short[1]),p['page'],line['bbox'][3]))
        if len(totals)!=1: raise ValueError(f'Q{a["number"]}: missing/ambiguous total {totals}')
        marks,endpage,end=totals[0]
        segments=[]
        for pn in range(a['page'],endpage+1):
            p=pages[pn-1];x0,y0,x1,y1=p['body']
            if pn==a['page']:
                y0=max(y0,a['y']-18) # include stacked fractions above the number baseline
            if pn==endpage:y1=min(y1,end+5)
            segments.append({'page':pn,'bbox':[x0,y0,x1,y1]})
        questions.append({'number':a['number'],'total_marks':marks,'segments':segments})
    if sum(q['total_marks'] for q in questions)!=75:raise ValueError('Question marks do not sum to 75')
    return questions,pages


def mark_regions(doc, expected):
    pages=[{'page':i+1,'lines':lines_of(p),'width':p.rect.width,'height':p.rect.height} for i,p in enumerate(doc)]
    anchors=[]
    for p in pages:
        for h in p['lines']:
            if not re.fullmatch(r'Questio(?:n)?(?:\s+Number)?',h['text'],re.I) or h['bbox'][0]>.25*p['width']:continue
            candidates=[]
            for l in p['lines']:
                match=re.match(r'^(\d{1,2})(?:\s*\.|\s*\(|[a-z]|\s*$)',l['text'])
                if match and 1<=int(match[1])<=expected and h['bbox'][0]-10 <= l['bbox'][0] <= h['bbox'][2]+5 and h['bbox'][1]+8 <= l['bbox'][1] <= h['bbox'][3]+110:
                    candidates.append((l['bbox'][1],int(match[1])))
            if candidates:
                y,n=min(candidates)
                anchors.append({'number':n,'page':p['page'],'y':max(0,h['bbox'][1]-5)})
    # Some continuation-format tables omit the repeated column header.
    for p in pages:
        for l in p['lines']:
            m=re.fullmatch(r'(\d{1,2})\.\s*(?:\([a-ziv]+\))?',l['text'],re.I)
            if m and 25<=l['bbox'][0]<=95 and l['bbox'][1]<150 and 1<=int(m[1])<=expected:
                if not any(a['page']==p['page'] and a['number']==int(m[1]) for a in anchors):
                    anchors.append({'number':int(m[1]),'page':p['page'],'y':max(0,l['bbox'][1]-18)})
    anchors.sort(key=lambda a:(a['page'],a['y']))
    if anchors: anchors=[a for a in anchors if (a['page'],a['y']) >= next(((a['page'],a['y']) for a in anchors if a['number']==1),(0,0))]
    distinct=[]
    for a in anchors:
        if not distinct or distinct[-1]['number']!=a['number']:distinct.append(a)
    if [a['number'] for a in distinct]!=list(range(1,expected+1)):raise ValueError(f'MS sequence: {distinct}')
    entries=[]
    for i,a in enumerate(distinct):
        nxt=distinct[i+1] if i+1<len(distinct) else {'page':len(pages)+1,'y':0}
        segments=[]
        for pn in range(a['page'],min(nxt['page'],len(pages))+1):
            p=pages[pn-1]
            # Entire width retains all examiner notes, alternative solutions and diagrams.
            y0=a['y'] if pn==a['page'] else 0
            y1=nxt['y'] if pn==nxt['page'] else p['height']
            if y1<=y0+1:continue
            meaningful=[l for l in p['lines'] if y0<=l['bbox'][1]<y1 and not re.match(r'^(PMT|Pearson|Pure Mathematics – Sample|©|\d+)$',l['text'])]
            if not meaningful:continue
            segments.append({'page':pn,'bbox':[0,y0,p['width'],y1]})
        text='\n'.join(l['text'] for seg in segments for l in pages[seg['page']-1]['lines'] if seg['bbox'][1]<=l['bbox'][1]<seg['bbox'][3])
        totals=set(int(x) for x in re.findall(r'(?m)^\s*\(?(?:Total\s*[:=]?\s*)?(\d{1,2})\s+marks?\)\s*$',text,re.I))
        totals.update(int(x) for x in re.findall(r'(?m)^\s*Total\s*[:=]?\s*(\d{1,2})\s*$',text,re.I))
        entries.append({'number':a['number'],'segments':segments,'totals':sorted(totals),'text':text})
    return entries
