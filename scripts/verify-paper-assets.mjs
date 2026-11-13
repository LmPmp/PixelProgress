import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { approvedCatalog } from '../lib/papers/catalog.mjs';
const catalog=approvedCatalog();
if(catalog.questions.length<30) throw new Error('Too few reviewed questions for custom papers. Rebuild the paper assets.');
let count=0;
for(const q of catalog.questions){
  for(const a of [...Object.entries(q.sourceAssets).map(([src,v])=>({src,...v})),...q.schemeSources,...q.questionAssets,...q.schemeAssets]){
    const bytes=readFileSync(new URL(`../public${a.src}`,import.meta.url));
    if(createHash('sha256').update(bytes).digest('hex')!==a.sha256) throw new Error(`Changed paper source/artwork: ${q.id}: ${a.src}`);
    count++;
  }
}
console.log(`Verified ${catalog.questions.length} approved paper questions and ${count} source/print assets.`);
