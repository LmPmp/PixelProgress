"""Manifest persistence and incremental question editing/export operations."""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import secrets
import zipfile

from detection import detect, validate


def source_hash(source):
    _, path, member = source
    if member:
        with zipfile.ZipFile(path) as z:
            return hashlib.sha256(z.read(member)).hexdigest()
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_json(path, value):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding='utf-8')
    temp.replace(path)


def run_folder(root, run):
    path = (root / run).resolve()
    if not path.is_relative_to(root.resolve()) or len(Path(run).parts) != 3 or Path(run).parts[0] != 'papers':
        raise ValueError('Invalid paper run.')
    return path


def read_run(root, run):
    return json.loads((run_folder(root, run) / 'manifest.json').read_text())


def list_runs(root, source_label=None):
    result = []
    for path in sorted((root / 'papers').glob('*/*/manifest.json'), reverse=True):
        m = json.loads(path.read_text())
        if source_label is None or m['source_label'] == source_label:
            result.append({'run': m['run'], 'source_label': m['source_label'], 'created_at': m['created_at'], 'summary': m['summary']})
    return sorted(result, key=lambda r: r['created_at'], reverse=True)


def export_question(doc, question, manifest, folder, export_region):
    question.pop('export_error', None)
    for segment in question['segments']:
        segment.pop('files', None)
    for segment in question['segments']:
        path, _ = export_region(doc, segment['page'], segment['bbox'], manifest['dpi'], manifest['source_label'],
                                folder / 'questions' / question['id'])
        segment['files'] = {kind: (path / filename).relative_to(folder).as_posix()
                            for kind, filename in {'svg': 'crop.svg', 'png': 'crop.png', 'pdf': 'crop.pdf', 'comparison': 'comparison.html'}.items()}


def create_run(source, dpi, root, open_source, load_page, export_region):
    if not 72 <= dpi <= 600:
        raise ValueError('DPI must be between 72 and 600.')
    digest = source_hash(source)
    slug = re.sub(r'[^a-zA-Z0-9_-]+', '-', Path(source[0].split(' / ')[-1]).stem)[:90]
    run = f'papers/{slug}-{digest[:10]}/{datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")}-{secrets.token_hex(3)}'
    folder = run_folder(root, run)
    folder.mkdir(parents=True)
    with open_source(source) as doc:
        result = detect(doc, source[0], load_page)
        pages = result.pop('pages')
        questions = result['questions']
        for q in questions:
            q['id'] = f'{digest[:12]}-q{q["number"]:02d}-{secrets.token_hex(3)}'
        m = {'schema_version': 1, 'detector_version': 'edexcel-layout-v1', 'run': run, 'revision': 1,
             'source_label': source[0], 'source_sha256': digest, 'created_at': datetime.now(timezone.utc).isoformat(),
             'dpi': dpi, 'coordinate_system': 'PDF points, top-left origin, displayed rotation normalized',
             'detected_count': len(questions), **result,
             'pages': [{'page': p['page'], 'width': p['width'], 'height': p['height'], 'body': p['body']} for p in pages]}
        first = questions[0]['segments'][0] if questions and questions[0]['segments'] else None
        m['shared_instructions'] = [l['text'] for l in pages[first['page']-1]['lines']
                                    if pages[first['page']-1]['body'][1] < l['bbox'][1] and l['bbox'][3] < first['bbox'][1]] if first else []
        for q in questions:
            try:
                export_question(doc, q, m, folder, export_region)
            except Exception as exc:
                q['export_error'] = str(exc)
        validate(m, pages)
        atomic_json(folder / 'layout.json', pages)
        atomic_json(folder / 'manifest.json', m)
    return m


def checked_segments(values, pages):
    if not isinstance(values, list) or not 1 <= len(values) <= 100:
        raise ValueError('A question needs 1–100 page segments.')
    result = []
    for value in values:
        number = value['page']
        if type(number) is not int or not 1 <= number <= len(pages):
            raise ValueError('Invalid segment page.')
        box = value['bbox']
        if len(box) != 4 or not all(isinstance(v, (int,float)) and math.isfinite(v) for v in box):
            raise ValueError('Invalid segment coordinates.')
        x0,y0,x1,y1 = box
        p = pages[number-1]
        if not (0 <= x0 < x1 <= p['width'] and 0 <= y0 < y1 <= p['height'] and x1-x0 >= 1 and y1-y0 >= 1):
            raise ValueError('Rectangle must be inside the page and at least 1 point wide/high.')
        result.append({'page': number, 'bbox': box})
    return result


