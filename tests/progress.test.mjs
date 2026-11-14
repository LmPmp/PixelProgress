import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { areaQuestions, progressColour, progressPercentage, progressSummary, validMarks, questionHref } from '../lib/progress.mjs';
const result = (marksAwarded, maximumMarks) => ({ marksAwarded, maximumMarks });
const bank = JSON.parse(await readFile(new URL('../data/website/question-index.json', import.meta.url))).questions;
const areas = JSON.parse(await readFile(new URL('../data/taxonomy/4ma1.json', import.meta.url))).areas;

test('exact thresholds, unattempted questions and invalid results', () => {
  assert.equal(progressColour(), 'neutral');
  assert.equal(progressColour(result(0, 4)), 'red');
  assert.equal(progressColour(result(1, 4)), 'red');
  assert.equal(progressColour(result(2, 4)), 'yellow');
  assert.equal(progressColour(result(3, 4)), 'yellow');
  assert.equal(progressColour(result(4, 4)), 'green');
  assert.equal(progressColour(result(100, 101)), 'yellow');
  assert.equal(progressColour(result(5, 4)), 'neutral');
  assert.equal(progressColour(result(0, 0)), 'neutral');
  assert.equal(progressPercentage(result(1, 4)), 25);
  assert.equal(progressPercentage(), null);
});

test('blank, fractional, negative, non-finite and excessive marks are invalid', () => {
  for (const value of ['', null, undefined, '0', 0.5, -1, NaN, Infinity, 7]) assert.equal(validMarks(value, 6), false);
  for (const value of [0, 1, 6]) assert.equal(validMarks(value, 6), true);
});

test('each real unique question belongs to exactly one primary area, in stable order', () => {
  const all = areas.flatMap(area => {
    const pixels = areaQuestions(bank, area);
    assert.deepEqual(pixels.map(q => q.id), areaQuestions([...bank].reverse(), area).map(q => q.id));
    assert.deepEqual(pixels.map(q => q.id), areaQuestions([...bank, ...bank], area).map(q => q.id));
    return pixels;
  });
  assert.equal(areas.length, 6);
  assert.equal(new Set(all.map(q => q.id)).size, all.length);
  assert.equal(all.length, new Set(bank.map(q => q.id)).size);
});

test('secondary classifications never add pixels and zero counts as attempted', () => {
  const questions = [{ id: 'a', primaryTopicId: 't1', secondaryTopicIds: ['t2'] }, { id: 'b', primaryTopicId: 't2', secondaryTopicIds: ['t1'] }];
  assert.deepEqual(areaQuestions(questions, { topics: [{ id: 't1' }] }).map(q => q.id), ['a']);
  assert.deepEqual(progressSummary(questions, { a: result(0, 4), b: result(4, 4), removed: result(1, 1) }), { attempted: 2, available: 2, fullMarks: 1 });
  assert.deepEqual(progressSummary(questions, {}), { attempted: 0, available: 2, fullMarks: 0 });
  assert.equal(questionHref('stable-id'), '/igcse/topics?question=stable-id');
});
