import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { isReviewedClean, reviewedQuestions } from '../lib/source-quality.mjs'
const asset={src:'/question-bank/assets/q/question.svg',width:500,height:200}
const question={id:'q',questionSvgs:[asset],compactQuestionSvgs:[{...asset,src:'/question-bank/compact/q/question.svg'}]}
const registry={sources:{source:{status:'clean'}},questions:{q:{status:'clean',sourceSha256:'source',assets:Object.fromEntries([...question.questionSvgs,...question.compactQuestionSvgs].map(a=>[a.src,{...a,sha256:'clean-art'}]))}}}

test('unknown, quarantined and changed artwork cannot be selected, including fallback',()=>{
  assert.ok(isReviewedClean(question,registry,()=> 'clean-art'))
  assert.equal(isReviewedClean({...question,id:'unknown'},registry,()=> 'clean-art'),false)
  assert.equal(isReviewedClean(question,{...registry,sources:{source:{status:'quarantined'}}},()=> 'clean-art'),false)
  for(const asset of [...question.questionSvgs,...question.compactQuestionSvgs]) {
    assert.equal(isReviewedClean(question,registry,src=>src===asset.src?'answers':'clean-art'),false)
  }
  assert.equal(isReviewedClean({...question,questionSvgs:[{...asset,width:1}]},registry,()=> 'clean-art'),false)
})

test('all 927 published questions have valid reviewed original and compact assets',()=>{
  const read=p=>JSON.parse(readFileSync(new URL(p,import.meta.url),'utf8'))
  const reviews=read('../data/website/source-quality.json')
  const igcse=read('../data/website/question-index.json').questions
  const p1=read('../data/website/p1-question-index.json').questions
  assert.equal(reviewedQuestions(igcse,reviews).length,726)
  assert.equal(reviewedQuestions(p1,reviews).length,201)
  assert.equal(Object.values(reviews.sources).filter(s=>s.status==='quarantined').length,1)
})