def question_number(value):
    if type(value) is not int or not 1 <= value <= 999:
        raise ValueError('Question number must be an integer between 1 and 999.')
    return value


def edit_run(source, data, root, open_source, export_region):
    folder = run_folder(root, data['run'])
    m = read_run(root, data['run'])
    if data.get('revision') != m['revision']:
        raise ValueError('This review changed in another tab. Reload before saving.')
    if source[0] != m['source_label'] or source_hash(source) != m['source_sha256']:
        raise ValueError('Source PDF has changed. Start a new extraction to avoid mismatched coordinates.')
    pages = json.loads((folder / 'layout.json').read_text())
    original = deepcopy(m)
    action = data['action']
    q = next((q for q in m['questions'] if q['id'] == data.get('id')), None)
    changed = []
    if action == 'add':
        q = {'id': f'{m["source_sha256"][:12]}-manual-{secrets.token_hex(5)}',
             'number': question_number(data['number']), 'segments': checked_segments(data['segments'], pages),
             'edited': True, 'reviewed': False, 'detection_evidence': {'manual': True}}
        m['questions'].append(q)
        changed = [q]
    elif q is None:
        raise ValueError('Unknown question.')
    elif action == 'review':
        q['reviewed'] = bool(data.get('reviewed'))
    elif action == 'save':
        q['number'] = question_number(data['number'])
        q['segments'] = checked_segments(data['segments'], pages)
        changed = [q]
    elif action == 'merge':
        other = next((o for o in m['questions'] if o['id'] == data.get('other_id')), None)
        if other is None or other is q:
            raise ValueError('Choose a different question to merge into this question.')
        q['segments'] = checked_segments(q['segments'] + other['segments'], pages)
        q['segments'].sort(key=lambda s: (s['page'], s['bbox'][1]))
        m['questions'].remove(other)
        changed = [q]
    elif action == 'split':
        index = data['segment_index']
        if type(index) is not int or not 0 <= index < len(q['segments']):
            raise ValueError('Invalid split segment.')
        if data.get('y') is None:
            if index == 0:
                raise ValueError('Select a later segment to split before it, or specify a horizontal split position.')
            left, right = q['segments'][:index], q['segments'][index:]
        else:
            s = q['segments'][index]
            y = float(data['y'])
            x0,y0,x1,y1 = s['bbox']
            if not math.isfinite(y) or not y0+1 <= y <= y1-1:
                raise ValueError('Split Y must lie inside the selected segment.')
            left = q['segments'][:index] + [{'page': s['page'], 'bbox': [x0,y0,x1,y]}]
            right = [{'page': s['page'], 'bbox': [x0,y,x1,y1]}] + q['segments'][index+1:]
        q['segments'] = checked_segments(left, pages)
        new = {'id': f'{m["source_sha256"][:12]}-split-{secrets.token_hex(5)}', 'number': question_number(data['number']),
               'segments': checked_segments(right, pages), 'detection_evidence': {'split_from': q['id']}}
        m['questions'].append(new)
        changed = [q,new]
    else:
        raise ValueError('Unknown review action.')
    # Only edited questions are rerendered. Old artifacts/revisions remain for recovery.
    with open_source(source) as doc:
        for q in changed:
            q['edited'], q['reviewed'] = True, False
            export_question(doc, q, m, folder, export_region)
    m['questions'].sort(key=lambda q: q['number'])
    m['revision'] += 1
    validate(m, pages)
    if m.get('mark_scheme'):
        from mark_schemes import refresh
        refresh(m, folder, question_layout=pages)
    history = folder / 'history'
    history.mkdir(exist_ok=True)
    atomic_json(history / f'revision-{original["revision"]:04d}.json', original)
    atomic_json(folder / 'manifest.json', m)
    return m
