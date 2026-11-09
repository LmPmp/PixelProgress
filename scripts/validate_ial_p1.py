"""Validate the complete local P1 bank, provenance and specification coverage."""
import hashlib
import json
import re
from pathlib import Path
import xml.etree.ElementTree as ET
import pymupdf
from download_ial_p1 import ROOT, discover
from import_ial_p1 import OUTPUT, validate_classification


def load(path):
    return json.loads(path.read_text())


def validate():
    taxonomy = load(ROOT / 'data/taxonomy/wma11.json')
    spec = ROOT / 'data/input/ial-p1/specification.pdf'
    assert hashlib.sha256(spec.read_bytes()).hexdigest() == taxonomy['specification']['sha256']
    with pymupdf.open(spec) as doc:
        text = '\n'.join(doc[p-1].get_text() for p in taxonomy['specification']['pdfPages'])
    expected = {f'{area}.{n}' for area, count in [(1,12),(2,2),(3,3),(4,3),(5,2)] for n in range(1,count+1)}
    actual = set(re.findall(r'(?m)^([1-5]\.\d+)\s*$', text))
    refs = [r for a in taxonomy['areas'] for t in a['topics'] for r in t['specificationRefs']]
    assert actual == expected == set(refs) and len(refs) == len(set(refs)), 'Incomplete/overlapping specification coverage'
    topics = {t['id'] for a in taxonomy['areas'] for t in a['topics']}
    old = load(ROOT / 'data/website/question-index.json')['questions']
    old_topics = {t['id'] for a in load(ROOT / 'data/taxonomy/4ma1.json')['areas'] for t in a['topics']}
    assert not topics & old_topics
    archive = discover((ROOT / 'data/input/ial-p1/archive.html').read_text())
    sources = load(ROOT / 'data/sources/ial-p1.json')
    assert {p['id'] for p in archive['papers']} == {p['id'] for p in sources['papers']}
    downloads = load(OUTPUT / 'downloads.json')
    assert not downloads['problems'], downloads['problems']
    hashes = []
    for record in downloads['documents'].values():
        assert record['status'] == 'validated', record
        digest = hashlib.sha256((ROOT / record['path']).read_bytes()).hexdigest()
        assert digest == record['identity']['sha256']
        hashes.append(digest)
    assert len(hashes) == len(set(hashes)), 'Duplicate input PDFs'
    classifications = load(ROOT / 'data/classifications/wma11.json')
    index = load(OUTPUT / 'question-index.json')
    assert index['publicationStatus'] == 'local-only-rights-pending'
    ids = [q['id'] for q in index['questions']]
    assert len(ids) == len(set(ids)) == index['questionCount']
    assert not set(ids) & {q['id'] for q in old}
    assert set(ids) == set(classifications)
    extracted = set(); svg_count = 0
    for pair in downloads['pairs']:
        manifest = load(OUTPUT / 'papers' / pair['id'] / 'manifest.json')
        assert manifest['hashes'] == {k: v['identity']['sha256'] for k,v in pair['documents'].items()}
        assert manifest['identity'] == pair['identity']
        questions = manifest['questions']
        assert [q['number'] for q in questions] == list(range(1,len(questions)+1))
        assert sum(q['total_marks'] for q in questions) == 75
        for q in questions:
            extracted.add(q['id'])
            assert q['mark_scheme']['number'] == q['number']
            assert q['mark_scheme']['totals'] == [q['total_marks']]
            for segment in q['segments'] + q['mark_scheme']['segments']:
                for filename in segment['files'].values():
                    assert (OUTPUT / filename).stat().st_size > 0
            assert q['compact_validation']['bands'] and q['text'].strip()
    assert extracted == set(ids)
    for q in index['questions']:
        assert q['qualificationCode'] == q['exam']['paperCode'] == 'WMA11'
        assert q['id'].startswith('wma11-') and type(q['marks']) is int and q['marks'] > 0
        assert set(classifications[q['id']]) == {'primaryTopicId','secondaryTopicIds','difficulty'}
        validate_classification(q, topics)
        for key in ['questionSvgs','compactQuestionSvgs','markSchemeSvgs']:
            assert q[key], (q['id'], key)
            for asset in q[key]:
                assert asset['src'].startswith('/local-p1-assets/')
                file = OUTPUT / 'assets' / asset['src'].removeprefix('/local-p1-assets/')
                assert file.resolve().is_relative_to((OUTPUT / 'assets').resolve())
                root = ET.parse(file).getroot()
                assert root.tag.endswith('svg') and asset['width'] > 0 and asset['height'] > 0
                svg_count += 1
    result = dict(papers=len(downloads['pairs']), questions=len(ids), classified=len(classifications), svg_assets=svg_count, specification_clauses=len(refs), igcse_questions=len(old))
    print(json.dumps(result, indent=2))
    return result

if __name__ == '__main__':
    validate()
