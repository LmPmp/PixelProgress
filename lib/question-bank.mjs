/** Pure client-side topic filtering and no-repeat question-cycle helpers. */

export function questionsForTopic(questions, topicId) {
  if (!topicId) return []
  return questions.filter((question) =>
    question.primaryTopicId === topicId || question.secondaryTopicIds.includes(topicId),
  )
}

export function topicQuestionCounts(questions, topicIds) {
  return Object.fromEntries(topicIds.map((topicId) => [topicId, questionsForTopic(questions, topicId).length]))
}

function shuffled(values, random) {
  const result = [...values]
  for (let index = result.length - 1; index > 0; index -= 1) {
    const swapIndex = Math.floor(random() * (index + 1))
    ;[result[index], result[swapIndex]] = [result[swapIndex], result[index]]
  }
  return result
}

export function nextQuestion(pool, remainingIds = [], previousId = null, random = Math.random) {
  if (!pool.length) return { question: null, remainingIds: [] }
  const byId = new Map(pool.map((question) => [question.id, question]))
  let queue = [...new Set(remainingIds)].filter((id) => byId.has(id) && id !== previousId)
  if (!queue.length) {
    queue = shuffled(pool.map((question) => question.id), random)
    // At a cycle boundary, avoid showing the same question twice in a row
    // whenever the selected topic has another question available.
    if (queue.length > 1 && queue[0] === previousId) {
      const alternative = queue.findIndex((id) => id !== previousId)
      ;[queue[0], queue[alternative]] = [queue[alternative], queue[0]]
    }
  }
  const [id, ...rest] = queue
  return { question: byId.get(id) ?? null, remainingIds: rest }
}
