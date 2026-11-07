"""Download and validate the supplied Higher Tier manifest; resume or --retry-failed."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import urlparse
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / 'data/input/4ma1_higher_2024_onwards_links.json'
REPORT = ROOT / 'data/output/4ma1-download-report.json'


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(data, indent=2) + '\n')
    temp.replace(path)


def manifest_documents(path):
    rows = json.loads(path.read_text())
    expected = {(y, s, v) for y in (2024, 2025) for s in ('June', 'November')
                for v in (('1H', '1HR', '2H', '2HR') if s == 'June' else ('1H', '2H'))}
    seen, documents = set(), []
    if not isinstance(rows, list):
        raise ValueError('Manifest must be a list')
    for row in rows:
        series = {'2024 (May/June)': 'June', '2025 (May/June)': 'June',
                  '2024 (Oct/Nov)': 'November', '2025 (Oct/Nov)': 'November'}.get(row['series'])
        key = (row['year'], series, row['paper'])
        if key not in expected or key in seen or str(row['year']) not in row['series']:
            raise ValueError(f'Unexpected or duplicate sitting: {key}')
        seen.add(key)
        for kind, field in [('QP', 'question_paper_url'), ('MS', 'mark_scheme_url')]:
            url = row[field]
            if urlparse(url).scheme != 'https' or not urlparse(url).hostname:
                raise ValueError(f'Invalid HTTPS URL: {url}')
            documents.append(dict(year=key[0], series=series, variant=key[2], kind=kind, url=url,
                                  id=f'{key[0]}-{series.lower()}-{key[2].lower()}-{kind.lower()}'))
    if seen != expected or len(documents) != 24:
        raise ValueError('Manifest does not contain the expected 12 papers and 24 links')
    return documents


def validate_pdf(path, item):
    if not path.read_bytes().startswith(b'%PDF-'):
        raise ValueError('Response is not a PDF (HTML/share page or error response)')
    with pymupdf.open(path) as doc:
        if doc.needs_pass or not len(doc):
            raise ValueError('Encrypted or empty PDF')
        text = '\n'.join(doc[i].get_text() for i in range(min(3, len(doc))))
        variants = set(re.findall(r'4MA1\s*[/_]\s*([12]HR?)\b|Paper\s+([12]HR?)\b', text, re.I))
        variants = {v.upper() for pair in variants for v in pair if v}
        if not re.search(r'\b4MA1\b', text, re.I) or variants != {item['variant']}:
            raise ValueError(f'PDF qualification/variant not confirmed: {sorted(variants)}')
        dates = re.findall(r'\b(May|June|Summer|October|November)\s+(202[45])\b', text, re.I)
        dates = {(int(y), 'June' if m.lower() in ('may','june','summer') else 'November') for m,y in dates}
        if dates != {(item['year'], item['series'])}:
            raise ValueError(f'PDF examination sitting not confirmed: {sorted(dates)}')
        is_ms = bool(re.search(r'Mark Scheme', text, re.I))
        is_qp = bool(re.search(r'Answer all questions|Candidate surname', text, re.I))
        if (item['kind'] == 'MS' and not is_ms) or (item['kind'] == 'QP' and (is_ms or not is_qp)):
            raise ValueError('PDF document type not confirmed')
        return dict(pages=len(doc), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                    content_identity=dict(year=item['year'], series=item['series'], variant=item['variant'], kind=item['kind']))


def download(manifest=DEFAULT, retry=False):
    documents = manifest_documents(manifest)
    report = json.loads(REPORT.read_text()) if REPORT.exists() else {'documents': {}}
    for item in documents:
        old = report['documents'].get(item['id'], {})
        target = ROOT / 'data/input' / f"4MA1_{item['year']}_{item['series']}_{item['variant']}_{item['kind']}.pdf"
        if old.get('status') == 'downloaded' and old.get('url') == item['url'] and target.exists():
            if validate_pdf(target, item)['sha256'] == old['sha256']:
                continue
        if old.get('status') == 'unavailable' and old.get('url') == item['url'] and not retry:
            continue
        record = dict(item, path=str(target.relative_to(ROOT)))
        temp = target.with_suffix('.download')
        try:
            # Sequential requests, bounded time/size, ordinary public HTTPS redirects only.
            time.sleep(1)
            result = subprocess.run(['curl', '--location', '--proto', '=https', '--proto-redir', '=https',
                                     '--max-redirs', '5', '--max-time', '60', '--max-filesize', '52428800',
                                     '--fail', '--silent', '--show-error', '--output', str(temp),
                                     '--write-out', '%{http_code} %{url_effective}', item['url']],
                                    capture_output=True, text=True)
            if result.returncode:
                raise ValueError(result.stderr.strip() or f'curl failed: {result.returncode}')
            record['http_result'] = result.stdout
            record.update(validate_pdf(temp, item))
            if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() != record['sha256']:
                raise ValueError('Existing destination differs; preserved for investigation')
            temp.replace(target)
            record['status'] = 'downloaded'
        except (ValueError, OSError, RuntimeError) as exc:
            record.update(status='unavailable', reason=str(exc))
        finally:
            temp.unlink(missing_ok=True)
        report['documents'][item['id']] = record
        save(REPORT, report)
        print(item['id'], record['status'], record.get('reason',''), flush=True)
    pairs, missing = [], []
    for y,s,v in sorted({(d['year'],d['series'],d['variant']) for d in documents}):
        sides = {d['kind']:report['documents'][d['id']] for d in documents if (d['year'],d['series'],d['variant'])==(y,s,v)}
        if all(d['status']=='downloaded' for d in sides.values()):
            pairs.append(dict(year=y,series=s,variant=v,documents={k:d['path'] for k,d in sides.items()}))
        else:
            missing.append(dict(year=y,series=s,variant=v,missing=[k for k,d in sides.items() if d['status']!='downloaded']))
    report['pairs'], report['missing_pairs'] = pairs, missing
    report['totals'] = dict(downloaded=sum(d['status']=='downloaded' for d in report['documents'].values()),
                            unavailable=sum(d['status']=='unavailable' for d in report['documents'].values()), complete_pairs=len(pairs))
    save(REPORT, report)
    return report

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, default=DEFAULT)
    parser.add_argument('--retry-failed', action='store_true')
    args = parser.parse_args()
    print(json.dumps(download(args.manifest, args.retry_failed)['totals'], indent=2))
