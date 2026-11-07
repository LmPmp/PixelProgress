#!/usr/bin/env python3
"""Local PDF region selector and vector-preserving extraction prototype."""
from __future__ import annotations

import argparse
import html
import json
import math
from pathlib import Path
import secrets
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, unquote, urlsplit
import zipfile

import pymupdf as fitz

ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / 'data/input'
OUTPUT = ROOT / 'data/output'
ASSETS = Path(__file__).resolve().parent


def sources():
    result = []
    for path in sorted(INPUT.rglob('*')):
        if not path.is_file() or not path.resolve().is_relative_to(INPUT.resolve()):
            continue
        relative = path.relative_to(INPUT).as_posix()
        if path.suffix.lower() == '.pdf':
            result.append((relative, path, None))
        elif path.suffix.lower() == '.zip':
            try:
                with zipfile.ZipFile(path) as archive:
                    for member in archive.namelist():
                        if member.lower().endswith('.pdf') and not member.startswith('__MACOSX/'):
                            result.append((f'{relative} / {member}', path, member))
            except zipfile.BadZipFile:
                print(f'Skipping invalid ZIP: {relative}')
    return result


def open_source(source):
    _, path, member = source
    if member is None:
        doc = fitz.open(path)
    else:
        with zipfile.ZipFile(path) as archive:
            doc = fitz.open(stream=archive.read(member), filetype='pdf')
    if doc.needs_pass:
        doc.close()
        raise ValueError('Password-protected PDFs are not supported by this prototype.')
    return doc


def load_page(doc, number):
    if number < 1 or number > len(doc):
        raise ValueError(f'Page must be between 1 and {len(doc)}.')
    page = doc[number - 1]
    # Make preview, object analysis and export use the same visible coordinates.
    if page.rotation:
        rotation, bounds = page.rotation, page.rect
        # Reframe the visible CropBox before rotation. remove_rotation() in some
        # PyMuPDF releases loses offset CropBoxes on quarter-turn pages.
        with fitz.open() as normalized:
            target = normalized.new_page(width=bounds.width, height=bounds.height)
            page.set_rotation(0)
            target.show_pdf_page(target.rect, doc, number - 1, clip=page.rect, rotate=-rotation)
            doc.delete_page(number - 1)
            doc.insert_pdf(normalized, start_at=number - 1)
        page = doc[number - 1]
    return page


def overlaps(bounds, clip, padding=0):
    r = fitz.Rect(bounds)
    r = fitz.Rect(r.x0 - padding, r.y0 - padding, r.x1 + padding, r.y1 + padding)
    return r.x0 <= clip.x1 and r.x1 >= clip.x0 and r.y0 <= clip.y1 and r.y1 >= clip.y0


