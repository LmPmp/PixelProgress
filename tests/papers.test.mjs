import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { approvedCatalog } from '../lib/papers/catalog.mjs';
import { selectQuestions, historyEligibility, makeSpecification, validateOptions, validateScore } from '../lib/papers/selection.mjs';
import { createPaper, updateScore, authenticate } from '../lib/papers/server.mjs';
const c=approvedCatalog();
const options=(difficulty='normal')=>({id:'a0000000-0000-4000-8000-000000000001',module:'wma11',difficulty,history:'unseen',format:'working'});
const totals=qs=>qs.reduce((n,q)=>n+q.marks,0);
const select=(difficulty,seed)=>selectQuestions(c.questions,{},options(difficulty),c,seed);

test('real P1 papers are exactly 75, diverse, complete and meaningfully differ in difficulty',()=>{
  const counts={};
  for(const difficulty of ['easy','normal','hard']){
    const qs=select(difficulty,'regression-'+difficulty);
    assert.equal(totals(qs),75);
    assert.ok(qs.length>=8 && qs.length<=13);
    assert.equal(new Set(qs.map(q=>q.id)).size,qs.length);
    assert.equal(new Set(qs.map(q=>c.areaByTopic[q.topic])).size,5);
    assert.ok(new Set(qs.map(q=>q.topic)).size>=6);
    assert.ok(new Set(qs.map(q=>q.sourcePaper)).size>=3);
    assert.ok(qs.every(q=>q.questionAssets.length && q.schemeAssets.length));
    counts[difficulty]=Object.fromEntries(['easy','normal','hard'].map(t=>[t,qs.filter(q=>q.complexity.tier===t).length/qs.length]));
  }
  assert.ok(counts.easy.easy>=.4);
  assert.ok(counts.hard.hard>=.4);
  assert.ok(counts.easy.easy>counts.normal.easy && counts.normal.easy>counts.hard.easy);
  assert.ok(counts.hard.hard>counts.normal.hard && counts.normal.hard>counts.easy.hard);
  assert.ok(Object.values(counts.normal).every(n=>n>0));
});
test('closest feasible total when every candidate has even marks; impossible pools fail',()=>{
  const even=c.questions.map(q=>({...q,marks:Math.max(2,Math.round(q.marks/2)*2)}));
  const qs=selectQuestions(even,{},options(),c,'even-marks');
  assert.equal(Math.abs(totals(qs)-75),1);
  assert.throws(()=>selectQuestions(c.questions.slice(0,3),{},options(),c,'small'),/not enough/);
  assert.throws(()=>selectQuestions(c.questions.filter(q=>c.areaByTopic[q.topic]!=='p1-area-integration'),{},options(),c,'area'),/cannot form/);
});
test('selection is reproducible from a seed and varied across seeds',()=>{
  const a=select('normal','same').map(q=>q.id);
  assert.deepEqual(select('normal','same').map(q=>q.id),a);
  assert.notDeepEqual(select('normal','different').map(q=>q.id),a);
});
test('unreviewed sources, changed approvals and missing published questions cannot enter the catalogue',()=>{
  const raw=JSON.parse(readFileSync('data/papers/p1-v1.json'));
  const registry=JSON.parse(readFileSync('data/website/source-quality.json'));
  const published=JSON.parse(readFileSync('data/website/p1-question-index.json')).questions;
  const id=raw.questions[0].id;
  registry.questions[id].status='pending';
  assert.ok(!approvedCatalog(raw,registry,published).questions.some(q=>q.id===id));
  registry.questions[id].status='clean';
  Object.values(registry.questions[id].assets)[0].sha256='changed';
  assert.ok(!approvedCatalog(raw,registry,published).questions.some(q=>q.id===id));
  assert.ok(!approvedCatalog(raw,registry,published.filter(q=>q.id!==id)).questions.some(q=>q.id===id));
});
test('attempted history needs topic and area coverage and never includes mastered/unseen questions',()=>{
  const concentrated=Object.fromEntries(c.questions.filter(q=>q.topic==='p1-integrals').map(q=>[q.id,{marksAwarded:0,maximumMarks:q.marks}]));
  assert.equal(historyEligibility(c.questions,concentrated,c).unlocked,false);
  assert.throws(()=>selectQuestions(c.questions,concentrated,{...options(),history:'attempted'},c,'locked'),/unlock/);
  const results=Object.fromEntries(c.questions.map((q,i)=>[q.id,{marksAwarded:i%3===0?q.marks:0,maximumMarks:q.marks}]));
  assert.equal(historyEligibility(c.questions,results,c).unlocked,true);
  const qs=selectQuestions(c.questions,results,{...options(),history:'attempted'},c,'attempted');
  assert.equal(totals(qs),75);
  assert.ok(qs.every(q=>results[q.id].marksAwarded<q.marks));
  assert.throws(()=>selectQuestions(c.questions,Object.fromEntries(c.questions.map(q=>[q.id,{marksAwarded:q.marks,maximumMarks:q.marks}])),{...options(),history:'attempted'},c,'mastered'),/not enough/);
  const seen={ [c.questions[0].id]:{ marksAwarded:0,maximumMarks:c.questions[0].marks } };
  assert.ok(selectQuestions(c.questions,seen,options(),c,'unseen').every(q=>!seen[q.id]));
});
test('missing mark schemes are ineligible even in a supplied pool',()=>{
  assert.throws(()=>selectQuestions(c.questions.map(q=>({...q,schemeAssets:[]})),{},options(),c,'no-ms'),/not enough/);
});
test('options and integer raw scores are validated, including zero',()=>{
  validateOptions(options());
  for(const patch of [{id:'bad'},{difficulty:'impossible'},{history:'all'},{format:'svg'},{module:'4ma1'}]) assert.throws(()=>validateOptions({...options(),...patch}));
  for(const score of [-1,76,1.5,'50',null,NaN]) assert.throws(()=>validateScore(score,75));
  assert.equal(validateScore(0,75),0);assert.equal(validateScore(75,75),75);
});
function database(){
  const records=new Map();let writes=0;
  const ref=path=>({
    collection:name=>ref(`${path}/${name}`),doc:id=>ref(`${path}/${id}`),
    get:async()=>path.endsWith('/progress')?{docs:[]}:{exists:records.has(path),data:()=>structuredClone(records.get(path))},
    create:async spec=>{if(records.has(path))throw Object.assign(new Error('exists'),{code:6});writes++;records.set(path,structuredClone(spec));},path,
  });
  return {records,get writes(){return writes},collection:name=>ref(name),runTransaction:async fn=>fn({get:r=>r.get(),update:(r,patch)=>{records.set(r.path,{...records.get(r.path),...patch});}})};
}
test('server creation is idempotent, ignores supplied user IDs and score edits preserve the specification',async()=>{
  const db=database();const input={...options(),userId:'victim'};
  const paper=await createPaper(input,'alice',db);
  assert.equal(paper.userId,'alice');assert.equal(db.writes,1);
  const duplicate=await createPaper(input,'alice',db);assert.deepEqual(duplicate,paper);assert.equal(db.writes,1);
  const marked=await updateScore('alice',paper.id,58,db);assert.equal(marked.score,58);
  const edited=await updateScore('alice',paper.id,0,db);assert.deepEqual({...edited,score:null},paper);
  await assert.rejects(updateScore('alice',paper.id,76,db),/whole number/);
  await assert.rejects(updateScore('bob',paper.id,20,db),/not found/);
});
test('anonymous generation never writes and attempted mode/authenticated endpoints require login',async()=>{
  const db=database();const paper=await createPaper(options(),null,db);
  assert.equal(paper.userId,null);assert.equal(db.writes,0);assert.equal(db.records.size,0);
  await assert.rejects(createPaper({...options(),history:'attempted'},null,db),/Log in/);
  assert.equal(await authenticate(new Request('http://localhost/api/papers')),null);
  await assert.rejects(authenticate(new Request('http://localhost/api/papers'),true),/Log in/);
  await assert.rejects(authenticate(new Request('http://localhost/api/papers',{headers:{Authorization:'Basic fake'}})),/log in/);
});
test('saved specification contains frozen numbering, artwork and ordered IDs',()=>{
  const qs=c.questions.slice(0,8);const spec=makeSpecification(options(),qs,'alice','seed','2026-11-13T12:00:00.000Z');
  assert.deepEqual(spec.questionIds,qs.map(q=>q.id));
  spec.questions.forEach((q,i)=>{assert.equal(q.number,i+1);assert.equal(q.originalNumber,qs[i].originalNumber);assert.ok(q.schemeAssets.every(a=>a.sha256));});
  assert.equal(spec.totalMarks,totals(qs));assert.equal(spec.rendererVersion,1);
});
