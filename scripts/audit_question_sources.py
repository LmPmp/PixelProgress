import json,hashlib,pymupdf,re,collections
from pathlib import Path
R=Path.cwd();out=R/'data/output/source-quality-audit';out.mkdir(parents=True,exist_ok=True)
hashfile=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
inputs={hashfile(p):str(p.relative_to(R)) for p in (R/'data/input').rglob('*.pdf')}
ig=json.loads((R/'data/website/question-index.json').read_text());p1=json.loads((R/'data/output/ial-p1/question-index.json').read_text());byid={q['id']:q for q in ig['questions']+p1['questions']};papers=[];rows=[]
for src in ig['sources']:
 run=R/'data/output'/src['extractionRun'];m=json.loads((run/'manifest.json').read_text());papers.append((run,m,m['source_sha256'],inputs.get(m['source_sha256']),src['filename'],m['questions']))
for path in (R/'data/output/ial-p1/papers').glob('*/manifest.json'):
 m=json.loads(path.read_text());papers.append((R/'data/output/ial-p1',m,m['hashes']['QP'],inputs.get(m['hashes']['QP']),m['paper'],m['questions']))
ps=[]
for run,m,sha,source,label,questions in papers:
 if not source:raise ValueError(('source missing',label,sha))
 with pymupdf.open(R/source) as d:
  info={'label':label,'source':source,'sha256':sha,'pages':len(d),'cover':d[0].get_text(),'annotation_pages':[],'image_pages':[],'colored_pages':[]}
  for pn,p in enumerate(d,1):
   ann=[{'type':a.type,'info':a.info} for a in p.annots() or []]
   if ann:info['annotation_pages'].append({'page':pn,'annotations':ann})
   imgs=[{'bbox':list(i['bbox']),'width':i['width'],'height':i['height'],'digest':i['digest'].hex()} for i in p.get_image_info(hashes=True)]
   if imgs:info['image_pages'].append({'page':pn,'images':imgs})
   colored=[dr for dr in p.get_drawings() if any(c and len(c)==3 and max(c)-min(c)>.15 for c in [dr.get('color'),dr.get('fill')])]
   if colored:info['colored_pages'].append({'page':pn,'count':len(colored)})
  ps.append(info)
 for q in questions:
  if q['id'] not in byid:continue
  entry=byid[q['id']]; row={'id':q['id'],'paper':label,'source':source,'source_sha256':sha,'run':str(run.relative_to(R)),'segments':q['segments'],'assets':{k:entry.get(k,[]) for k in ['questionSvgs','compactQuestionSvgs']},'raster_images':[],'annotations':[],'colored_paths':[],'asset_mismatches':[]}
  for i,s in enumerate(q['segments']):
   with pymupdf.open(run/s['files']['pdf']) as d:
    p=d[0]
    for img in p.get_image_info(hashes=True):
     box=pymupdf.Rect(img['bbox']) & p.rect
     if box.get_area()>25:row['raster_images'].append({'segment':i,'bbox':list(box),'width':img['width'],'height':img['height'],'digest':img['digest'].hex()})
    ann=[a.type for a in p.annots() or []]
    if ann:row['annotations'].append({'segment':i,'types':ann})
    colors=[dr for dr in p.get_drawings() if (dr['rect'] & p.rect).get_area()>1 and any(c and len(c)==3 and max(c)-min(c)>.15 for c in [dr.get('color'),dr.get('fill')])]
    if colors:row['colored_paths'].append({'segment':i,'count':len(colors)})
   asset=entry['questionSvgs'][i]['src'];p=R/('data/output/ial-p1/assets/'+asset.removeprefix('/local-p1-assets/') if asset.startswith('/local-p1-assets/') else 'public'+asset)
   if hashfile(p)!=hashfile(run/s['files']['svg']):row['asset_mismatches'].append(asset)
  rows.append(row)
(out/'inventory.json').write_text(json.dumps({'papers':ps,'questions':rows},indent=2))
print('papers',len(ps),'questions',len(rows))
for p in ps:
 if p['annotation_pages'] or p['image_pages'] or p['colored_pages']:print(p['label'],'annotations',len(p['annotation_pages']),'images',len(p['image_pages']),'colored',len(p['colored_pages']))
print('question flags',collections.Counter(k for r in rows for k in ['raster_images','annotations','colored_paths','asset_mismatches'] if r[k]))
