import catalog from '../../data/papers/p1-v1.json' with { type: 'json' };
import s1Catalog from '../../data/papers/s1-v1.json' with { type: 'json' };
import registry from '../../data/website/source-quality.json' with { type: 'json' };
import index from '../../data/website/p1-question-index.json' with { type: 'json' };
import s1Index from '../../data/website/s1-question-index.json' with { type: 'json' };

export function paperCatalog(module) {
  return module === 'wst01' ? approvedCatalog(s1Catalog, registry, s1Index.questions) : approvedCatalog();
}

export function approvedCatalog(config=catalog, reviews=registry, published=index.questions) {
  const byId=new Map(published.map(q=>[q.id,q]));
  return {...config,historyQuestions:published.map(q=>({id:q.id,topic:q.primaryTopicId,marks:q.marks})),questions:config.questions.filter(q=>{
    const review=reviews.questions[q.id], current=byId.get(q.id);
    if(!current || current.marks!==q.marks || current.primaryTopicId!==q.topic || review?.status!=='clean' || review.sourceSha256!==q.sourceSha256 || reviews.sources[q.sourceSha256]?.status!=='clean') return false;
    const source=[...current.questionSvgs,...(current.compactQuestionSvgs??[])];
    return source.length===Object.keys(q.sourceAssets).length && source.every(a=>{
      const approved=review.assets[a.src], prepared=q.sourceAssets[a.src];
      return approved && prepared && approved.sha256===prepared.sha256 && a.width===approved.width && a.height===approved.height && prepared.width===a.width && prepared.height===a.height;
    }) && current.markSchemeSvgs.length===q.schemeSources.length && current.markSchemeSvgs.every((a,i)=>a.src===q.schemeSources[i].src);
  })};
}