def analyse(page, clip):
    drawings = [d for d in page.get_drawings()
                if overlaps(d['rect'], clip, max(float(d.get('width') or 0) / 2, 0.01))]
    images = [i for i in page.get_image_info() if overlaps(i['bbox'], clip)]
    spans = []
    for block in page.get_text('dict', flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks']:
        for line in block.get('lines', []):
            spans.extend(s for s in line['spans'] if overlaps(s['bbox'], clip) and s['text'].strip())
    return {
        'contains_vector_paths': bool(drawings), 'vector_path_count': len(drawings),
        'contains_raster_images': bool(images), 'raster_image_count': len(images),
        'contains_text': bool(spans), 'text_span_count': len(spans),
        'text_excerpt': '\n'.join(s['text'] for s in spans)[:4000],
        'method': 'Source object bounding boxes intersecting the selection; counts are approximate, not a visible-pixel test. Clipping and occlusion can hide objects. Text stored as outlines is counted as paths.',
    }


def export_region(doc, number, coordinates, dpi, source_label, output_root=OUTPUT):
    page = load_page(doc, number)
    if len(coordinates) != 4 or not all(math.isfinite(float(v)) for v in coordinates):
        raise ValueError('Selection must contain four finite coordinates.')
    clip = fitz.Rect(*map(float, coordinates))
    if clip.is_empty or not page.rect.contains(clip) or clip.width < 1 or clip.height < 1:
        raise ValueError('Draw a rectangle at least 1 PDF point wide and high, inside the page.')
    if not 72 <= dpi <= 600:
        raise ValueError('PNG resolution must be between 72 and 600 DPI.')
    if clip.width * clip.height * (dpi / 72) ** 2 > 60_000_000:
        raise ValueError('PNG would exceed 60 megapixels. Reduce the DPI or selection size.')
    report = {'source': source_label, 'page': number, 'selection_points': list(clip),
              'coordinate_system': 'Top-left origin, PDF points (72 per inch), rotation normalized in memory',
              'png_dpi': dpi, 'svg_text': 'glyph outlines', 'analysis': analyse(page, clip),
              'notes': ['Annotations and widgets are excluded.',
                        'SVG retains embedded raster content; it does not turn scans into vectors.',
                        'Crop is a visual clip, not redaction; PDF resources may retain content outside the selection.']}
    output_root.mkdir(parents=True, exist_ok=True)
    folder = output_root / f'page-{number:03d}-{secrets.token_hex(6)}'
    folder.mkdir()
    try:
        with fitz.open() as cropped:
            target = cropped.new_page(width=clip.width, height=clip.height)
            if page.get_contents():
                target.show_pdf_page(target.rect, doc, number - 1, clip=clip)
            cropped.save(folder / 'crop.pdf', garbage=4, deflate=True)
            target.get_pixmap(dpi=dpi, alpha=False, annots=False).save(folder / 'crop.png')
            (folder / 'crop.svg').write_text(target.get_svg_image(text_as_path=True), encoding='utf-8')
        (folder / 'report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
        title = html.escape(f'{source_label} — page {number}')
        (folder / 'comparison.html').write_text(f'''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>PDF extraction comparison</title>
<style>body{{font:16px system-ui;margin:24px;background:#edf1f5;color:#172536}}.pair{{display:flex;gap:20px;align-items:start}}figure{{margin:0;flex:1;min-width:0}}img{{width:100%;background:white;border:1px solid #aab}}figcaption{{padding:12px 0;font-weight:600}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:white;padding:16px}}a{{color:#164f9e}}@media(max-width:700px){{.pair{{display:block}}}}</style>
<h1>PNG / SVG comparison</h1><p>{title}</p>
<p>Use browser zoom to inspect labels, symbols and dashed lines. SVG text uses outlines to avoid font substitution.</p>
<p><a href="crop.pdf">Cropped PDF</a> · <a href="crop.png">PNG ({dpi} DPI)</a> · <a href="crop.svg">SVG</a> · <a href="report.json">JSON report</a></p>
<div class="pair"><figure><figcaption>PNG reference</figcaption><img src="crop.png" alt="Selected PDF region rendered as PNG"></figure><figure><figcaption>SVG vector export</figcaption><img src="crop.svg" alt="Selected PDF region exported as SVG"></figure></div>
<h2>Source content report</h2><pre>{html.escape(json.dumps(report, indent=2, ensure_ascii=False))}</pre></html>''', encoding='utf-8')
    except Exception:
        # Remove only this export's partial artifacts, never existing user files.
        for artifact in folder.iterdir():
            artifact.unlink()
        folder.rmdir()
        raise
    return folder, report


def make_handler(catalog, token):
    import papers
    import mark_schemes
    import classification_review

    class Handler(BaseHTTPRequestHandler):
        def respond(self, content, content_type='application/json', status=200):
            if not isinstance(content, bytes):
                content = (json.dumps(content) if content_type == 'application/json' else content).encode()
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(content)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            self.wfile.write(content)

        def valid_host(self):
            return self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'

        def do_GET(self):
            if not self.valid_host():
                return self.respond({'error': 'Invalid host'}, status=403)
            url = urlsplit(self.path)
            query = parse_qs(url.query)
            try:
                if url.path == '/':
                    return self.respond((ASSETS / 'selector.html').read_text().replace('__TOKEN__', token), 'text/html; charset=utf-8')
                if url.path == '/pairs':
                    return self.respond((ASSETS / 'pairs.html').read_text().replace('__TOKEN__', token), 'text/html; charset=utf-8')
                if url.path == '/classifications':
                    return self.respond((ASSETS / 'classifications.html').read_text().replace('__TOKEN__', token), 'text/html; charset=utf-8')
                if url.path == '/review':
                    return self.respond((ASSETS / 'review.html').read_text().replace('__TOKEN__', token), 'text/html; charset=utf-8')
                if url.path == '/api/classifications':
                    state = classification_review.read_state()
                    manifest = state['manifest']
                    run = manifest['run']
                    questions = []
                    for question in manifest['questions']:
                        scheme = question.get('mark_scheme') or {}
                        questions.append({
                            'id': question['id'], 'number': question['number'],
                            'total_marks': question.get('total_marks'),
                            'segments': [{'page': s['page'], 'files': s.get('files', {})} for s in question['segments']],
                            'mark_scheme': {'segments': [{'page': s['page'], 'files': s.get('files', {})}
                                                         for s in scheme.get('segments', [])]}
                        })
                    topics = [{'id': topic['id'], 'name': topic['name'], 'area': area['name']}
                              for area in state['taxonomy']['areas'] for topic in area['topics']]
                    return self.respond({'classification': state['classification'], 'topics': topics,
                                         'areas': [{'id': area['id'], 'name': area['name']}
                                                   for area in state['taxonomy']['areas']],
                                         'questions': questions, 'run': run,
                                         'paper': manifest.get('metadata', {})})
                if url.path == '/api/run':
                    manifest = papers.read_run(OUTPUT, query['run'][0])
                    source_id = next((i for i,s in enumerate(catalog) if s[0] == manifest['source_label']), None)
                    return self.respond({'manifest': manifest, 'source': source_id, 'mark_source': next((i for i,s in enumerate(catalog) if s[0] == manifest.get('mark_scheme', {}).get('source_label')), None)})
                if url.path == '/api/papers':
                    return self.respond(papers.list_runs(OUTPUT))
                if url.path == '/api/runs':
                    source_id = int(query['source'][0])
                    if not 0 <= source_id < len(catalog):
                        raise ValueError('Unknown PDF.')
                    return self.respond(papers.list_runs(OUTPUT, catalog[source_id][0]))
                if url.path == '/api/sources':
                    return self.respond([{'id': i, 'name': s[0]} for i, s in enumerate(catalog)])
                if url.path in ('/api/page', '/api/preview'):
                    source_id = int(query['source'][0])
                    if not 0 <= source_id < len(catalog):
                        raise ValueError('Unknown PDF.')
                    with open_source(catalog[source_id]) as doc:
                        page = load_page(doc, int(query.get('page', ['1'])[0]))
                        if url.path == '/api/page':
                            return self.respond({'pages': len(doc), 'width': page.rect.width, 'height': page.rect.height})
                        scale = min(1.5, 1800 / max(page.rect.width, page.rect.height))
                        return self.respond(page.get_pixmap(matrix=fitz.Matrix(scale, scale), annots=False).tobytes('png'), 'image/png')
                if url.path.startswith('/output/'):
                    path = (OUTPUT / unquote(url.path[len('/output/'):])).resolve()
                    if not path.is_relative_to(OUTPUT.resolve()) or not path.is_file():
                        return self.respond({'error': 'Not found'}, status=404)
                    mime = {'.html': 'text/html; charset=utf-8', '.png': 'image/png', '.svg': 'image/svg+xml', '.pdf': 'application/pdf', '.json': 'application/json'}
                    return self.respond(path.read_bytes(), mime.get(path.suffix, 'application/octet-stream'))
                self.respond({'error': 'Not found'}, status=404)
            except Exception as exc:
                self.respond({'error': str(exc)}, status=400)

        def do_POST(self):
            if not self.valid_host() or self.headers.get('X-Local-Token') != token:
                return self.respond({'error': 'Invalid local request'}, status=403)
            if self.path not in ('/api/export', '/api/extract-all', '/api/edit', '/api/mark-scheme/extract', '/api/mark-scheme/edit', '/api/classifications/edit', '/api/classifications/approve'):
                return self.respond({'error': 'Not found'}, status=404)
            try:
                length = int(self.headers.get('Content-Length', 0))
                if not 0 < length <= 131072:
                    raise ValueError('Invalid request length.')
                data = json.loads(self.rfile.read(length))
                if self.path == '/api/classifications/edit':
                    state = classification_review.update_classification(data['question_id'], data['updates'])
                    return self.respond({'classification': state['classification']})
                if self.path == '/api/classifications/approve':
                    state = classification_review.approve_classification(data['question_id'])
                    return self.respond({'classification': state['classification']})
                source_id = int(data['source'])
                if not 0 <= source_id < len(catalog):
                    raise ValueError('Unknown PDF.')
                if self.path.startswith('/api/mark-scheme/'):
                    current = papers.read_run(OUTPUT, data['run'])
                    qp_source = next((s for s in catalog if s[0] == current['source_label']), None)
                    if qp_source is None:
                        raise ValueError('Question-paper source unavailable. Restore it to data/input/.')
                    if self.path == '/api/mark-scheme/extract':
                        manifest = mark_schemes.extract_and_pair(catalog[source_id], qp_source, data, OUTPUT, open_source, load_page, export_region)
                    else:
                        manifest = mark_schemes.edit_pair(catalog[source_id], qp_source, data, OUTPUT, open_source, export_region)
                    return self.respond({'manifest': manifest, 'mark_source': source_id})
                if self.path == '/api/extract-all':
                    manifest = papers.create_run(catalog[source_id], int(data.get('dpi', 300)), OUTPUT, open_source, load_page, export_region)
                    return self.respond({'manifest': manifest, 'source': source_id})
                if self.path == '/api/edit':
                    manifest = papers.edit_run(catalog[source_id], data, OUTPUT, open_source, export_region)
                    return self.respond({'manifest': manifest, 'source': source_id})
                with open_source(catalog[source_id]) as doc:
                    folder, report = export_region(doc, int(data['page']), data['rect'], int(data['dpi']), catalog[source_id][0])
                print(json.dumps(report['analysis'], indent=2), flush=True)
                self.respond({'url': f'/output/{folder.name}/comparison.html', 'folder': str(folder), 'analysis': report['analysis']})
            except Exception as exc:
                self.respond({'error': str(exc)}, status=400)
    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8765, help='Loopback HTTP port (default: 8765)')
    args = parser.parse_args()
    INPUT.mkdir(parents=True, exist_ok=True)
    catalog = sources()
    # Single-threaded: PyMuPDF does not support concurrent calls from threads.
    with HTTPServer(('127.0.0.1', args.port), make_handler(catalog, secrets.token_hex(24))) as server:
        print(f'Found {len(catalog)} PDFs. Open http://127.0.0.1:{server.server_port}\nCtrl+C to stop. Restart after adding input files.', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
