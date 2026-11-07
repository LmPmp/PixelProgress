"""Resume downloaded 2024–25 papers using the existing extraction and import pipeline."""
import json
from pathlib import Path
import bulk_import_4ma1 as batch
from download_4ma1 import REPORT as DOWNLOAD_REPORT, save
from import_approved_questions import run_import

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / 'data/output/4ma1-2024-2025-report.json'
MAPPINGS = ROOT / 'scripts/4ma1_2024_2025_topics.json'


def publish(paper, mapping):
    manifest = batch.read_run(batch.OUTPUT, paper['extraction_run'])
    passed = set(paper['auto_validation']['passed_question_ids'])
    eligible = {str(q['number']): q for q in manifest['questions'] if q['id'] in passed}
    if set(mapping) != set(eligible):
        raise ValueError(f"Classification coverage mismatch for {paper['key']}")
    taxonomy = json.loads((ROOT / 'data/taxonomy/4ma1.json').read_text())
    topics = {t['id'] for a in taxonomy['areas'] for t in a['topics']}
    records = []
    for number, q in eligible.items():
        primary, difficulty, secondary = mapping[number]
        primary = 'topic-' + primary
        secondary = ['topic-' + s for s in secondary]
        if primary not in topics or any(t not in topics for t in secondary) or primary in secondary or len(set(secondary)) != len(secondary) or type(difficulty) is not int or not 1 <= difficulty <= 5:
            raise ValueError(f'Invalid classification: {number}')
        records.append(dict(question_id=q['id'], primary_topic_id=primary,
                            secondary_topic_ids=secondary, difficulty=difficulty,
                            review_status='auto_validated', automatic_validation={
                                'passed': True, 'validator': 'bulk-4ma1-v1', 'classified_by': 'Codex mathematical review'}))
    output = dict(schema_version='1.0.0', taxonomy='data/taxonomy/4ma1.json',
                  source_manifest=f"data/output/{paper['extraction_run']}/manifest.json",
                  series=paper['series'], year=paper['year'], paper_code='4MA1', variant=paper['variant'],
                  classifications=records)
    destination = batch.CLASSIFICATION_DIR / f"{paper['key']}.json"
    save(destination, output)
    index, _ = run_import(ROOT)
    count = sum(q['exam']['year']==paper['year'] and q['exam']['series']==paper['series'] and q['exam']['variant']==paper['variant'] for q in index['questions'])
    if count != len(records):
        raise ValueError('Imported question count differs from classified count')
    paper.update(status='complete', questions_classified=len(records), questions_imported=count,
                 classification_file=str(destination.relative_to(ROOT)))


def run():
    downloads = json.loads(DOWNLOAD_REPORT.read_text())
    report = json.loads(REPORT.read_text()) if REPORT.exists() else {'papers': [], 'errors': []}
    batch.REPORT = REPORT  # Existing extraction checkpoints go to this collection's report.
    mappings = json.loads(MAPPINGS.read_text()) if MAPPINGS.exists() else {}
    report['downloads'] = downloads['totals']
    report['missing_pairs'] = downloads['missing_pairs']
    for pair in downloads['pairs']:
        key = f"{pair['year']}-{pair['series'][:3].lower()}-{pair['variant'].lower()}"
        paper = next((p for p in report['papers'] if p['key']==key), None)
        if paper and paper['status'] == 'complete':
            continue
        try:
            if not paper or paper['status'] not in ('awaiting_classification', 'no_records_passed_validation', 'pair_identity_uncertain'):
                items = {kind: dict(filename=Path(path).name, year=pair['year'], series=pair['series'],
                                    filename_variant=pair['variant']) for kind,path in pair['documents'].items()}
                paper = batch.process_one(key, items, report, ROOT / 'data/input')
            if paper['status'] == 'awaiting_classification' and key in mappings:
                publish(paper, mappings[key])
        except Exception as exc:
            report['errors'].append(dict(paper=key, error=f'{type(exc).__name__}: {exc}'))
        save(REPORT, report)
        print(key, paper.get('status') if paper else 'error', flush=True)
    report['totals'] = dict(papers_processed=len(report['papers']),
                            papers_completed=sum(p['status']=='complete' for p in report['papers']),
                            questions_added=sum(p.get('questions_imported',0) for p in report['papers']),
                            excluded_questions=sum(len(p.get('excluded_records',[])) for p in report['papers']))
    save(REPORT, report)
    print(json.dumps(report['totals'], indent=2))
    return report

if __name__ == '__main__':
    run()
