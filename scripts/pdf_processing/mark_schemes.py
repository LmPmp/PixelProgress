"""Attach mark-scheme batches to existing paper manifests without changing questions."""
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import secrets

from detection import contains, intersects
from mark_detection import detect_mark_scheme, document_identity, compare_identity, inspect_entry, question_parts
from papers import atomic_json, run_folder, read_run, source_hash, checked_segments, question_number


def signature(question):
    value={'number':question['number'],'total_marks':question.get('total_marks'),
           'segments':[{'page':s['page'],'bbox':s['bbox']} for s in question['segments']]}
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()


def commit(folder, old, new):
    new['revision']=old['revision']+1
    history=folder/'history';history.mkdir(exist_ok=True)
    atomic_json(history/f'revision-{old["revision"]:04d}.json',old)
    atomic_json(folder/'manifest.json',new)


def check_revision(manifest,data):
    if data.get('revision')!=manifest['revision']:
        raise ValueError('This review changed in another tab. Reload before saving.')


def export_entry(doc,entry,m,folder,export_region):
    entry.pop('export_error',None)
    for s in entry['segments']:s.pop('files',None)
    for s in entry['segments']:
        path,_=export_region(doc,s['page'],s['bbox'],m['dpi'],m['mark_scheme']['source_label'],
                             folder/'mark-schemes'/m['mark_scheme']['batch_id']/'entries'/entry['id'])
        s['files']={kind:(path/name).relative_to(folder).as_posix() for kind,name in
                    {'svg':'crop.svg','png':'crop.png','pdf':'crop.pdf','comparison':'comparison.html'}.items()}


