import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { areaQuestions, progressSummary, questionHref } from '../lib/progress.mjs';
const read = file => JSON.parse(readFileSync(new URL(file, import.meta.url), 'utf8'));
const classifications = read('../data/classifications/wma11.json');
const p1 = Object.entries(classifications).map(([id, values]) => ({ id, ...values }));
const igcse = read('../data/website/question-index.json').questions;
const areas = read('../data/taxonomy/wma11.json').areas;

test('P1 and IGCSE pixels and results are independent for the same student', () => {
  const results = { [p1[0].id]: { marksAwarded: 5, maximumMarks: 5 }, [igcse[0].id]: { marksAwarded: 1, maximumMarks: 4 } };
  assert.equal(p1.length, 201);
  assert.equal(igcse.length, 726);
  assert.equal(new Set([...p1, ...igcse].map(q => q.id)).size, 927);
  assert.deepEqual(progressSummary(p1, results), { available: 201, attempted: 1, fullMarks: 1 });
  assert.deepEqual(progressSummary(igcse, results), { available: 726, attempted: 1, fullMarks: 0 });
  const pixels = areas.flatMap(area => areaQuestions([...igcse, ...p1], area));
  assert.equal(pixels.length, 201);
  assert.equal(new Set(pixels.map(q => q.id)).size, 201);
  assert.ok(pixels.every(q => q.id.startsWith('wma11-')));
  assert.equal(questionHref(p1[0].id), `/topics?question=${p1[0].id}`);
});
