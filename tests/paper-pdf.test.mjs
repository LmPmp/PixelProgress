import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { PDFDocument } from 'pdf-lib';
import { approvedCatalog } from '../lib/papers/catalog.mjs';
import { makeSpecification, selectQuestions } from '../lib/papers/selection.mjs';
import { renderPaper, validateRenderable } from '../lib/papers/pdf-v1.mjs';
const catalog=approvedCatalog();
const load=async asset=>{const bytes=await readFile(`public${asset.src}`);assert.equal(createHash('sha256').update(bytes).digest('hex'),asset.sha256);return bytes;};
test('real PDF pairs have A4 pages, identical consecutive mappings, full artwork and matching totals',async()=>{
  for(const difficulty of ['easy','normal','hard']){
    const options={id:'f0000000-0000-4000-8000-000000000001',difficulty,format:'questions',history:'unseen'};
    const qs=selectQuestions(catalog.questions,{},options,catalog,'pdf-'+difficulty);
    const spec=makeSpecification(options,qs,null,'pdf-'+difficulty,'2026-11-13T12:00:00Z');
    const mappings=[];let compactPages=0;
    for(const kind of ['questions','scheme']){
      const result=await renderPaper(spec,kind,load);const doc=await PDFDocument.load(result.bytes);
      assert.match(doc.getTitle(),/Pixel Progress/);assert.equal(doc.getPageCount(),result.pageCount);
      for(const page of doc.getPages()){assert.ok(Math.abs(page.getWidth()-595.28)<.1);assert.ok(Math.abs(page.getHeight()-841.89)<.1);}
      assert.deepEqual([...new Set(result.layout.map(a=>a.question))],qs.map((_,i)=>i+1));
      for(const placement of result.layout){assert.ok(placement.x>=48 && placement.y>=60);assert.ok(placement.x+placement.width<=547.29);assert.ok(placement.y+placement.height<=778);assert.ok(placement.scale>=.75,'Readable scale');}
      const expected=spec.questions.flatMap(q=>(kind==='questions'?q.questionAssets:q.schemeAssets).map(a=>a.src));
      assert.deepEqual(result.layout.map(a=>a.asset),expected);
      mappings.push([...new Set(result.layout.map(a=>a.question))]);
      if(kind==='questions')compactPages=result.pageCount;
    }
    assert.deepEqual(mappings[0],mappings[1]);assert.equal(spec.totalMarks,75);
    const working=await renderPaper({...spec,format:'working'},'questions',load);assert.ok(working.pageCount>compactPages);
  }
});
test('invalid numbering, totals and asset URLs fail rather than rendering a partial paper',()=>{
  const spec=makeSpecification({id:'f0000000-0000-4000-8000-000000000001',difficulty:'normal',format:'questions',history:'unseen'},catalog.questions.slice(0,8),null,'seed','2026-11-13T12:00:00Z');
  assert.throws(()=>validateRenderable({...spec,totalMarks:999}));
  const altered=structuredClone(spec);altered.questions[0].number=6;assert.throws(()=>validateRenderable(altered));
  const missing=structuredClone(spec);missing.questions[0].schemeAssets=[];assert.throws(()=>validateRenderable(missing));
  const url=structuredClone(spec);url.questions[0].questionAssets[0].src='https://example.com/evil.png';assert.throws(()=>validateRenderable(url));
});
