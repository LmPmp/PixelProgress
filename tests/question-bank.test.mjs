import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { nextQuestion, questionsForTopic, topicQuestionCounts } from '../lib/question-bank.mjs'
import { fittedSvgWidth } from '../lib/svg-viewer.mjs'

const question = (id, primaryTopicId, secondaryTopicIds = []) => ({ id, primaryTopicId, secondaryTopicIds })

test('filters by primary topic and includes secondary topic matches once', () => {
  const questions = [question('q1', 'algebra', ['number']), question('q2', 'number'), question('q3', 'algebra', ['number'])]
  assert.deepEqual(questionsForTopic(questions, 'algebra').map((item) => item.id), ['q1', 'q3'])
  assert.deepEqual(questionsForTopic(questions, 'number').map((item) => item.id), ['q1', 'q2', 'q3'])
  assert.deepEqual(topicQuestionCounts(questions, ['algebra', 'number', 'geometry']), { algebra: 2, number: 3, geometry: 0 })
})

test('random cycle shows each question before reshuffling and avoids a boundary repeat', () => {
  const questions = [question('q1', 'topic'), question('q2', 'topic'), question('q3', 'topic')]
  let result = nextQuestion(questions, [], null, () => 0)
  const seen = [result.question.id]
  for (let index = 0; index < 2; index += 1) {
    result = nextQuestion(questions, result.remainingIds, result.question.id, () => 0)
    seen.push(result.question.id)
  }
  assert.equal(new Set(seen).size, questions.length)
  const nextCycle = nextQuestion(questions, result.remainingIds, result.question.id, () => 0)
  assert.notEqual(nextCycle.question.id, result.question.id)
})

test('empty topics return no question and a one-question topic remains usable', () => {
  assert.deepEqual(nextQuestion([], [], null), { question: null, remainingIds: [] })
  const only = question('only', 'topic')
  const first = nextQuestion([only])
  assert.equal(first.question.id, 'only')
  const next = nextQuestion([only], first.remainingIds, first.question.id)
  assert.equal(next.question.id, 'only')
})

test('SVGs fit within width and height constraints without enlarging short extracts', () => {
  const short = { width: 521, height: 63 }
  const tall = { width: 521, height: 737 }
  assert.equal(fittedSvgWidth(short, 1440, 1000), 521)
  assert.ok(fittedSvgWidth(tall, 1440, 800) < tall.width)
  assert.ok(fittedSvgWidth(short, 375, 800) < short.width)
  assert.ok(fittedSvgWidth({ width: 521, height: 393 }, 1280, 800) <= 521)
  assert.ok(fittedSvgWidth(tall, 1440, 900, 1.5) > fittedSvgWidth(tall, 1440, 900))
  assert.ok(fittedSvgWidth(tall, 1440, 800) > 521 * (800 - 330) / 737)
  assert.equal(fittedSvgWidth({ width: 521, height: 601 }, 1440, 900), 521)
  assert.ok(fittedSvgWidth(tall, 1440, 800, 1.5) >= 550)
  assert.ok(fittedSvgWidth(tall, 375, 800, 1) <= 343)
  assert.ok(fittedSvgWidth(tall, 375, 800, 1.5) > fittedSvgWidth(tall, 375, 800, 1))
})

test('question SVG presentation keeps natural proportions and responsive zoom controls', async () => {
  const css = await readFile(new URL('../app/globals.css', import.meta.url), 'utf8')
  const component = await readFile(new URL('../components/QuestionBank.tsx', import.meta.url), 'utf8')
  assert.match(css, /@media\s*\(max-width:\s*\d+px\)/)
  assert.match(component, /width:\s*`\$\{fittedSvgWidth\(/)
  assert.match(component, /height:\s*"auto"/)
  for (const control of ['Zoom in', 'Zoom out', 'Fit to screen', 'Reset']) assert.ok(component.includes(control))
  assert.match(component, /useState<number \| null>\(null\)/)
  assert.match(css, /overflow:\s*auto/)
})
