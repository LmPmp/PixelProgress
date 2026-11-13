import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { approvedCatalog } from '../lib/papers/catalog.mjs';
import { selectQuestions, makeSpecification } from '../lib/papers/selection.mjs';
import { renderPaper } from '../lib/papers/pdf-v1.mjs';
const config=approvedCatalog();
await mkdir('artifacts/papers',{recursive:true});
for(const [i,difficulty] of ['easy','normal','hard'].entries()){
  const options={id:`e000000${i}-0000-4000-8000-000000000001`,module:'wma11',difficulty,history:'unseen',format:'working'};
  const selected=selectQuestions(config.questions,{},options,config,options.id);
  const spec=makeSpecification(options,selected,null,options.id,'2026-11-13T12:00:00.000Z');
  await writeFile(`artifacts/papers/${difficulty}-spec.json`,JSON.stringify(spec,null,2)+'\n');
  for(const kind of ['questions','scheme']){
    const result=await renderPaper(spec,kind,async a=>{
      const bytes=await readFile(`public${a.src}`);
      if(createHash('sha256').update(bytes).digest('hex')!==a.sha256)throw new Error('Asset mismatch');
      return bytes;
    });
    await writeFile(`artifacts/papers/${difficulty}-${kind}.pdf`,result.bytes);
    await writeFile(`artifacts/papers/${difficulty}-${kind}-layout.json`,JSON.stringify(result.layout,null,2));
    console.log(difficulty,kind,selected.length,spec.totalMarks,result.pageCount,result.bytes.length);
  }
  const compact=await renderPaper({...spec,format:'questions'},'questions',a=>readFile(`public${a.src}`));
  await writeFile(`artifacts/papers/${difficulty}-compact.pdf`,compact.bytes);
}