def refresh(m,folder,pages=None,question_layout=None):
    """Revalidate pair links; called after either a question or scheme edit."""
    batch=m.get('mark_scheme')
    if not batch:return
    if pages is None:pages=json.loads((folder/batch['layout_path']).read_text())
    if question_layout is None:question_layout=json.loads((folder/'layout.json').read_text())
    entries=batch['entries'];counts=Counter(e['number'] for e in entries)
    for e in entries:
        inspect_entry(e,pages)
        if counts[e['number']]>1:e['problems'].append('duplicate_mark_scheme_entry_number')
    all_segments=[(e,s) for e in entries for s in e['segments']]
    for i,(e,s) in enumerate(all_segments):
        for other,t in all_segments[i+1:]:
            if s['page']==t['page'] and intersects(s['bbox'],t['bbox']):
                # Shared table strokes under two points are not double entries.
                b,c=s['bbox'],t['bbox']
                if min(b[3],c[3])-max(b[1],c[1])>2 and min(b[2],c[2])-max(b[0],c[0])>2:
                    e['problems'].append('overlapping_mark_scheme_regions')
                    other['problems'].append('overlapping_mark_scheme_regions')
    uncovered=[]
    for p in pages:
        regions=[s['bbox'] for _,s in all_segments if s['page']==p['page']]
        for row in p['rows']:
            if not row.get('is_guidance'):continue
            for l in row['lines']:
                if not any(contains(b,l['bbox'],1) for b in regions):
                    uncovered.append({'page':p['page'],'bbox':l['bbox'],'text':l['text'][:160]})
    assigned=Counter(q.get('mark_scheme',{}).get('entry_id') for q in m['questions'])
    byid={e['id']:e for e in entries}
    qcounts=Counter(q['number'] for q in m['questions'])
    for q in m['questions']:
        link=q.setdefault('mark_scheme',{'entry_id':None,'match_method':'none','verification_status':'unmatched'})
        e=byid.get(link.get('entry_id'))
        problems=list(batch['identity_check']['problems'])
        if qcounts[q['number']]>1:problems.append('duplicate_question_number')
        if not e:
            problems.append('missing_mark_scheme_entry')
            link.update(segments=[],total_marks=None,verification_status='unmatched')
        else:
            problems+=e['problems']
            if assigned[e['id']]>1:problems.append('entry_assigned_to_multiple_questions')
            if q['number']!=e['number']:problems.append(f'question_number_mismatch: Q{q["number"]} vs entry {e["number"]}')
            if q.get('total_marks') is not None and e['total_marks'] is not None and q['total_marks']!=e['total_marks']:
                problems.append(f'mark_total_discrepancy: question {q["total_marks"]}, scheme {e["total_marks"]}')
            elif q.get('total_marks') is None or e['total_marks'] is None:problems.append('mark_total_comparison_unknown')
            expected=question_parts(q,question_layout)
            missing=sorted(set(expected)-set(e['parts']))
            extra=sorted(set(e['parts'])-set(expected))
            if missing:problems.append('missing_subparts: '+', '.join(missing))
            if extra:problems.append('unconfirmed_extra_subparts: '+', '.join(extra))
            if not all('files' in s for s in e['segments']):problems.append('entry_export_incomplete')
            if any(u['page'] in e['original_pages'] for u in uncovered):problems.append('unassigned_guidance_on_entry_page')
            # Store the usable segment paths directly on the question record as
            # well as on the canonical entry, refreshed on every modification.
            link.update(segments=deepcopy(e['segments']),total_marks=e['total_marks'],parts=e['parts'],expected_parts=expected,
                        original_pages=e['original_pages'],entry_number=e['number'])
            if link.get('approved_question_signature') and link['approved_question_signature']!=signature(q):
                link['verification_status']='proposed'
                link.pop('approved_question_signature',None)
                link['approval_invalidated']='Question numbering, marks or geometry changed after approval.'
        link.update(source_label=batch['source_label'],source_sha256=batch['source_sha256'],
                    original_pdf_filename=batch['original_pdf_filename'],identity_verified=batch['identity_check']['verified'],
                    problems=sorted(set(problems)))
        if link.get('verification_status','').startswith('approved') and link.get('approved_diagnostics') != link['problems']:
            link['verification_status']='proposed'
            link.pop('approved_question_signature',None)
            link['approval_invalidated']='Pair diagnostics changed after approval.'
        link['needs_review']=bool(problems) and not link.get('verification_status','').startswith('approved')
        link['confidence']=round(max(.1,.96-.12*len(set(problems))),2)
    qnumbers={q['number'] for q in m['questions']}
    missing_numbers=sorted({q['number'] for q in m['questions'] if not byid.get(q['mark_scheme'].get('entry_id'))})
    discrepancies=[q['number'] for q in m['questions'] if any('mark_total_discrepancy' in p for p in q['mark_scheme']['problems'])]
    batch['validation']={'missing_entry_numbers':missing_numbers,'duplicate_entry_numbers':sorted(n for n,c in counts.items() if c>1),
                         'unmatched_entry_ids':[e['id'] for e in entries if not assigned[e['id']]],
                         'uncovered_guidance':uncovered,'mark_discrepancy_questions':discrepancies}
    links=[q['mark_scheme'] for q in m['questions']]
    batch['summary']={'total_questions':len(links),
                      'with_extracted_mark_schemes':sum(bool(l.get('segments')) and all('files' in s for s in l['segments']) for l in links),
                      'automatically_matched':sum(l.get('match_method')=='automatic_identity_and_number' and l['identity_verified'] and bool(l.get('entry_id')) and not any('number_mismatch' in p or 'duplicate' in p or 'multiple_questions' in p for p in l['problems']) for l in links),
                      'requiring_manual_review':sum(l['needs_review'] for l in links),
                      'pending_approval':sum(not l.get('verification_status','').startswith('approved') for l in links),
                      'approved':sum(l.get('verification_status','').startswith('approved') for l in links),
                      'missing_entries':len(missing_numbers),'mark_discrepancies':len(discrepancies)}


def extract_and_pair(ms_source,qp_source,data,root,open_source,load_page,export_region):
    old=read_run(root,data['run']);check_revision(old,data)
    if old['source_label']!=qp_source[0] or source_hash(qp_source)!=old['source_sha256']:
        raise ValueError('Question-paper source has changed or is unavailable.')
    m=deepcopy(old);folder=run_folder(root,data['run'])
    with open_source(qp_source) as qp:
        qp_identity=document_identity(qp)
    with open_source(ms_source) as doc:
        result=detect_mark_scheme(doc,load_page);pages=result.pop('pages')
        digest=source_hash(ms_source);batch_id=secrets.token_hex(8)
        m['mark_scheme']={'schema_version':1,'batch_id':batch_id,'source_label':ms_source[0],
                          'original_pdf_filename':ms_source[0].split(' / ')[-1], 'source_sha256':digest,
                          'created_at':datetime.now(timezone.utc).isoformat(),
                          'identity_check':compare_identity(qp_identity,result['identity'],m['metadata']),
                          'layout_path':f'mark-schemes/{batch_id}/layout.json',
                          'pages':[{'page':p['page'],'width':p['width'],'height':p['height']} for p in pages],**result}
        for e in result['entries']:
            e['id']=f'ms-{digest[:10]}-{e["number"]}-{secrets.token_hex(3)}'
            try:export_entry(doc,e,m,folder,export_region)
            except Exception as exc:e['export_error']=str(exc)
        numbers=Counter(q['number'] for q in m['questions'])
        for q in m['questions']:
            options=[e for e in result['entries'] if e['number']==q['number']]
            e=options[0] if len(options)==1 else None
            automatic=e and numbers[q['number']]==1 and m['mark_scheme']['identity_check']['verified'] and 'possible_duplicate_entry' not in e['detection_problems']
            q['mark_scheme']={'entry_id':e['id'] if e else None,
                              'match_method':'automatic_identity_and_number' if automatic else 'suggested' if e else 'none',
                              'verification_status':'proposed' if e else 'unmatched'}
        cache=folder/m['mark_scheme']['layout_path'];cache.parent.mkdir(parents=True,exist_ok=True)
        atomic_json(cache,pages)
        refresh(m,folder,pages)
    commit(folder,old,m)
    return m


