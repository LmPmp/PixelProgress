/** Only reviewed, unchanged question artwork can enter the selectable pool. */
import { createHash } from 'node:crypto'
import { readFileSync, realpathSync, statSync } from 'node:fs'
import path from 'node:path'

const cache = new Map()
export function assetDigest(root, src) {
  const prefix = src.startsWith('/local-p1-assets/') ? '/local-p1-assets/' : '/question-bank/'
  if (!src.startsWith(prefix)) return null
  const base = path.resolve(root, prefix === '/local-p1-assets/' ? 'data/output/ial-p1/assets' : 'public/question-bank')
  try {
    const file = realpathSync(path.resolve(base, src.slice(prefix.length)))
    if (!file.startsWith(base + path.sep)) return null
    const stat = statSync(file)
    const key = `${file}:${stat.mtimeMs}:${stat.ctimeMs}:${stat.size}`
    if (!cache.has(key)) cache.set(key, createHash('sha256').update(readFileSync(file)).digest('hex'))
    return cache.get(key)
  } catch { return null }
}

export function isReviewedClean(question, registry, digest) {
  const review = registry.questions?.[question.id]
  if (review?.status !== 'clean' || registry.sources?.[review.sourceSha256]?.status !== 'clean') return false
  const assets = [...(question.questionSvgs ?? []), ...(question.compactQuestionSvgs ?? [])]
  if (!question.questionSvgs?.length || !assets.length) return false
  // Check both preferred and fallback assets. A swapped path or dimensions also
  // invalidates review, even when an old approved file still exists on disk.
  return assets.every(asset => {
    const approved = review.assets?.[asset.src]
    return approved && approved.width === asset.width && approved.height === asset.height &&
      digest(asset.src) === approved.sha256
  })
}

export function reviewedQuestions(questions, registry, root = process.cwd()) {
  return questions.filter(question => isReviewedClean(question, registry, src => assetDigest(root, src)))
}