def edit_pair(ms_source,qp_source,data,root,open_source,export_region):
    old=read_run(root,data['run']);check_revision(old,data)
    m=deepcopy(old);folder=run_folder(root,data['run']);batch=m.get('mark_scheme')
    if not batch:raise ValueError('Extract a mark scheme first.')
    if qp_source[0]!=m['source_label'] or source_hash(qp_source)!=m['source_sha256']:
        raise ValueError('Question-paper source has changed or is unavailable.')
    if ms_source[0]!=batch['source_label'] or source_hash(ms_source)!=batch['source_sha256']:
        raise ValueError('Mark-scheme source changed. Extract a new batch.')
    q=next((q for q in m['questions'] if q['id']==data.get('id')),None)
    if q is None:raise ValueError('Unknown question.')
    pages=json.loads((folder/batch['layout_path']).read_text())
    link=q['mark_scheme'];action=data['action'];changed=[]
    entry=next((e for e in batch['entries'] if e['id']==link.get('entry_id')),None)
    if action=='assign':
        target=data.get('entry_id')
        if target is not None and not any(e['id']==target for e in batch['entries']):raise ValueError('Unknown mark-scheme entry.')
        q['mark_scheme']={'entry_id':target,'match_method':'manual','verification_status':'proposed' if target else 'unmatched'}
    elif action=='add':
        entry={'id':'ms-manual-'+secrets.token_hex(6),'number':question_number(data['number']),
               'segments':checked_segments(data['segments'],pages),'detection_problems':[],'occurrences':[],'edited':True}
        batch['entries'].append(entry);changed=[entry]
        q['mark_scheme']={'entry_id':entry['id'],'match_method':'manual','verification_status':'proposed'}
    elif entry is None:raise ValueError('Assign or create a mark-scheme entry first.')
    elif action=='save':
        entry['segments']=checked_segments(data['segments'],pages)
        entry['number']=question_number(data['number']);entry['edited']=True;changed=[entry]
    elif action=='approve':
        refresh(m,folder,pages)
        if not all('files' in s for s in entry['segments']):raise ValueError('Export the entry successfully before approval.')
        note=str(data.get('note','')).strip()[:2000]
        if (not batch['identity_check']['verified'] or entry['number']!=q['number']) and not note:
            raise ValueError('Identity or question number is inconsistent. Correct the assignment or supply an explicit manual verification note.')
        link['verification_status']='approved' if batch['identity_check']['verified'] and entry['number']==q['number'] else 'approved_with_override'
        link['approved_question_signature']=signature(q);link['approval_note']=note
        link['approved_diagnostics']=list(link['problems'])
        link['approved_at']=datetime.now(timezone.utc).isoformat()
        link.pop('approval_invalidated',None)
    elif action=='reopen':
        link['verification_status']='proposed';link.pop('approved_question_signature',None)
    else:raise ValueError('Unknown mark-scheme action.')
    if changed:
        with open_source(ms_source) as doc:
            for e in changed:
                export_entry(doc,e,m,folder,export_region)
                for affected in m['questions']:
                    l=affected.get('mark_scheme',{})
                    if l.get('entry_id')==e['id']:
                        l['verification_status']='proposed';l.pop('approved_question_signature',None)
    refresh(m,folder,pages);commit(folder,old,m)
    return m
